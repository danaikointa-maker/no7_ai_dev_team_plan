"""Project-scoped Office backlog API. Queue entries are inert; this module never dispatches work."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response, status
from jsonschema.exceptions import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from no7_api.auth import get_current_user
from no7_api.contracts import validate_office_task
from no7_api.database import get_db_session
from no7_api.models import AuditLog, OfficeTask, Project, Tenant, User, utc_now
from no7_api.pagination import DEFAULT_PAGE_SIZE, PageLimit, PageOffset
from no7_api.policy import project_role
from no7_api.redaction import attach_request_id, sanitize_audit_details
from no7_api.schemas import OfficeTaskRead, OfficeTaskSubmit

router = APIRouter(prefix="/api/v1/projects/{project_id}/office-tasks", tags=["office-tasks"])
IDEMPOTENCY_KEY_PATTERN = re.compile(r"\A[A-Za-z0-9._:-]{16,128}\Z")
MAX_TASK_LIFETIME = timedelta(days=7)


def _audit(actor: User, project: Project, action: str, details: dict) -> AuditLog:
    return AuditLog(
        actor_user_id=actor.id,
        tenant_id=project.tenant_id,
        project_id=project.id,
        action=action,
        resource_type="office_task",
        resource_id=str(details.get("task_id", "")),
        details=sanitize_audit_details(attach_request_id(details)),
    )


async def _visible_project_role(
    session: AsyncSession, project_id: UUID, user: User
) -> tuple[Project, str]:
    project = await session.get(Project, project_id)
    role = await project_role(session, project_id, user)
    if project is None or role is None:
        raise HTTPException(status_code=404, detail="project_not_found")
    return project, role


async def _locked_project_role(
    session: AsyncSession, project_id: UUID, user: User
) -> tuple[Project, str]:
    project = await session.scalar(
        select(Project).where(Project.id == project_id).with_for_update()
    )
    if project is None:
        raise HTTPException(status_code=404, detail="project_not_found")
    # Use the same project-then-tenant lock order as project mutations so revocation serializes.
    await session.execute(select(Tenant.id).where(Tenant.id == project.tenant_id).with_for_update())
    role = await project_role(session, project_id, user)
    if role is None:
        raise HTTPException(status_code=404, detail="project_not_found")
    return project, role


def _fingerprint(payload: OfficeTaskSubmit) -> tuple[dict, str]:
    contract = payload.model_dump(mode="json", exclude_none=True)
    encoded = json.dumps(contract, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return contract, hashlib.sha256(encoded).hexdigest()


def _read(task: OfficeTask) -> OfficeTaskRead:
    return OfficeTaskRead.model_validate(task)


@router.post("", response_model=OfficeTaskRead, status_code=status.HTTP_201_CREATED)
async def submit_office_task(
    project_id: UUID,
    payload: OfficeTaskSubmit,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
    response: Response,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
) -> OfficeTaskRead:
    project, role = await _locked_project_role(session, project_id, user)
    if role not in {"owner", "developer", "super_admin"}:
        raise HTTPException(status_code=403, detail="project_role_insufficient")
    if project.status == "archived":
        raise HTTPException(status_code=409, detail="project_archived")
    if not IDEMPOTENCY_KEY_PATTERN.fullmatch(idempotency_key):
        raise HTTPException(status_code=422, detail="invalid_idempotency_key")
    if payload.project_id != project_id:
        raise HTTPException(status_code=422, detail="office_task_project_scope_mismatch")

    contract, fingerprint = _fingerprint(payload)
    try:
        validate_office_task(contract)
    except (ValidationError, ValueError) as exc:
        raise HTTPException(status_code=422, detail="office_task_contract_invalid") from exc

    now = datetime.now(UTC)
    expires_at = payload.expires_at
    if expires_at.tzinfo is None or not now < expires_at <= now + MAX_TASK_LIFETIME:
        raise HTTPException(status_code=422, detail="office_task_expiry_invalid")

    prior = await session.scalar(
        select(OfficeTask).where(
            OfficeTask.tenant_id == project.tenant_id,
            OfficeTask.project_id == project_id,
            OfficeTask.requester_id == user.id,
            OfficeTask.idempotency_key == idempotency_key,
        )
    )
    if prior is not None:
        if prior.request_fingerprint != fingerprint:
            raise HTTPException(status_code=409, detail="idempotency_scope_conflict")
        response.status_code = status.HTTP_200_OK
        return _read(prior)

    dependencies = payload.depends_on
    dependency_rows = []
    if dependencies:
        dependency_rows = list(
            (
                await session.scalars(
                    select(OfficeTask).where(
                        OfficeTask.tenant_id == project.tenant_id,
                        OfficeTask.project_id == project_id,
                        OfficeTask.id.in_(dependencies),
                    )
                )
            ).all()
        )
        if len(dependency_rows) != len(dependencies):
            raise HTTPException(status_code=422, detail="office_task_dependency_not_found")
        if any(task.state == "cancelled" for task in dependency_rows):
            raise HTTPException(status_code=409, detail="office_task_dependency_cancelled")

    task_id = uuid4()
    task = OfficeTask(
        id=task_id,
        tenant_id=project.tenant_id,
        project_id=project_id,
        requester_id=user.id,
        idempotency_key=idempotency_key,
        request_fingerprint=fingerprint,
        task_type=payload.task_type,
        state="blocked" if dependencies else "queued",
        task_contract=contract,
        expires_at=expires_at,
    )
    session.add(task)
    session.add(
        _audit(
            user,
            project,
            "office.task_queued",
            {"task_id": str(task_id), "task_type": payload.task_type, "state": task.state},
        )
    )
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        prior = await session.scalar(
            select(OfficeTask).where(
                OfficeTask.tenant_id == project.tenant_id,
                OfficeTask.project_id == project_id,
                OfficeTask.requester_id == user.id,
                OfficeTask.idempotency_key == idempotency_key,
            )
        )
        if prior is not None and prior.request_fingerprint == fingerprint:
            response.status_code = status.HTTP_200_OK
            return _read(prior)
        if prior is not None:
            raise HTTPException(status_code=409, detail="idempotency_scope_conflict") from exc
        raise HTTPException(status_code=409, detail="office_task_conflict") from exc
    await session.refresh(task)
    return _read(task)


@router.get("", response_model=list[OfficeTaskRead])
async def list_office_tasks(
    project_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
    state_filter: Annotated[
        Literal["queued", "blocked", "cancelled"] | None,
        Query(alias="state", description="Filter tasks by their inert backlog state."),
    ] = None,
    limit: PageLimit = DEFAULT_PAGE_SIZE,
    offset: PageOffset = 0,
) -> list[OfficeTaskRead]:
    project, _role = await _visible_project_role(session, project_id, user)
    statement = select(OfficeTask).where(
        OfficeTask.tenant_id == project.tenant_id,
        OfficeTask.project_id == project_id,
    )
    if state_filter is not None:
        statement = statement.where(OfficeTask.state == state_filter)
    tasks = await session.scalars(
        statement.order_by(OfficeTask.created_at.desc(), OfficeTask.id).limit(limit).offset(offset)
    )
    return [_read(task) for task in tasks.all()]


@router.post("/{task_id}/cancel", response_model=OfficeTaskRead)
async def cancel_office_task(
    project_id: UUID,
    task_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> OfficeTaskRead:
    project, role = await _locked_project_role(session, project_id, user)
    task = await session.scalar(
        select(OfficeTask)
        .where(
            OfficeTask.tenant_id == project.tenant_id,
            OfficeTask.project_id == project_id,
            OfficeTask.id == task_id,
        )
        .with_for_update()
    )
    if task is None:
        raise HTTPException(status_code=404, detail="office_task_not_found")
    if task.requester_id != user.id and role not in {"owner", "super_admin"}:
        raise HTTPException(status_code=403, detail="office_task_cancel_forbidden")
    if task.state == "cancelled":
        return _read(task)
    if task.state not in {"queued", "blocked"}:
        raise HTTPException(status_code=409, detail="office_task_not_cancellable")

    task.state = "cancelled"
    task.cancelled_at = utc_now()
    session.add(
        _audit(
            user,
            project,
            "office.task_cancelled",
            {"task_id": str(task.id), "previous_state": "queued_or_blocked"},
        )
    )
    await session.commit()
    await session.refresh(task)
    return _read(task)
