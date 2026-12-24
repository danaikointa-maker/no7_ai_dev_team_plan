"""Opt-in project-scoped, human-requested local model advice."""

import json
import threading
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from no7_api.auth import get_current_user
from no7_api.database import get_db_session
from no7_api.local_ollama_adapter import LocalModelError, generate_advice
from no7_api.models import AuditLog, User
from no7_api.redaction import attach_request_id
from no7_api.schemas import UnifiedWorkPlannerReviewPlanId
from no7_api.settings import get_settings
from no7_api.unified_work_planner_reviews import (
    _readable_project,
    _require_planner_review_access,
    get_unified_work_planner_review,
)
from no7_api.unified_work_registry import SENSITIVE_VALUE_PATTERNS


class PrivateAdviceRoute(APIRoute):
    """Never reflect submitted content in advice request validation errors."""

    def get_route_handler(self):
        original = super().get_route_handler()

        async def handler(request: Request):
            try:
                return await original(request)
            except RequestValidationError:
                raise HTTPException(
                    status_code=422, detail="local_advice_invalid_request"
                ) from None

        return handler


router = APIRouter(
    prefix="/api/v1/projects/{project_id}/unified-work",
    tags=["local advice"],
    route_class=PrivateAdviceRoute,
)
_inference_lock = threading.Lock()


def _bounded_generate(prompt: str) -> dict[str, str]:
    if not _inference_lock.acquire(blocking=False):
        raise LocalModelError("local_model_busy")
    try:
        return generate_advice(prompt, enabled=True)
    finally:
        _inference_lock.release()


class AdviceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message: str = Field(min_length=1, max_length=3000)
    plan_id: UnifiedWorkPlannerReviewPlanId | None = None
    data_confirmed: Literal[True]

    @field_validator("data_confirmed", mode="before")
    @classmethod
    def require_explicit_confirmation(cls, value: object) -> object:
        if value is not True:
            raise ValueError("explicit_confirmation_required")
        return value


@router.post("/local-advice")
async def local_advice(
    project_id: UUID,
    body: AdviceRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> dict[str, str]:
    project = await _readable_project(session, project_id)
    await _require_planner_review_access(session, project, user)
    if not get_settings().local_ollama_enabled:
        raise HTTPException(status_code=503, detail="local_advice_disabled")
    if not body.message.strip():
        raise HTTPException(status_code=400, detail="local_advice_invalid_request")
    if any(pattern.search(body.message) for pattern in SENSITIVE_VALUE_PATTERNS):
        raise HTTPException(status_code=400, detail="local_advice_invalid_request")
    prompt = "User request:\n" + body.message
    if body.plan_id is not None:
        review = await get_unified_work_planner_review(project_id, body.plan_id, session, user)
        report = review.model_dump()
        # Only finite structural fields, excluding names, IDs, paths and references.
        projection = {
            "risk_class": report["risk_class"],
            "plan_status": report["plan_status"],
            "declared_plan_gates": report["declared_plan_gates"],
            "packages": [
                {
                    key: item[key]
                    for key in (
                        "department",
                        "action",
                        "dependency_count",
                        "declared_required_gates",
                    )
                }
                for item in report["package_reviews"]
            ],
        }
        prompt += "\nAuthorized plan structural metadata:\n" + json.dumps(projection)
    session.add(
        AuditLog(
            actor_user_id=user.id,
            tenant_id=project.tenant_id,
            project_id=project.id,
            action="local_advice.requested",
            resource_type="project",
            resource_id=str(project.id),
            details=attach_request_id({"plan_included": body.plan_id is not None}),
        )
    )
    try:
        await session.commit()
    except SQLAlchemyError:
        await session.rollback()
        raise HTTPException(status_code=503, detail="local_advice_unavailable") from None
    try:
        return await run_in_threadpool(_bounded_generate, prompt)
    except LocalModelError:
        raise HTTPException(status_code=503, detail="local_advice_unavailable") from None
