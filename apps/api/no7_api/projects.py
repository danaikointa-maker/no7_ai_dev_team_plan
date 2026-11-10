from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from no7_api.auth import get_current_user
from no7_api.database import get_db_session
from no7_api.models import AuditLog, Project, ProjectMembership, User
from no7_api.policy import project_role, require_project_role
from no7_api.schemas import (
    ProjectCreate,
    ProjectMemberCreate,
    ProjectMemberRead,
    ProjectRead,
    ProjectUpdate,
)

router = APIRouter(prefix="/api/v1/projects", tags=["projects"])


async def _lock_project(session: AsyncSession, project_id: UUID) -> Project:
    result = await session.execute(
        select(Project).where(Project.id == project_id).with_for_update()
    )
    project = result.scalar_one_or_none()
    if project is None:
        raise HTTPException(status_code=404, detail="project_not_found")
    return project


def _project_read(project: Project, role: str) -> ProjectRead:
    return ProjectRead(
        id=project.id,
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
        project_id=project.id,
        action=action,
        resource_type="project",
        resource_id=str(project.id),
        details=details,
    )


@router.post("", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
async def create_project(
    payload: ProjectCreate,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> ProjectRead:
    project = Project(
        name=payload.name,
        description=payload.description,
        repository_url=payload.repository_url,
        created_by=user.id,
    )
    session.add(project)
    await session.flush()
    session.add(ProjectMembership(project_id=project.id, user_id=user.id, role="owner"))
    session.add(_audit(user, project, "project.created", {"name": project.name}))
    await session.commit()
    await session.refresh(project)
    return _project_read(project, "owner")


@router.get("", response_model=list[ProjectRead])
async def list_projects(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> list[ProjectRead]:
    if user.global_role == "super_admin":
        result = await session.execute(select(Project).order_by(Project.created_at.desc()))
        return [_project_read(project, "super_admin") for project in result.scalars()]

    result = await session.execute(
        select(Project, ProjectMembership.role)
        .join(ProjectMembership, ProjectMembership.project_id == Project.id)
        .where(ProjectMembership.user_id == user.id, ProjectMembership.is_active.is_(True))
        .order_by(Project.created_at.desc())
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
    changes = payload.model_dump(exclude_unset=True)
    for key, value in changes.items():
        setattr(project, key, value)
    session.add(_audit(user, project, "project.updated", {"changed_fields": sorted(changes)}))
    await session.commit()
    await session.refresh(project)
    return _project_read(project, role)


@router.get("/{project_id}/members", response_model=list[ProjectMemberRead])
async def list_project_members(
    project_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> list[ProjectMemberRead]:
    if await session.get(Project, project_id) is None:
        raise HTTPException(status_code=404, detail="project_not_found")
    await require_project_role(session, project_id, user, {"owner", "super_admin"})
    result = await session.execute(
        select(User, ProjectMembership.role, ProjectMembership.is_active)
        .join(ProjectMembership, ProjectMembership.user_id == User.id)
        .where(ProjectMembership.project_id == project_id)
        .order_by(User.email)
    )
    return [
        ProjectMemberRead(
            user_id=member.id,
            email=member.email,
            display_name=member.display_name,
            role=role,
            is_active=is_active,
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
    target = await session.get(User, payload.user_id)
    if target is None or not target.is_active:
        raise HTTPException(status_code=404, detail="user_not_found")
    existing = await session.execute(
        select(ProjectMembership).where(
            ProjectMembership.project_id == project_id,
            ProjectMembership.user_id == payload.user_id,
        )
    )
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(status_code=409, detail="project_membership_exists")
    session.add(ProjectMembership(project_id=project_id, user_id=target.id, role=payload.role))
    session.add(
        _audit(
            user, project, "project.member_added", {"user_id": str(target.id), "role": payload.role}
        )
    )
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
        )
    )
    membership = membership_result.scalar_one_or_none()
    if membership is None:
        raise HTTPException(status_code=404, detail="project_member_not_found")
    if membership.role == "owner":
        owner_count = await session.scalar(
            select(func.count())
            .select_from(ProjectMembership)
            .where(
                ProjectMembership.project_id == project_id,
                ProjectMembership.role == "owner",
                ProjectMembership.is_active.is_(True),
            )
        )
        if owner_count is not None and owner_count <= 1:
            raise HTTPException(status_code=409, detail="project_requires_an_active_owner")
    await session.delete(membership)
    session.add(_audit(user, project, "project.member_removed", {"user_id": str(member_id)}))
    await session.commit()
    return Response(status_code=204)
