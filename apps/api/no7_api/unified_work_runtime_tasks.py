"""Immutable, non-executing runtime-task control records for Unified Work.

This U14 router persists one bounded control record for one package of an
already-recorded, Owner/Admin-approved plan. A record is explicitly not a queue
entry: it cannot admit work, reserve quota or budget, assign an agent, start a
worker, access source, invoke a model or shell, mutate an external system, or
dispatch work. There are intentionally no PATCH, DELETE, enqueue, assign, or
execute endpoints.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from jsonschema.exceptions import ValidationError as JsonSchemaValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from no7_api.auth import get_current_user
from no7_api.contracts import validate_unified_work_runtime_task
from no7_api.database import get_db_session
from no7_api.models import (
    AuditLog,
    Project,
    Tenant,
    UnifiedWorkRecord,
    UnifiedWorkRuntimeTask,
    User,
)
from no7_api.pagination import DEFAULT_PAGE_SIZE, PageLimit, PageOffset
from no7_api.policy import project_role, tenant_role
from no7_api.redaction import attach_request_id, sanitize_audit_details
from no7_api.schemas import (
    UnifiedWorkRuntimeTaskCreate,
    UnifiedWorkRuntimeTaskDetail,
    UnifiedWorkRuntimeTaskReceipt,
    UnifiedWorkRuntimeTaskSummary,
    UnifiedWorkRuntimeTaskWorkItemFilter,
)
from no7_api.unified_work import UnifiedWorkContractError

router = APIRouter(
    prefix="/api/v1/projects/{project_id}/unified-work/runtime-tasks",
    tags=["unified work runtime tasks"],
)

MAX_RUNTIME_TASK_DOCUMENT_BYTES = 8 * 1024
RUNTIME_TASK_MANAGER_ROLES = frozenset({"owner", "admin", "super_admin"})


def _refusal(status_code: int, detail: str) -> HTTPException:
    return HTTPException(status_code=status_code, detail=detail)


def _canonical_document(document: dict[str, Any]) -> bytes:
    try:
        encoded = json.dumps(
            document,
            ensure_ascii=True,
            separators=(",", ":"),
            sort_keys=True,
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError) as error:
        raise ValueError("runtime task document must be strict JSON") from error
    if len(encoded) > MAX_RUNTIME_TASK_DOCUMENT_BYTES:
        raise ValueError("runtime task document exceeds the metadata-only storage bound")
    return encoded


def _validate_document(document: object) -> tuple[dict[str, Any], str]:
    if not isinstance(document, dict):
        raise _refusal(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "invalid_unified_work_runtime_task_contract",
        )
    try:
        validate_unified_work_runtime_task(document)
        encoded = _canonical_document(document)
    except (JsonSchemaValidationError, UnifiedWorkContractError, TypeError, ValueError) as error:
        raise _refusal(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "invalid_unified_work_runtime_task_contract",
        ) from error
    return document, hashlib.sha256(encoded).hexdigest()


def _summary(task: UnifiedWorkRuntimeTask) -> UnifiedWorkRuntimeTaskSummary:
    return UnifiedWorkRuntimeTaskSummary(
        id=task.id,
        runtime_task_id=task.runtime_task_id,
        work_item_id=task.work_item_id,
        plan_id=task.plan_id,
        plan_sha256=task.plan_sha256,
        work_package_id=task.work_package_id,
        runtime_task_state=task.runtime_task_state,
        queue_admission_state=task.queue_admission_state,
        queue_state=task.queue_state,
        worker_assignment_state=task.worker_assignment_state,
        worker_runtime_state=task.worker_runtime_state,
        execution_state=task.execution_state,
        source_access_state=task.source_access_state,
        quota_reservation_state=task.quota_reservation_state,
        budget_allocation_state=task.budget_allocation_state,
        external_dispatch_state=task.external_dispatch_state,
        document_sha256=task.document_sha256,
        registered_by=task.registered_by,
        created_at=task.created_at,
    )


def _detail(task: UnifiedWorkRuntimeTask) -> UnifiedWorkRuntimeTaskDetail:
    return UnifiedWorkRuntimeTaskDetail(**_summary(task).model_dump(), document=task.document)


def _receipt(task: UnifiedWorkRuntimeTask, storage_state: str) -> UnifiedWorkRuntimeTaskReceipt:
    return UnifiedWorkRuntimeTaskReceipt(storage_state=storage_state, task=_detail(task))


async def _locked_project(session: AsyncSession, project_id: UUID) -> tuple[Project, Tenant]:
    project = await session.scalar(
        select(Project).where(Project.id == project_id).with_for_update()
    )
    if project is None:
        raise _refusal(status.HTTP_404_NOT_FOUND, "project_not_found")
    tenant = await session.scalar(
        select(Tenant).where(Tenant.id == project.tenant_id).with_for_update()
    )
    if tenant is None:
        raise _refusal(status.HTTP_404_NOT_FOUND, "project_not_found")
    return project, tenant


async def _readable_project(session: AsyncSession, project_id: UUID) -> Project:
    project = await session.get(Project, project_id)
    if project is None:
        raise _refusal(status.HTTP_404_NOT_FOUND, "project_not_found")
    return project


async def _runtime_task_role(
    session: AsyncSession,
    project: Project,
    user: User,
    *,
    write: bool,
) -> str:
    """Use project RBAC first; only managers may register a future task control record."""

    role = await project_role(session, project.id, user)
    if role is not None:
        if write and role not in RUNTIME_TASK_MANAGER_ROLES:
            raise _refusal(
                status.HTTP_403_FORBIDDEN,
                "unified_work_runtime_task_role_insufficient",
            )
        return role
    inherited_role = await tenant_role(session, project.tenant_id, user)
    if inherited_role in RUNTIME_TASK_MANAGER_ROLES:
        return inherited_role
    raise _refusal(status.HTTP_404_NOT_FOUND, "project_not_found")


async def _task_for_key(
    session: AsyncSession,
    project: Project,
    runtime_task_id: str,
) -> UnifiedWorkRuntimeTask | None:
    return await session.scalar(
        select(UnifiedWorkRuntimeTask).where(
            UnifiedWorkRuntimeTask.tenant_id == project.tenant_id,
            UnifiedWorkRuntimeTask.project_id == project.id,
            UnifiedWorkRuntimeTask.runtime_task_id == runtime_task_id,
        )
    )


def _assert_scope(document: Mapping[str, Any], project: Project) -> None:
    if (
        UUID(str(document["tenant_id"])) != project.tenant_id
        or UUID(str(document["no7_project_id"])) != project.id
    ):
        raise _refusal(
            status.HTTP_409_CONFLICT,
            "unified_work_runtime_task_scope_mismatch",
        )


async def _validate_plan_binding(
    session: AsyncSession,
    project: Project,
    document: Mapping[str, Any],
) -> None:
    plan = await session.scalar(
        select(UnifiedWorkRecord).where(
            UnifiedWorkRecord.tenant_id == project.tenant_id,
            UnifiedWorkRecord.project_id == project.id,
            UnifiedWorkRecord.contract_type == "plan",
            UnifiedWorkRecord.record_key == document["plan_id"],
        )
    )
    if plan is None:
        raise _refusal(
            status.HTTP_409_CONFLICT,
            "unified_work_runtime_task_plan_not_recorded",
        )
    plan_document = plan.document
    if plan_document.get("work_item_id") != document["work_item_id"]:
        raise _refusal(
            status.HTTP_409_CONFLICT,
            "unified_work_runtime_task_plan_link_mismatch",
        )
    if plan_document.get("status") != "approved":
        raise _refusal(
            status.HTTP_409_CONFLICT,
            "unified_work_runtime_task_plan_not_approved",
        )
    if plan.document_sha256 != document["plan_sha256"]:
        raise _refusal(
            status.HTTP_409_CONFLICT,
            "unified_work_runtime_task_plan_digest_mismatch",
        )
    package_ids = {
        package.get("package_id")
        for package in plan_document.get("work_packages", [])
        if isinstance(package, dict)
    }
    if document["work_package_id"] not in package_ids:
        raise _refusal(
            status.HTTP_409_CONFLICT,
            "unified_work_runtime_task_package_not_in_plan",
        )


def _audit_registered(
    actor: User,
    project: Project,
    task: UnifiedWorkRuntimeTask,
) -> AuditLog:
    return AuditLog(
        actor_user_id=actor.id,
        tenant_id=project.tenant_id,
        project_id=project.id,
        action="unified_work.runtime_task_registered",
        resource_type="unified_work_runtime_task",
        resource_id=str(task.id),
        details=sanitize_audit_details(
            attach_request_id(
                {
                    "runtime_task_id": task.runtime_task_id,
                    "work_item_id": task.work_item_id,
                    "plan_id": task.plan_id,
                    "work_package_id": task.work_package_id,
                    "plan_sha256": task.plan_sha256,
                    "document_sha256": task.document_sha256,
                    "runtime_task_state": task.runtime_task_state,
                    "queue_admission_state": task.queue_admission_state,
                }
            )
        ),
    )


@router.post(
    "",
    response_model=UnifiedWorkRuntimeTaskReceipt,
    status_code=status.HTTP_201_CREATED,
)
async def create_unified_work_runtime_task(
    project_id: UUID,
    payload: UnifiedWorkRuntimeTaskCreate,
    response: Response,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> UnifiedWorkRuntimeTaskReceipt:
    """Persist a bound, immutable non-queue control record for an approved plan package."""

    project, tenant = await _locked_project(session, project_id)
    scope_tenant_id, scope_project_id = project.tenant_id, project.id
    await _runtime_task_role(session, project, user, write=True)
    if tenant.status != "active":
        raise _refusal(status.HTTP_409_CONFLICT, "tenant_suspended")
    if project.status == "archived":
        raise _refusal(status.HTTP_409_CONFLICT, "project_archived")

    document, document_sha256 = _validate_document(payload.document)
    _assert_scope(document, project)
    existing = await _task_for_key(session, project, document["runtime_task_id"])
    if existing is not None:
        if existing.document_sha256 == document_sha256:
            response.status_code = status.HTTP_200_OK
            return _receipt(existing, "duplicate")
        raise _refusal(status.HTTP_409_CONFLICT, "unified_work_runtime_task_conflict")

    await _validate_plan_binding(session, project, document)
    task = UnifiedWorkRuntimeTask(
        tenant_id=project.tenant_id,
        project_id=project.id,
        runtime_task_id=document["runtime_task_id"],
        work_item_id=document["work_item_id"],
        plan_id=document["plan_id"],
        plan_sha256=document["plan_sha256"],
        work_package_id=document["work_package_id"],
        runtime_task_state=document["runtime_task_state"],
        queue_admission_state=document["queue_admission_state"],
        queue_state=document["queue_state"],
        worker_assignment_state=document["worker_assignment_state"],
        worker_runtime_state=document["worker_runtime_state"],
        execution_state=document["execution_state"],
        source_access_state=document["source_access_state"],
        quota_reservation_state=document["quota_reservation_state"],
        budget_allocation_state=document["budget_allocation_state"],
        external_dispatch_state=document["external_dispatch_state"],
        document_sha256=document_sha256,
        document=document,
        registered_by=user.id,
    )
    try:
        session.add(task)
        await session.flush()
        session.add(_audit_registered(user, project, task))
        await session.commit()
    except IntegrityError as error:
        await session.rollback()
        existing = await session.scalar(
            select(UnifiedWorkRuntimeTask).where(
                UnifiedWorkRuntimeTask.tenant_id == scope_tenant_id,
                UnifiedWorkRuntimeTask.project_id == scope_project_id,
                UnifiedWorkRuntimeTask.runtime_task_id == document["runtime_task_id"],
            )
        )
        if existing is not None and existing.document_sha256 == document_sha256:
            response.status_code = status.HTTP_200_OK
            return _receipt(existing, "duplicate")
        raise _refusal(status.HTTP_409_CONFLICT, "unified_work_runtime_task_conflict") from error
    await session.refresh(task)
    return _receipt(task, "stored")


@router.get("", response_model=list[UnifiedWorkRuntimeTaskSummary])
async def list_unified_work_runtime_tasks(
    project_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
    work_item_id: UnifiedWorkRuntimeTaskWorkItemFilter = None,
    limit: PageLimit = DEFAULT_PAGE_SIZE,
    offset: PageOffset = 0,
) -> list[UnifiedWorkRuntimeTaskSummary]:
    """Read non-executing task controls; document bodies require the detail route."""

    project = await _readable_project(session, project_id)
    await _runtime_task_role(session, project, user, write=False)
    statement = select(UnifiedWorkRuntimeTask).where(
        UnifiedWorkRuntimeTask.tenant_id == project.tenant_id,
        UnifiedWorkRuntimeTask.project_id == project.id,
    )
    if work_item_id is not None:
        statement = statement.where(UnifiedWorkRuntimeTask.work_item_id == work_item_id)
    tasks = (
        await session.scalars(
            statement.order_by(UnifiedWorkRuntimeTask.created_at.desc(), UnifiedWorkRuntimeTask.id)
            .limit(limit)
            .offset(offset)
        )
    ).all()
    return [_summary(task) for task in tasks]


@router.get("/{runtime_task_record_id}", response_model=UnifiedWorkRuntimeTaskDetail)
async def get_unified_work_runtime_task(
    project_id: UUID,
    runtime_task_record_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> UnifiedWorkRuntimeTaskDetail:
    """Read one immutable runtime-task control record within the No7 project scope."""

    project = await _readable_project(session, project_id)
    await _runtime_task_role(session, project, user, write=False)
    task = await session.scalar(
        select(UnifiedWorkRuntimeTask).where(
            UnifiedWorkRuntimeTask.id == runtime_task_record_id,
            UnifiedWorkRuntimeTask.tenant_id == project.tenant_id,
            UnifiedWorkRuntimeTask.project_id == project.id,
        )
    )
    if task is None:
        raise _refusal(
            status.HTTP_404_NOT_FOUND,
            "unified_work_runtime_task_not_found",
        )
    return _detail(task)
