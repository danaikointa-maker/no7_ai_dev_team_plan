"""Time-bounded, metadata-only human approvals for future risky task actions.

U17 records a request and a separate human decision bound to an immutable U14
non-enqueued runtime-task control. An approved decision is deliberately not an
execution authorization: this router has no queue admission, scheduler, worker,
source access, model or shell client, test runner, runtime-task mutation, or
external dispatch capability.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from no7_api.auth import get_current_user
from no7_api.database import get_db_session
from no7_api.models import (
    AuditLog,
    Project,
    Tenant,
    UnifiedWorkRiskyActionApproval,
    UnifiedWorkRuntimeTask,
    User,
    utc_now,
)
from no7_api.pagination import DEFAULT_PAGE_SIZE, PageLimit, PageOffset
from no7_api.policy import project_role, tenant_role
from no7_api.redaction import attach_request_id, sanitize_audit_details
from no7_api.schemas import (
    UnifiedWorkRiskyActionApprovalDecisionCreate,
    UnifiedWorkRiskyActionApprovalDetail,
    UnifiedWorkRiskyActionApprovalReceipt,
    UnifiedWorkRiskyActionApprovalRequestCreate,
    UnifiedWorkRiskyActionApprovalRuntimeTaskFilter,
    UnifiedWorkRiskyActionApprovalSummary,
)
from no7_api.unified_work import RUNTIME_TASK_NON_EXECUTING_STATES

router = APIRouter(
    prefix="/api/v1/projects/{project_id}/unified-work/risky-action-approvals",
    tags=["unified work risky-action approvals"],
)

APPROVAL_REQUESTER_ROLES = frozenset({"owner", "admin", "developer", "reviewer", "super_admin"})
APPROVAL_DECIDER_ROLES = frozenset({"owner", "admin", "super_admin"})


def _refusal(status_code: int, detail: str) -> HTTPException:
    return HTTPException(status_code=status_code, detail=detail)


def _as_utc(value: datetime) -> datetime:
    """Treat legacy SQLite-naive stored timestamps as UTC while preserving aware values."""

    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _approval_state(
    approval: UnifiedWorkRiskyActionApproval,
    now: datetime,
) -> str:
    if approval.decision is not None:
        return approval.decision
    if _as_utc(approval.expires_at) <= now:
        return "expired"
    return "pending"


def _request_sha256(payload: UnifiedWorkRiskyActionApprovalRequestCreate) -> str:
    """Bind idempotency to the exact bounded request, excluding server timestamps."""

    encoded = json.dumps(
        payload.model_dump(mode="json"),
        ensure_ascii=True,
        separators=(",", ":"),
        sort_keys=True,
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _summary(
    approval: UnifiedWorkRiskyActionApproval,
    now: datetime,
) -> UnifiedWorkRiskyActionApprovalSummary:
    return UnifiedWorkRiskyActionApprovalSummary(
        id=approval.id,
        approval_request_key=approval.approval_request_key,
        runtime_task_id=approval.runtime_task_id,
        work_item_id=approval.work_item_id,
        plan_id=approval.plan_id,
        plan_sha256=approval.plan_sha256,
        work_package_id=approval.work_package_id,
        requested_action=approval.requested_action,
        requested_by=approval.requested_by,
        requested_at=_as_utc(approval.requested_at),
        expires_at=_as_utc(approval.expires_at),
        decision=approval.decision,
        decided_by=approval.decided_by,
        decided_at=None if approval.decided_at is None else _as_utc(approval.decided_at),
        approval_state=_approval_state(approval, now),
        runtime_authorization_state="not_authorized",
        runtime_task_persistence_state="unchanged",
        persisted_runtime_task_state=RUNTIME_TASK_NON_EXECUTING_STATES["runtime_task_state"],
        queue_admission_state=RUNTIME_TASK_NON_EXECUTING_STATES["queue_admission_state"],
        queue_state=RUNTIME_TASK_NON_EXECUTING_STATES["queue_state"],
        worker_assignment_state=RUNTIME_TASK_NON_EXECUTING_STATES["worker_assignment_state"],
        worker_runtime_state=RUNTIME_TASK_NON_EXECUTING_STATES["worker_runtime_state"],
        execution_state=RUNTIME_TASK_NON_EXECUTING_STATES["execution_state"],
        source_access_state=RUNTIME_TASK_NON_EXECUTING_STATES["source_access_state"],
        quota_reservation_state=RUNTIME_TASK_NON_EXECUTING_STATES["quota_reservation_state"],
        budget_allocation_state=RUNTIME_TASK_NON_EXECUTING_STATES["budget_allocation_state"],
        external_dispatch_state=RUNTIME_TASK_NON_EXECUTING_STATES["external_dispatch_state"],
        created_at=_as_utc(approval.created_at),
    )


def _detail(
    approval: UnifiedWorkRiskyActionApproval,
    now: datetime,
) -> UnifiedWorkRiskyActionApprovalDetail:
    return UnifiedWorkRiskyActionApprovalDetail(
        **_summary(approval, now).model_dump(),
        request_reason_ref=approval.request_reason_ref,
        decision_reason_ref=approval.decision_reason_ref,
    )


def _receipt(
    approval: UnifiedWorkRiskyActionApproval,
    storage_state: str,
    now: datetime,
) -> UnifiedWorkRiskyActionApprovalReceipt:
    return UnifiedWorkRiskyActionApprovalReceipt(
        storage_state=storage_state,
        approval=_detail(approval, now),
    )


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


async def _approval_role(
    session: AsyncSession,
    project: Project,
    user: User,
    *,
    allowed_write_roles: frozenset[str] | None = None,
) -> str:
    """Resolve project access first, allowing tenant managers only as inherited access."""

    role = await project_role(session, project.id, user)
    if role is not None:
        if allowed_write_roles is not None and role not in allowed_write_roles:
            raise _refusal(
                status.HTTP_403_FORBIDDEN,
                "unified_work_risky_action_approval_role_insufficient",
            )
        return role
    inherited_role = await tenant_role(session, project.tenant_id, user)
    if inherited_role in {"owner", "admin", "super_admin"}:
        if allowed_write_roles is not None and inherited_role not in allowed_write_roles:
            raise _refusal(
                status.HTTP_403_FORBIDDEN,
                "unified_work_risky_action_approval_role_insufficient",
            )
        return inherited_role
    raise _refusal(status.HTTP_404_NOT_FOUND, "project_not_found")


async def _runtime_task_for_id(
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


async def _approval_for_key(
    session: AsyncSession,
    project: Project,
    approval_request_key: str,
) -> UnifiedWorkRiskyActionApproval | None:
    return await session.scalar(
        select(UnifiedWorkRiskyActionApproval).where(
            UnifiedWorkRiskyActionApproval.tenant_id == project.tenant_id,
            UnifiedWorkRiskyActionApproval.project_id == project.id,
            UnifiedWorkRiskyActionApproval.approval_request_key == approval_request_key,
        )
    )


def _audit_requested(
    actor: User,
    project: Project,
    approval: UnifiedWorkRiskyActionApproval,
) -> AuditLog:
    return AuditLog(
        actor_user_id=actor.id,
        tenant_id=project.tenant_id,
        project_id=project.id,
        action="unified_work.risky_action_approval_requested",
        resource_type="unified_work_risky_action_approval",
        resource_id=str(approval.id),
        details=sanitize_audit_details(
            attach_request_id(
                {
                    "approval_request_key": approval.approval_request_key,
                    "runtime_task_id": approval.runtime_task_id,
                    "requested_action": approval.requested_action,
                    "request_sha256": approval.request_sha256,
                    "expires_at": _as_utc(approval.expires_at).isoformat(),
                }
            )
        ),
    )


def _audit_decided(
    actor: User,
    project: Project,
    approval: UnifiedWorkRiskyActionApproval,
) -> AuditLog:
    return AuditLog(
        actor_user_id=actor.id,
        tenant_id=project.tenant_id,
        project_id=project.id,
        action="unified_work.risky_action_approval_decided",
        resource_type="unified_work_risky_action_approval",
        resource_id=str(approval.id),
        details=sanitize_audit_details(
            attach_request_id(
                {
                    "approval_request_key": approval.approval_request_key,
                    "runtime_task_id": approval.runtime_task_id,
                    "requested_action": approval.requested_action,
                    "decision": approval.decision,
                    "decision_reason_ref": approval.decision_reason_ref,
                }
            )
        ),
    )


@router.post(
    "",
    response_model=UnifiedWorkRiskyActionApprovalReceipt,
    status_code=status.HTTP_201_CREATED,
)
async def create_unified_work_risky_action_approval_request(
    project_id: UUID,
    payload: UnifiedWorkRiskyActionApprovalRequestCreate,
    response: Response,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> UnifiedWorkRiskyActionApprovalReceipt:
    """Record one scoped request without authorizing or performing its future action."""

    project, tenant = await _locked_project(session, project_id)
    scope_tenant_id, scope_project_id = project.tenant_id, project.id
    await _approval_role(session, project, user, allowed_write_roles=APPROVAL_REQUESTER_ROLES)
    if tenant.status != "active":
        raise _refusal(status.HTTP_409_CONFLICT, "tenant_suspended")
    if project.status == "archived":
        raise _refusal(status.HTTP_409_CONFLICT, "project_archived")

    task = await _runtime_task_for_id(session, project, payload.runtime_task_id)
    if task is None:
        raise _refusal(
            status.HTTP_409_CONFLICT,
            "unified_work_risky_action_runtime_task_not_found",
        )
    request_sha256 = _request_sha256(payload)
    existing = await _approval_for_key(session, project, payload.approval_request_key)
    now = utc_now()
    if existing is not None:
        if existing.request_sha256 == request_sha256:
            response.status_code = status.HTTP_200_OK
            return _receipt(existing, "duplicate", now)
        raise _refusal(status.HTTP_409_CONFLICT, "unified_work_risky_action_approval_conflict")

    approval = UnifiedWorkRiskyActionApproval(
        tenant_id=project.tenant_id,
        project_id=project.id,
        approval_request_key=payload.approval_request_key,
        runtime_task_id=task.runtime_task_id,
        work_item_id=task.work_item_id,
        plan_id=task.plan_id,
        plan_sha256=task.plan_sha256,
        work_package_id=task.work_package_id,
        requested_action=payload.requested_action,
        request_reason_ref=payload.request_reason_ref,
        requested_duration_minutes=payload.expires_in_minutes,
        request_sha256=request_sha256,
        requested_by=user.id,
        requested_at=now,
        expires_at=now + timedelta(minutes=payload.expires_in_minutes),
    )
    try:
        session.add(approval)
        await session.flush()
        session.add(_audit_requested(user, project, approval))
        await session.commit()
    except IntegrityError as error:
        await session.rollback()
        existing = await session.scalar(
            select(UnifiedWorkRiskyActionApproval).where(
                UnifiedWorkRiskyActionApproval.tenant_id == scope_tenant_id,
                UnifiedWorkRiskyActionApproval.project_id == scope_project_id,
                UnifiedWorkRiskyActionApproval.approval_request_key == payload.approval_request_key,
            )
        )
        if existing is not None and existing.request_sha256 == request_sha256:
            response.status_code = status.HTTP_200_OK
            return _receipt(existing, "duplicate", now)
        raise _refusal(
            status.HTTP_409_CONFLICT, "unified_work_risky_action_approval_conflict"
        ) from error
    await session.refresh(approval)
    return _receipt(approval, "stored", now)


@router.post(
    "/{approval_id}/decision",
    response_model=UnifiedWorkRiskyActionApprovalDetail,
)
async def decide_unified_work_risky_action_approval(
    project_id: UUID,
    approval_id: UUID,
    payload: UnifiedWorkRiskyActionApprovalDecisionCreate,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> UnifiedWorkRiskyActionApprovalDetail:
    """Record a separate human decision without triggering a runtime action."""

    project, tenant = await _locked_project(session, project_id)
    await _approval_role(session, project, user, allowed_write_roles=APPROVAL_DECIDER_ROLES)
    if tenant.status != "active":
        raise _refusal(status.HTTP_409_CONFLICT, "tenant_suspended")
    if project.status == "archived":
        raise _refusal(status.HTTP_409_CONFLICT, "project_archived")
    approval = await session.scalar(
        select(UnifiedWorkRiskyActionApproval)
        .where(
            UnifiedWorkRiskyActionApproval.id == approval_id,
            UnifiedWorkRiskyActionApproval.tenant_id == project.tenant_id,
            UnifiedWorkRiskyActionApproval.project_id == project.id,
        )
        .with_for_update()
    )
    if approval is None:
        raise _refusal(status.HTTP_404_NOT_FOUND, "unified_work_risky_action_approval_not_found")
    if approval.requested_by == user.id:
        raise _refusal(
            status.HTTP_403_FORBIDDEN,
            "unified_work_risky_action_self_decision_forbidden",
        )
    now = utc_now()
    if approval.decision is not None:
        raise _refusal(
            status.HTTP_409_CONFLICT,
            "unified_work_risky_action_approval_already_decided",
        )
    if _approval_state(approval, now) == "expired":
        raise _refusal(status.HTTP_409_CONFLICT, "unified_work_risky_action_approval_expired")

    approval.decision = payload.decision
    approval.decision_reason_ref = payload.decision_reason_ref
    approval.decided_by = user.id
    approval.decided_at = now
    session.add(_audit_decided(user, project, approval))
    await session.commit()
    await session.refresh(approval)
    return _detail(approval, now)


@router.get("", response_model=list[UnifiedWorkRiskyActionApprovalSummary])
async def list_unified_work_risky_action_approvals(
    project_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
    runtime_task_id: UnifiedWorkRiskyActionApprovalRuntimeTaskFilter = None,
    limit: PageLimit = DEFAULT_PAGE_SIZE,
    offset: PageOffset = 0,
) -> list[UnifiedWorkRiskyActionApprovalSummary]:
    """Read scoped decision metadata; expiry is derived, never a scheduler side effect."""

    project = await _readable_project(session, project_id)
    await _approval_role(session, project, user)
    statement = select(UnifiedWorkRiskyActionApproval).where(
        UnifiedWorkRiskyActionApproval.tenant_id == project.tenant_id,
        UnifiedWorkRiskyActionApproval.project_id == project.id,
    )
    if runtime_task_id is not None:
        statement = statement.where(
            UnifiedWorkRiskyActionApproval.runtime_task_id == runtime_task_id
        )
    approvals = (
        await session.scalars(
            statement.order_by(
                UnifiedWorkRiskyActionApproval.created_at.desc(), UnifiedWorkRiskyActionApproval.id
            )
            .limit(limit)
            .offset(offset)
        )
    ).all()
    now = utc_now()
    return [_summary(approval, now) for approval in approvals]


@router.get("/{approval_id}", response_model=UnifiedWorkRiskyActionApprovalDetail)
async def get_unified_work_risky_action_approval(
    project_id: UUID,
    approval_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> UnifiedWorkRiskyActionApprovalDetail:
    """Read one scoped approval record without treating it as an execution grant."""

    project = await _readable_project(session, project_id)
    await _approval_role(session, project, user)
    approval = await session.scalar(
        select(UnifiedWorkRiskyActionApproval).where(
            UnifiedWorkRiskyActionApproval.id == approval_id,
            UnifiedWorkRiskyActionApproval.tenant_id == project.tenant_id,
            UnifiedWorkRiskyActionApproval.project_id == project.id,
        )
    )
    if approval is None:
        raise _refusal(status.HTTP_404_NOT_FOUND, "unified_work_risky_action_approval_not_found")
    return _detail(approval, utc_now())
