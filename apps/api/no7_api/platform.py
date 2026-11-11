"""Super-admin-only readout over account/platform audit rows.

Tenant and project readouts only show rows inside their own scope, so account events written by the
operator CLI (provisioning, deactivation) would otherwise be invisible. This readout exposes only
rows with no tenant and no project scope, and only to a global super admin.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from no7_api.audit import (
    AuditActionFilter,
    AuditActionPrefixFilter,
    AuditActorFilter,
    AuditRequestIdFilter,
    AuditResourceIdFilter,
    AuditResourceTypeFilter,
    AuditSinceFilter,
    AuditUntilFilter,
    action_prefix_range,
    audit_log_read,
    audit_window,
)
from no7_api.auth import get_current_user
from no7_api.database import get_db_session
from no7_api.models import AuditLog, Project, Tenant, TenantMembership, User
from no7_api.pagination import DEFAULT_PAGE_SIZE, PageLimit, PageOffset
from no7_api.schemas import AuditLogRead, PlatformTenantRead, TenantStatusFilter

router = APIRouter(prefix="/api/v1/platform", tags=["platform"])


@router.get("/audit", response_model=list[AuditLogRead])
async def list_platform_audit_log(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
    action: AuditActionFilter = None,
    action_prefix: AuditActionPrefixFilter = None,
    request_id: AuditRequestIdFilter = None,
    resource_type: AuditResourceTypeFilter = None,
    resource_id: AuditResourceIdFilter = None,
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
    if resource_id is not None:
        statement = statement.where(AuditLog.resource_id == resource_id)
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


@router.get("/tenants", response_model=list[PlatformTenantRead])
async def list_platform_tenants(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
    tenant_status: TenantStatusFilter = None,
    limit: PageLimit = DEFAULT_PAGE_SIZE,
    offset: PageOffset = 0,
) -> list[PlatformTenantRead]:
    """Every tenant with its size, for the operator who has to reason across tenants.

    Counting active memberships and projects separately keeps a suspended tenant readable: the
    operator needs to see what a restore would bring back before acting.
    """
    if user.global_role != "super_admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="super_admin_required")
    member_counts = (
        select(TenantMembership.tenant_id, func.count().label("member_count"))
        .where(TenantMembership.is_active.is_(True))
        .group_by(TenantMembership.tenant_id)
        .subquery()
    )
    project_counts = (
        select(Project.tenant_id, func.count().label("project_count"))
        .group_by(Project.tenant_id)
        .subquery()
    )
    statement = (
        select(
            Tenant,
            func.coalesce(member_counts.c.member_count, 0),
            func.coalesce(project_counts.c.project_count, 0),
        )
        .outerjoin(member_counts, member_counts.c.tenant_id == Tenant.id)
        .outerjoin(project_counts, project_counts.c.tenant_id == Tenant.id)
    )
    if tenant_status is not None:
        statement = statement.where(Tenant.status == tenant_status)
    result = await session.execute(
        statement.order_by(Tenant.name, Tenant.id).limit(limit).offset(offset)
    )
    return [
        PlatformTenantRead(
            id=tenant.id,
            name=tenant.name,
            status=tenant.status,
            created_at=tenant.created_at,
            active_member_count=member_count,
            project_count=project_count,
        )
        for tenant, member_count, project_count in result.all()
    ]
