"""RBAC-scoped read-only planner/reviewer access to one persisted Unified Work plan.

U16 accepts no plan body and makes no write. It reads only the immutable U7
plan already stored under the requested tenant/project scope, then produces a
deterministic structural report. It has no source/artifact reader, model client,
shell/test runner, queue, scheduler, worker, lifecycle/runtime mutation, Kanbo,
Lamplark, GitHub, release, deployment, delivery, or external-dispatch client.
"""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from no7_api.auth import get_current_user
from no7_api.database import get_db_session
from no7_api.models import Project, UnifiedWorkRecord, User
from no7_api.policy import project_role, tenant_role
from no7_api.schemas import (
    UnifiedWorkPlannerReview,
    UnifiedWorkPlannerReviewPlanId,
)
from no7_api.unified_work_planner_reviewer import (
    UnifiedWorkPlannerReviewerDigestMismatch,
    UnifiedWorkPlannerReviewerError,
    read_only_planner_reviewer_report,
)

router = APIRouter(
    prefix="/api/v1/projects/{project_id}/unified-work/planner-reviews",
    tags=["unified work planner reviews"],
)


async def _readable_project(session: AsyncSession, project_id: UUID) -> Project:
    project = await session.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="project_not_found")
    return project


async def _require_planner_review_access(
    session: AsyncSession,
    project: Project,
    user: User,
) -> None:
    """Use project visibility first, then inherited tenant-manager visibility."""

    if await project_role(session, project.id, user) is not None:
        return
    if await tenant_role(session, project.tenant_id, user) in {"owner", "admin", "super_admin"}:
        return
    # Do not reveal that a project exists outside the caller's project scope.
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="project_not_found")


@router.get("/{plan_id}", response_model=UnifiedWorkPlannerReview)
async def get_unified_work_planner_review(
    project_id: UUID,
    plan_id: UnifiedWorkPlannerReviewPlanId,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> UnifiedWorkPlannerReview:
    """Review one stored plan structurally without generating or applying any action."""

    project = await _readable_project(session, project_id)
    await _require_planner_review_access(session, project, user)
    record = await session.scalar(
        select(UnifiedWorkRecord).where(
            UnifiedWorkRecord.tenant_id == project.tenant_id,
            UnifiedWorkRecord.project_id == project.id,
            UnifiedWorkRecord.contract_type == "plan",
            UnifiedWorkRecord.record_key == plan_id,
        )
    )
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="unified_work_planner_review_plan_not_found",
        )
    try:
        report = read_only_planner_reviewer_report(
            record.document,
            persisted_document_sha256=record.document_sha256,
        )
    except UnifiedWorkPlannerReviewerDigestMismatch as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="unified_work_planner_review_document_digest_mismatch",
        ) from error
    except UnifiedWorkPlannerReviewerError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="unified_work_planner_review_invalid_persisted_plan",
        ) from error
    return UnifiedWorkPlannerReview(**report)
