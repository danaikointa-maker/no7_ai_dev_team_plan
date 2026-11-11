from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select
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
from no7_api.policy import project_role, require_project_role, require_tenant_role, tenant_role
from no7_api.redaction import attach_request_id, sanitize_audit_details
from no7_api.schemas import (
    AuditLogRead,
    ProjectCreate,
    ProjectMemberAccountActiveFilter,
    ProjectMemberCreate,
    ProjectMemberRead,
    ProjectMemberRoleFilter,
    ProjectMemberRoleUpdate,
    ProjectRead,
    ProjectStatusFilter,
    ProjectStatusUpdate,
    ProjectTenantFilter,
    ProjectUpdate,
)

router = APIRouter(prefix="/api/v1/projects", tags=["projects"])

# A project starts as "registered"; it becomes "active" when onboarding begins and
# "archived" when it must stop changing. Archived projects can only be restored.
PROJECT_STATUS_TRANSITIONS: dict[str, frozenset[str]] = {
    "registered": frozenset({"active", "archived"}),
    "active": frozenset({"archived"}),
    "archived": frozenset({"active"}),
}


def _require_writable(project: Project) -> None:
    if project.status == "archived":
        raise HTTPException(status_code=409, detail="project_archived")


async def _active_project_owner_count(
    session: AsyncSession, tenant_id: UUID, project_id: UUID
) -> int | None:
    """Count owners who could actually sign in; a deactivated owner protects nobody."""
    return await session.scalar(
        select(func.count())
        .select_from(ProjectMembership)
        .join(User, User.id == ProjectMembership.user_id)
        .where(
            ProjectMembership.tenant_id == tenant_id,
            ProjectMembership.project_id == project_id,
            ProjectMembership.role == "owner",
            ProjectMembership.is_active.is_(True),
            User.is_active.is_(True),
        )
    )


async def _lock_project(session: AsyncSession, project_id: UUID) -> Project:
    result = await session.execute(
        select(Project).where(Project.id == project_id).with_for_update()
    )
    project = result.scalar_one_or_none()
    if project is None:
        raise HTTPException(status_code=404, detail="project_not_found")
    # Serialize mutations with tenant-member revocation and other tenant-scoped changes.
    await session.execute(select(Tenant.id).where(Tenant.id == project.tenant_id).with_for_update())
    return project


