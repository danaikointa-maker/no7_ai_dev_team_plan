"""Greenfield task metadata; intentionally not a queue or execution interface."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from no7_api.auth import get_current_user
from no7_api.database import get_db_session
from no7_api.models import AuditLog, CentralTask, Project, Tenant, User
from no7_api.pagination import DEFAULT_PAGE_SIZE, PageLimit, PageOffset
from no7_api.policy import require_project_role
from no7_api.projects import _lock_project
from no7_api.redaction import attach_request_id, sanitize_audit_details

router = APIRouter(prefix="/api/v1/projects/{project_id}/tasks", tags=["central tasks"])
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]


class TaskCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: Title


class TaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    project_id: UUID
    title: str
    status: str
    version: int
    created_by: UUID
    created_at: datetime


class TaskUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: Title
    # Leave room for the increment in a signed 32-bit database integer.
    version: Annotated[int, Field(strict=True, ge=1, le=2147483646)]


async def _require_task_writable(session: AsyncSession, project: Project) -> None:
    # _lock_project already holds the tenant lock; do not let global admins
    # bypass suspension through their project-role override.
    tenant_status = await session.scalar(
        select(Tenant.status).where(Tenant.id == project.tenant_id)
    )
    if tenant_status != "active":
        raise HTTPException(status_code=409, detail="tenant_suspended")
    if project.status == "archived":
        raise HTTPException(status_code=409, detail="project_archived")


@router.post("", response_model=TaskRead, status_code=status.HTTP_201_CREATED)
async def create_task(
    project_id: UUID,
    payload: TaskCreate,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> CentralTask:
    project = await _lock_project(session, project_id)
    await require_project_role(session, project_id, user, {"owner", "developer", "super_admin"})
    await _require_task_writable(session, project)
    task = CentralTask(
        tenant_id=project.tenant_id, project_id=project.id, title=payload.title, created_by=user.id
    )
    session.add(task)
    await session.flush()
    session.add(
        AuditLog(
            actor_user_id=user.id,
            tenant_id=project.tenant_id,
            project_id=project.id,
            action="task.created",
            resource_type="task",
            resource_id=str(task.id),
            details=sanitize_audit_details(attach_request_id({})),
        )
    )
    await session.commit()
    await session.refresh(task)
    return task


@router.get("", response_model=list[TaskRead])
async def list_tasks(
    project_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
    limit: PageLimit = DEFAULT_PAGE_SIZE,
    offset: PageOffset = 0,
) -> list[CentralTask]:
    if await session.get(Project, project_id) is None:
        raise HTTPException(status_code=404, detail="project_not_found")
    await require_project_role(
        session, project_id, user, {"owner", "developer", "reviewer", "viewer", "super_admin"}
    )
    result = await session.scalars(
        select(CentralTask)
        .where(CentralTask.project_id == project_id)
        .order_by(CentralTask.created_at, CentralTask.id)
        .limit(limit)
        .offset(offset)
    )
    return list(result)


@router.get("/{task_id}", response_model=TaskRead)
async def get_task(
    project_id: UUID,
    task_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> CentralTask:
    await require_project_role(
        session, project_id, user, {"owner", "developer", "reviewer", "viewer", "super_admin"}
    )
    task = await session.scalar(
        select(CentralTask).where(CentralTask.project_id == project_id, CentralTask.id == task_id)
    )
    if task is None:
        raise HTTPException(status_code=404, detail="task_not_found")
    return task


@router.patch("/{task_id}", response_model=TaskRead)
async def update_task(
    project_id: UUID,
    task_id: UUID,
    payload: TaskUpdate,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> CentralTask:
    project = await _lock_project(session, project_id)
    await require_project_role(session, project_id, user, {"owner", "developer", "super_admin"})
    await _require_task_writable(session, project)
    task = await session.scalar(
        select(CentralTask).where(CentralTask.project_id == project_id, CentralTask.id == task_id)
    )
    if task is None:
        raise HTTPException(status_code=404, detail="task_not_found")
    result = await session.execute(
        update(CentralTask)
        .where(
            CentralTask.project_id == project_id,
            CentralTask.id == task_id,
            CentralTask.version == payload.version,
        )
        .values(title=payload.title, version=CentralTask.version + 1)
        .execution_options(synchronize_session=False)
    )
    if result.rowcount != 1:
        raise HTTPException(status_code=409, detail="task_version_conflict")
    session.add(
        AuditLog(
            actor_user_id=user.id,
            tenant_id=project.tenant_id,
            project_id=project.id,
            action="task.updated",
            resource_type="task",
            resource_id=str(task.id),
            details=sanitize_audit_details(attach_request_id({"changed_fields": ["title"]})),
        )
    )
    await session.commit()
    await session.refresh(task)
    return task
