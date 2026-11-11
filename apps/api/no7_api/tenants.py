from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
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
from no7_api.models import (
    AuditLog,
    Project,
    ProjectMembership,
    Tenant,
    TenantMembership,
    User,
)
from no7_api.pagination import DEFAULT_PAGE_SIZE, PageLimit, PageOffset
from no7_api.policy import require_tenant_role, tenant_role
from no7_api.redaction import attach_request_id, sanitize_audit_details
from no7_api.schemas import (
    AuditLogRead,
    ProjectRead,
    ProjectStatusFilter,
    TenantCreate,
    TenantMemberAccountActiveFilter,
    TenantMemberCreate,
    TenantMemberRead,
    TenantMemberRoleFilter,
    TenantMemberRoleUpdate,
    TenantOwnershipTransfer,
    TenantRead,
    TenantStatusFilter,
    TenantStatusUpdate,
    TenantUpdate,
)

router = APIRouter(prefix="/api/v1/tenants", tags=["tenants"])


async def _lock_tenant(session: AsyncSession, tenant_id: UUID) -> Tenant:
    result = await session.execute(select(Tenant).where(Tenant.id == tenant_id).with_for_update())
    tenant = result.scalar_one_or_none()
    if tenant is None:
        raise HTTPException(status_code=404, detail="tenant_not_found")
    return tenant


def _tenant_read(tenant: Tenant, role: str) -> TenantRead:
    return TenantRead(
        id=tenant.id,
        name=tenant.name,
        description=tenant.description,
        status=tenant.status,
        created_at=tenant.created_at,
        role=role,
    )


def _audit(actor: User, tenant: Tenant, action: str, details: dict) -> AuditLog:
    return AuditLog(
        actor_user_id=actor.id,
        tenant_id=tenant.id,
        action=action,
        resource_type="tenant",
        resource_id=str(tenant.id),
        details=sanitize_audit_details(attach_request_id(details)),
    )


async def _member_read(session: AsyncSession, membership: TenantMembership) -> TenantMemberRead:
    user = await session.get(User, membership.user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="user_not_found")
    return TenantMemberRead(
        user_id=user.id,
        email=user.email,
        display_name=user.display_name,
        role=membership.role,
        is_active=membership.is_active,
        account_active=user.is_active,
    )