def _project_read(project: Project, role: str | None) -> ProjectRead:
    return ProjectRead(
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


def _audit(actor: User, project: Project, action: str, details: dict) -> AuditLog:
    return AuditLog(
        actor_user_id=actor.id,
        tenant_id=project.tenant_id,
        project_id=project.id,
        action=action,
        resource_type="project",
        resource_id=str(project.id),
        details=sanitize_audit_details(attach_request_id(details)),
    )


@router.post("", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
async def create_project(
    payload: ProjectCreate,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> ProjectRead:
    # Prevent a concurrent member deactivation from leaving a new active membership behind.
    tenant = await session.scalar(
        select(Tenant).where(Tenant.id == payload.tenant_id).with_for_update()
    )
    if tenant is None:
        raise HTTPException(status_code=404, detail="tenant_not_found")
    await require_tenant_role(session, payload.tenant_id, user, {"owner", "admin", "super_admin"})
    # Suspension stops new work even for a super admin; restoring the tenant reopens creation.
    if tenant.status != "active":
        raise HTTPException(status_code=409, detail="tenant_suspended")
    tenant_membership = await session.scalar(
        select(TenantMembership).where(
            TenantMembership.tenant_id == payload.tenant_id,
            TenantMembership.user_id == user.id,
            TenantMembership.is_active.is_(True),
        )
    )
    if tenant_membership is None and user.global_role != "super_admin":
        raise HTTPException(status_code=404, detail="tenant_not_found")
    project = Project(
        tenant_id=payload.tenant_id,
        name=payload.name,
        description=payload.description,
        repository_url=payload.repository_url,
        created_by=user.id,
    )
    session.add(project)
    await session.flush()
    if tenant_membership is not None:
        session.add(
            ProjectMembership(
                tenant_id=project.tenant_id,
                project_id=project.id,
                user_id=user.id,
                role="owner",
            )
        )
    session.add(_audit(user, project, "project.created", {"name": project.name}))
    await session.commit()
    await session.refresh(project)
    return _project_read(project, "owner" if tenant_membership is not None else "super_admin")


@router.get("", response_model=list[ProjectRead])
async def list_projects(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
    tenant_filter: ProjectTenantFilter = None,
    project_status: ProjectStatusFilter = None,
    limit: PageLimit = DEFAULT_PAGE_SIZE,
    offset: PageOffset = 0,
) -> list[ProjectRead]:
    if user.global_role == "super_admin":
        statement = select(Project)
        if tenant_filter is not None:
            statement = statement.where(Project.tenant_id == tenant_filter)
        if project_status is not None:
            statement = statement.where(Project.status == project_status)
        result = await session.execute(
            statement.order_by(Project.created_at.desc(), Project.id).limit(limit).offset(offset)
        )
        return [_project_read(project, "super_admin") for project in result.scalars()]

    statement = (
        select(Project, ProjectMembership.role)
        .join(ProjectMembership, ProjectMembership.project_id == Project.id)
        .join(
            TenantMembership,
            (TenantMembership.tenant_id == Project.tenant_id)
            & (TenantMembership.user_id == user.id),
        )
        .join(Tenant, Tenant.id == Project.tenant_id)
        .where(
            ProjectMembership.user_id == user.id,
            ProjectMembership.is_active.is_(True),
            TenantMembership.is_active.is_(True),
            Tenant.status == "active",
        )
    )
    if tenant_filter is not None:
        # Membership already bounds the result set, so this only narrows a caller's own projects.
        statement = statement.where(Project.tenant_id == tenant_filter)
    if project_status is not None:
        statement = statement.where(Project.status == project_status)
    result = await session.execute(
        statement.order_by(Project.created_at.desc(), Project.id).limit(limit).offset(offset)
    )
    return [_project_read(project, role) for project, role in result.all()]


@router.get("/{project_id}", response_model=ProjectRead)
async def get_project(
    project_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> ProjectRead:
    result = await session.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if project is None:
        raise HTTPException(status_code=404, detail="project_not_found")
    role = await project_role(session, project_id, user)
    if role is None:
        # Mirrors the tenant project listing: an administrator of the tenant can open a project they
        # are not a member of, again with a null role. Anyone else gets the non-disclosing 404.
        if await tenant_role(session, project.tenant_id, user) not in {
            "owner",
            "admin",
            "super_admin",
        }:
            raise HTTPException(status_code=404, detail="project_not_found")
    return _project_read(project, role)


@router.patch("/{project_id}", response_model=ProjectRead)
async def update_project(
    project_id: UUID,
    payload: ProjectUpdate,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> ProjectRead:
    project = await _lock_project(session, project_id)
    role = await require_project_role(session, project_id, user, {"owner", "super_admin"})
    _require_writable(project)
    changes = payload.model_dump(exclude_unset=True)
    for key, value in changes.items():
        setattr(project, key, value)
    session.add(_audit(user, project, "project.updated", {"changed_fields": sorted(changes)}))
    await session.commit()
    await session.refresh(project)
    return _project_read(project, role)


@router.patch("/{project_id}/status", response_model=ProjectRead)
async def update_project_status(
    project_id: UUID,
    payload: ProjectStatusUpdate,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> ProjectRead:
    project = await _lock_project(session, project_id)
    role = await require_project_role(session, project_id, user, {"owner", "super_admin"})
    if project.status == payload.status:
        raise HTTPException(status_code=409, detail=f"project_already_{payload.status}")
    if payload.status not in PROJECT_STATUS_TRANSITIONS.get(project.status, frozenset()):
        raise HTTPException(status_code=409, detail="project_status_transition_not_allowed")
    previous_status = project.status
    project.status = payload.status
    session.add(
        _audit(
            user,
            project,
            "project.status_changed",
            {"previous_status": previous_status, "status": payload.status},
        )
    )
    await session.commit()
    await session.refresh(project)
    return _project_read(project, role)


@router.get("/{project_id}/members", response_model=list[ProjectMemberRead])
async def list_project_members(
    project_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
    role: ProjectMemberRoleFilter = None,
    account_active: ProjectMemberAccountActiveFilter = None,
    limit: PageLimit = DEFAULT_PAGE_SIZE,
    offset: PageOffset = 0,
) -> list[ProjectMemberRead]:
    project = await session.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="project_not_found")
    actor_role = await project_role(session, project_id, user)
    if actor_role not in {"owner", "super_admin"}:
        if actor_role is not None:
            raise HTTPException(status_code=403, detail="project_role_insufficient")
        # Tenant administrators already audit this project and read its detail, so they may also see
        # who is on it. Everyone else keeps the non-disclosing 404.
        if await tenant_role(session, project.tenant_id, user) not in {
            "owner",
            "admin",
            "super_admin",
        }:
            raise HTTPException(status_code=404, detail="project_not_found")
    statement = (
        select(User, ProjectMembership.role, ProjectMembership.is_active)
        .join(ProjectMembership, ProjectMembership.user_id == User.id)
        .join(
            TenantMembership,
            (TenantMembership.tenant_id == ProjectMembership.tenant_id)
            & (TenantMembership.user_id == ProjectMembership.user_id),
        )
        .where(
            ProjectMembership.project_id == project_id,
            TenantMembership.is_active.is_(True),
        )
    )
    if role is not None:
        statement = statement.where(ProjectMembership.role == role)
    if account_active is not None:
        statement = statement.where(User.is_active.is_(account_active))
    result = await session.execute(
        statement.order_by(User.email, User.id).limit(limit).offset(offset)
    )
    return [
        ProjectMemberRead(
            user_id=member.id,
            email=member.email,
            display_name=member.display_name,
            role=role,
            is_active=is_active,
            account_active=member.is_active,
        )
        for member, role, is_active in result.all()
    ]


@router.post("/{project_id}/members", response_model=ProjectMemberRead, status_code=201)
async def add_project_member(
    project_id: UUID,
    payload: ProjectMemberCreate,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> ProjectMemberRead:
    project = await _lock_project(session, project_id)
    await require_project_role(session, project_id, user, {"owner", "super_admin"})
    _require_writable(project)
    target = await session.get(User, payload.user_id)
    if target is None or not target.is_active:
        raise HTTPException(status_code=404, detail="user_not_found")
    tenant_membership = await session.scalar(
        select(TenantMembership).where(
            TenantMembership.tenant_id == project.tenant_id,
            TenantMembership.user_id == target.id,
            TenantMembership.is_active.is_(True),
        )
    )
    if tenant_membership is None:
        raise HTTPException(status_code=404, detail="active_tenant_member_not_found")

    result = await session.execute(
        select(ProjectMembership).where(
            ProjectMembership.project_id == project_id,
            ProjectMembership.user_id == payload.user_id,
        )
    )
    membership = result.scalar_one_or_none()
    if membership is not None and membership.is_active:
        raise HTTPException(status_code=409, detail="project_membership_exists")
    action = "project.member_added"
    if membership is None:
        membership = ProjectMembership(
            tenant_id=project.tenant_id,
            project_id=project_id,
            user_id=target.id,
            role=payload.role,
            is_active=True,
        )
        session.add(membership)
    else:
        membership.role = payload.role
        membership.is_active = True
        action = "project.member_reactivated"
    session.add(_audit(user, project, action, {"user_id": str(target.id), "role": payload.role}))
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(status_code=409, detail="project_membership_exists") from exc
    return ProjectMemberRead(
        user_id=target.id,
        email=target.email,
        display_name=target.display_name,
        role=payload.role,
        is_active=True,
        account_active=True,
    )


@router.delete("/{project_id}/members/{member_id}", status_code=204)
async def remove_project_member(
    project_id: UUID,
    member_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> Response:
    project = await _lock_project(session, project_id)
    await require_project_role(session, project_id, user, {"owner", "super_admin"})
    membership_result = await session.execute(
        select(ProjectMembership).where(
            ProjectMembership.project_id == project_id,
            ProjectMembership.user_id == member_id,
            ProjectMembership.is_active.is_(True),
        )
    )
    membership = membership_result.scalar_one_or_none()
    if membership is None:
        raise HTTPException(status_code=404, detail="project_member_not_found")
    if membership.role == "owner":
        owner_count = await _active_project_owner_count(session, project.tenant_id, project_id)
        if owner_count is not None and owner_count <= 1:
            raise HTTPException(status_code=409, detail="project_requires_an_active_owner")
    membership.is_active = False
    session.add(_audit(user, project, "project.member_removed", {"user_id": str(member_id)}))
    await session.commit()
    return Response(status_code=204)


@router.patch("/{project_id}/members/{member_id}", response_model=ProjectMemberRead)
async def update_project_member_role(
    project_id: UUID,
    member_id: UUID,
    payload: ProjectMemberRoleUpdate,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> ProjectMemberRead:
    project = await _lock_project(session, project_id)
    await require_project_role(session, project_id, user, {"owner", "super_admin"})
    membership = (
        await session.execute(
            select(ProjectMembership).where(
                ProjectMembership.project_id == project_id,
                ProjectMembership.user_id == member_id,
                ProjectMembership.is_active.is_(True),
            )
        )
    ).scalar_one_or_none()
    if membership is None:
        raise HTTPException(status_code=404, detail="project_member_not_found")
    member = await session.get(User, member_id)
    if member is None:
        raise HTTPException(status_code=404, detail="project_member_not_found")
    # An owner who cannot sign in cannot manage the project, so ownership needs an active account.
    if payload.role == "owner" and not member.is_active:
        raise HTTPException(status_code=409, detail="user_not_active")
    if membership.role == "owner" and payload.role != "owner":
        owner_count = await _active_project_owner_count(session, project.tenant_id, project_id)
        if owner_count is not None and owner_count <= 1:
            raise HTTPException(status_code=409, detail="project_requires_an_active_owner")
    if membership.role != payload.role:
        previous_role = membership.role
        membership.role = payload.role
        session.add(
            _audit(
                user,
                project,
                "project.member_role_changed",
                {
                    "user_id": str(member_id),
                    "previous_role": previous_role,
                    "role": payload.role,
                },
            )
        )
        await session.commit()
    return ProjectMemberRead(
        user_id=member.id,
        email=member.email,
        display_name=member.display_name,
        role=membership.role,
        is_active=membership.is_active,
        account_active=member.is_active,
    )


@router.get("/{project_id}/audit", response_model=list[AuditLogRead])
async def list_project_audit_log(
    project_id: UUID,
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
    project = await session.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="project_not_found")
    role = await project_role(session, project_id, user)
    if role not in {"owner", "super_admin"}:
        if role is not None:
            raise HTTPException(status_code=403, detail="project_role_insufficient")
        # A tenant administrator may audit any project in their tenant, matching the tenant trail
        # that already exposes these events. Anyone else still gets the non-disclosing 404.
        if await tenant_role(session, project.tenant_id, user) not in {
            "owner",
            "admin",
            "super_admin",
        }:
            raise HTTPException(status_code=404, detail="project_not_found")
    statement = select(AuditLog).where(AuditLog.project_id == project_id)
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
