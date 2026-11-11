from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from no7_api.models import Project, ProjectMembership, Tenant, TenantMembership, User


async def tenant_role(session: AsyncSession, tenant_id: UUID, user: User) -> str | None:
    if user.global_role == "super_admin":
        return "super_admin"
    # A suspended tenant behaves like a missing tenant for everyone but a super admin.
    result = await session.execute(
        select(TenantMembership.role)
        .join(Tenant, Tenant.id == TenantMembership.tenant_id)
        .where(
            TenantMembership.tenant_id == tenant_id,
            TenantMembership.user_id == user.id,
            TenantMembership.is_active.is_(True),
            Tenant.status == "active",
        )
    )
    return result.scalar_one_or_none()


async def require_tenant_role(
    session: AsyncSession,
    tenant_id: UUID,
    user: User,
    allowed_roles: set[str],
) -> str:
    role = await tenant_role(session, tenant_id, user)
    if role is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="tenant_not_found")
    if role not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="tenant_role_insufficient"
        )
    return role


async def project_role(session: AsyncSession, project_id: UUID, user: User) -> str | None:
    if user.global_role == "super_admin":
        return "super_admin"
    result = await session.execute(
        select(ProjectMembership.role)
        .join(Project, Project.id == ProjectMembership.project_id)
        .join(
            TenantMembership,
            TenantMembership.tenant_id == Project.tenant_id,
        )
        .join(Tenant, Tenant.id == Project.tenant_id)
        .where(
            ProjectMembership.project_id == project_id,
            ProjectMembership.user_id == user.id,
            ProjectMembership.is_active.is_(True),
            TenantMembership.user_id == user.id,
            TenantMembership.is_active.is_(True),
            Tenant.status == "active",
        )
    )
    return result.scalar_one_or_none()


async def require_project_role(
    session: AsyncSession,
    project_id: UUID,
    user: User,
    allowed_roles: set[str],
) -> str:
    role = await project_role(session, project_id, user)
    if role is None:
        # Do not reveal whether an inaccessible project exists.
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="project_not_found")
    if role not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="project_role_insufficient"
        )
    return role