@router.post("", response_model=TenantRead, status_code=status.HTTP_201_CREATED)
async def create_tenant(
    payload: TenantCreate,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> TenantRead:
    tenant = Tenant(name=payload.name, description=payload.description, created_by=user.id)
    session.add(tenant)
    await session.flush()
    session.add(TenantMembership(tenant_id=tenant.id, user_id=user.id, role="owner"))
    session.add(_audit(user, tenant, "tenant.created", {"name": tenant.name}))
    await session.commit()
    await session.refresh(tenant)
    return _tenant_read(tenant, "owner")


@router.get("", response_model=list[TenantRead])
async def list_tenants(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
    tenant_status: TenantStatusFilter = None,
    limit: PageLimit = DEFAULT_PAGE_SIZE,
    offset: PageOffset = 0,
) -> list[TenantRead]:
    if user.global_role == "super_admin":
        statement = select(Tenant)
        if tenant_status is not None:
            statement = statement.where(Tenant.status == tenant_status)
        result = await session.execute(
            statement.order_by(Tenant.created_at.desc(), Tenant.id).limit(limit).offset(offset)
        )
        return [_tenant_read(tenant, "super_admin") for tenant in result.scalars()]
    # Members only ever see active tenants: asking for "suspended" yields nothing rather than
    # revealing that their own tenant was suspended.
    statement = (
        select(Tenant, TenantMembership.role)
        .join(TenantMembership, TenantMembership.tenant_id == Tenant.id)
        .where(
            TenantMembership.user_id == user.id,
            TenantMembership.is_active.is_(True),
            Tenant.status == "active",
        )
    )
    if tenant_status is not None:
        statement = statement.where(Tenant.status == tenant_status)
    result = await session.execute(
        statement.order_by(Tenant.created_at.desc(), Tenant.id).limit(limit).offset(offset)
    )
    return [_tenant_read(tenant, role) for tenant, role in result.all()]


@router.get("/{tenant_id}", response_model=TenantRead)
async def get_tenant(
    tenant_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> TenantRead:
    tenant = await session.get(Tenant, tenant_id)
    if tenant is None:
        raise HTTPException(status_code=404, detail="tenant_not_found")
    role = await tenant_role(session, tenant_id, user)
    if role is None:
        raise HTTPException(status_code=404, detail="tenant_not_found")
    return _tenant_read(tenant, role)


@router.patch("/{tenant_id}", response_model=TenantRead)
async def update_tenant(
    tenant_id: UUID,
    payload: TenantUpdate,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> TenantRead:
    tenant = await _lock_tenant(session, tenant_id)
    role = await require_tenant_role(session, tenant_id, user, {"owner", "admin", "super_admin"})
    changes = payload.model_dump(exclude_unset=True)
    for key, value in changes.items():
        setattr(tenant, key, value)
    session.add(_audit(user, tenant, "tenant.updated", {"changed_fields": sorted(changes)}))
    await session.commit()
    await session.refresh(tenant)
    return _tenant_read(tenant, role)


@router.patch("/{tenant_id}/status", response_model=TenantRead)
async def update_tenant_status(
    tenant_id: UUID,
    payload: TenantStatusUpdate,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> TenantRead:
    """Suspending a tenant is a platform action; owners cannot lock their own tenant out."""
    tenant = await _lock_tenant(session, tenant_id)
    role = await require_tenant_role(session, tenant_id, user, {"super_admin"})
    if tenant.status == payload.status:
        raise HTTPException(status_code=409, detail=f"tenant_already_{payload.status}")
    previous_status = tenant.status
    tenant.status = payload.status
    session.add(
        _audit(
            user,
            tenant,
            "tenant.status_changed",
            {"previous_status": previous_status, "status": payload.status},
        )
    )
    await session.commit()
    await session.refresh(tenant)
    return _tenant_read(tenant, role)


@router.get("/{tenant_id}/projects", response_model=list[ProjectRead])
async def list_tenant_projects(
    tenant_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
    project_status: ProjectStatusFilter = None,
    limit: PageLimit = DEFAULT_PAGE_SIZE,
    offset: PageOffset = 0,
) -> list[ProjectRead]:
    """Tenant owners/admins can enumerate every project in their tenant.

    This mirrors the tenant audit readout, which already exposes project events, so a project the
    caller is not a member of appears with a null ``role`` instead of being hidden.
    """
    if await session.get(Tenant, tenant_id) is None:
        raise HTTPException(status_code=404, detail="tenant_not_found")
    await require_tenant_role(session, tenant_id, user, {"owner", "admin", "super_admin"})
    statement = (
        select(Project, ProjectMembership.role)
        .outerjoin(
            ProjectMembership,
            (ProjectMembership.project_id == Project.id)
            & (ProjectMembership.user_id == user.id)
            & (ProjectMembership.is_active.is_(True)),
        )
        .where(Project.tenant_id == tenant_id)
    )
    if project_status is not None:
        statement = statement.where(Project.status == project_status)
    result = await session.execute(
        statement.order_by(Project.created_at.desc(), Project.id).limit(limit).offset(offset)
    )
    return [
        ProjectRead(
            id=project.id,
            tenant_id=project.tenant_id,
            name=project.name,
            description=project.description,
            repository_url=project.repository_url,
            status=project.status,
            created_at=project.created_at,
            updated_at=project.updated_at,
            role=role,
        )
        for project, role in result.all()
    ]


@router.get("/{tenant_id}/members", response_model=list[TenantMemberRead])
async def list_tenant_members(
    tenant_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
    role: TenantMemberRoleFilter = None,
    account_active: TenantMemberAccountActiveFilter = None,
    limit: PageLimit = DEFAULT_PAGE_SIZE,
    offset: PageOffset = 0,
) -> list[TenantMemberRead]:
    if await session.get(Tenant, tenant_id) is None:
        raise HTTPException(status_code=404, detail="tenant_not_found")
    await require_tenant_role(session, tenant_id, user, {"owner", "admin", "super_admin"})
    statement = select(TenantMembership).where(TenantMembership.tenant_id == tenant_id)
    if role is not None:
        statement = statement.where(TenantMembership.role == role)
    if account_active is not None:
        # A deactivated account keeps its membership row; only the account flag changes.
        statement = statement.join(User, User.id == TenantMembership.user_id).where(
            User.is_active.is_(account_active)
        )
    result = await session.scalars(
        statement.order_by(TenantMembership.created_at, TenantMembership.id)
        .limit(limit)
        .offset(offset)
    )
    return [await _member_read(session, membership) for membership in result.all()]


@router.post("/{tenant_id}/members", response_model=TenantMemberRead, status_code=201)
async def add_tenant_member(
    tenant_id: UUID,
    payload: TenantMemberCreate,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> TenantMemberRead:
    tenant = await _lock_tenant(session, tenant_id)
    actor_role = await require_tenant_role(
        session, tenant_id, user, {"owner", "admin", "super_admin"}
    )
    if actor_role == "admin" and payload.role == "admin":
        raise HTTPException(status_code=403, detail="tenant_role_insufficient")
    target = await session.get(User, payload.user_id)
    if target is None or not target.is_active:
        raise HTTPException(status_code=404, detail="user_not_found")
    result = await session.execute(
        select(TenantMembership).where(
            TenantMembership.tenant_id == tenant_id,
            TenantMembership.user_id == target.id,
        )
    )
    membership = result.scalar_one_or_none()
    if membership is not None and membership.is_active:
        raise HTTPException(status_code=409, detail="tenant_membership_exists")
    action = "tenant.member_added"
    if membership is None:
        membership = TenantMembership(
            tenant_id=tenant_id,
            user_id=target.id,
            role=payload.role,
            is_active=True,
        )
        session.add(membership)
    else:
        membership.role = payload.role
        membership.is_active = True
        action = "tenant.member_reactivated"
    session.add(_audit(user, tenant, action, {"user_id": str(target.id), "role": payload.role}))
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(status_code=409, detail="tenant_membership_exists") from exc
    return await _member_read(session, membership)


@router.delete("/{tenant_id}/members/{member_id}", status_code=204)
async def remove_tenant_member(
    tenant_id: UUID,
    member_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> Response:
    tenant = await _lock_tenant(session, tenant_id)
    actor_role = await require_tenant_role(
        session, tenant_id, user, {"owner", "admin", "super_admin"}
    )
    result = await session.execute(
        select(TenantMembership).where(
            TenantMembership.tenant_id == tenant_id,
            TenantMembership.user_id == member_id,
        )
    )
    membership = result.scalar_one_or_none()
    if membership is None or not membership.is_active:
        raise HTTPException(status_code=404, detail="tenant_member_not_found")
    if membership.role == "owner":
        raise HTTPException(status_code=409, detail="transfer_tenant_owner_before_removal")
    if actor_role == "admin" and membership.role == "admin":
        raise HTTPException(status_code=403, detail="tenant_role_insufficient")

    revoked_count = await session.scalar(
        select(func.count())
        .select_from(ProjectMembership)
        .where(
            ProjectMembership.tenant_id == tenant_id,
            ProjectMembership.user_id == member_id,
            ProjectMembership.is_active.is_(True),
        )
    )
    await session.execute(
        update(ProjectMembership)
        .where(
            ProjectMembership.tenant_id == tenant_id,
            ProjectMembership.user_id == member_id,
            ProjectMembership.is_active.is_(True),
        )
        .values(is_active=False)
    )
    membership.is_active = False
    session.add(
        _audit(
            user,
            tenant,
            "tenant.member_removed",
            {
                "user_id": str(member_id),
                "project_memberships_revoked": revoked_count or 0,
            },
        )
    )
    await session.commit()
    return Response(status_code=204)


@router.patch("/{tenant_id}/members/{member_id}", response_model=TenantMemberRead)
async def update_tenant_member_role(
    tenant_id: UUID,
    member_id: UUID,
    payload: TenantMemberRoleUpdate,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> TenantMemberRead:
    tenant = await _lock_tenant(session, tenant_id)
    await require_tenant_role(session, tenant_id, user, {"owner", "super_admin"})
    membership = (
        await session.execute(
            select(TenantMembership).where(
                TenantMembership.tenant_id == tenant_id,
                TenantMembership.user_id == member_id,
            )
        )
    ).scalar_one_or_none()
    if membership is None or not membership.is_active:
        raise HTTPException(status_code=404, detail="tenant_member_not_found")
    if membership.role == "owner":
        raise HTTPException(status_code=409, detail="transfer_tenant_owner_before_role_change")
    if membership.role != payload.role:
        previous_role = membership.role
        membership.role = payload.role
        session.add(
            _audit(
                user,
                tenant,
                "tenant.member_role_changed",
                {
                    "user_id": str(member_id),
                    "previous_role": previous_role,
                    "role": payload.role,
                },
            )
        )
        await session.commit()
    return await _member_read(session, membership)


@router.post("/{tenant_id}/transfer-owner", response_model=TenantMemberRead)
async def transfer_tenant_owner(
    tenant_id: UUID,
    payload: TenantOwnershipTransfer,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> TenantMemberRead:
    tenant = await _lock_tenant(session, tenant_id)
    actor_role = await require_tenant_role(session, tenant_id, user, {"owner", "super_admin"})
    target_membership_result = await session.execute(
        select(TenantMembership).where(
            TenantMembership.tenant_id == tenant_id,
            TenantMembership.user_id == payload.user_id,
            TenantMembership.is_active.is_(True),
        )
    )
    target_membership = target_membership_result.scalar_one_or_none()
    if target_membership is None:
        raise HTTPException(status_code=404, detail="active_tenant_member_not_found")
    # Ownership must land on someone who can actually sign in, otherwise the tenant is orphaned.
    target_user = await session.get(User, payload.user_id)
    if target_user is None or not target_user.is_active:
        raise HTTPException(status_code=409, detail="user_not_active")
    if target_membership.role == "owner":
        return await _member_read(session, target_membership)

    owners = await session.scalars(
        select(TenantMembership).where(
            TenantMembership.tenant_id == tenant_id,
            TenantMembership.role == "owner",
            TenantMembership.is_active.is_(True),
        )
    )
    for owner in owners:
        owner.role = "admin"
    target_membership.role = "owner"
    session.add(
        _audit(
            user,
            tenant,
            "tenant.owner_transferred",
            {"new_owner_user_id": str(payload.user_id), "actor_role": actor_role},
        )
    )
    await session.commit()
    return await _member_read(session, target_membership)


@router.get("/{tenant_id}/audit", response_model=list[AuditLogRead])
async def list_tenant_audit_log(
    tenant_id: UUID,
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
    if await session.get(Tenant, tenant_id) is None:
        raise HTTPException(status_code=404, detail="tenant_not_found")
    await require_tenant_role(session, tenant_id, user, {"owner", "admin", "super_admin"})
    statement = select(AuditLog).where(AuditLog.tenant_id == tenant_id)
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
