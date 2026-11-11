"""Super-admin-only readout over account/platform audit rows.

Tenant and project readouts only show rows inside their own scope, so account events written by the
operator CLI (provisioning, deactivation) would otherwise be invisible. This readout exposes only
rows with no tenant and no project scope, and only to a global super admin.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from no7_api.audit import (
    AuditActionFilter,
    AuditActionPrefixFilter,
    AuditActorFilter,
    AuditRequestIdFilter,
    AuditResourceTypeFilter,
    AuditSinceFilter,
    AuditUntilFilter,
    action_prefix_range,
    audit_log_read,
    audit_window,
)
from no7_api.auth import get_current_user
from no7_api.database import get_db_session
from no7_api.models import AuditLog, User
from no7_api.pagination import DEFAULT_PAGE_SIZE, PageLimit, PageOffset
from no7_api.schemas import AuditLogRead

router = APIRouter(prefix="/api/v1/platform", tags=["platform"])


@router.get("/audit", response_model=list[AuditLogRead])
async def list_platform_audit_log(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
    action: AuditActionFilter = None,
    action_prefix: AuditActionPrefixFilter = None,
    request_id: AuditRequestIdFilter = None,
    resource_type: AuditResourceTypeFilter = None,
    actor_user_id: AuditActorFilter = None,
    since: AuditSinceFilter = None,
    until: AuditUntilFilter = None,
    limit: PageLimit = DEFAULT_PAGE_SIZE,
    offset: PageOffset = 0,
) -> list[AuditLogRead]:
    since, until = audit_window(since, until)
    if user.global_role != "super_admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="super_admin_required")
    statement = select(AuditLog).where(AuditLog.tenant_id.is_(None), AuditLog.project_id.is_(None))
    if action is not None:
        statement = statement.where(AuditLog.action == action)
    prefix_range = action_prefix_range(action_prefix)
    if prefix_range is not None:
        statement = statement.where(
            AuditLog.action >= prefix_range[0], AuditLog.action < prefix_range[1]
        )
    if request_id is not None:
        statement = statement.where(AuditLog.details["request_id"].as_string() == request_id)
    if resource_type is not None:
        statement = statement.where(AuditLog.resource_type == resource_type)
    if actor_user_id is not None:
        statement = statement.where(AuditLog.actor_user_id == actor_user_id)
    if since is not None:
        statement = statement.where(AuditLog.created_at >= since)
    if until is not None:
        statement = statement.where(AuditLog.created_at <= until)
    result = await session.scalars(
        statement.order_by(AuditLog.created_at.desc(), AuditLog.id).limit(limit).offset(offset)
    )
    return [audit_log_read(entry) for entry in result.all()]
