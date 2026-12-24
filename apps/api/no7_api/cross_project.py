"""Signed, projection-only boundary for Kanbo work-state events.

This module intentionally has no worker launcher, shell interface, filesystem
access, GitHub adapter, model invocation, or deployment capability. It accepts
only bounded display-safe work-state events after a No7 project Owner has
explicitly registered the Kanbo project link.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import re
from datetime import UTC, datetime
from typing import Annotated, Any, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Security, status
from fastapi.security import APIKeyHeader
from jsonschema.exceptions import ValidationError as JsonSchemaValidationError
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from pydantic import ValidationError as PydanticValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from no7_api.auth import get_current_user
from no7_api.contracts import validate_cross_project_event
from no7_api.database import get_db_session
from no7_api.models import (
    AuditLog,
    CrossProjectEvent,
    CrossProjectRunCursor,
    KanboProjectLink,
    KanboProjectProjection,
    KanboTaskProjection,
    Project,
    User,
    utc_now,
)
from no7_api.policy import require_project_role
from no7_api.redaction import attach_request_id, sanitize_audit_details
from no7_api.settings import Settings, get_settings

# This records the signed machine boundary in OpenAPI without changing the
# handler's deliberate 401 error codes. The companion key-id and timestamp
# headers and the raw-body HMAC verification remain mandatory in the route.
kanbo_hmac_signature_scheme = APIKeyHeader(
    name="x-no7-signature",
    scheme_name="KanboHmacSignature",
    description="HMAC signature; x-no7-key-id and x-no7-timestamp are also required.",
    auto_error=False,
)

router = APIRouter(prefix="/api/v1/integrations", tags=["cross-project integration"])
logger = logging.getLogger("no7_api.cross_project")

MAX_EVENT_BYTES = 64 * 1024
SAFE_PLATFORM_ID = r"^[A-Za-z0-9._:-]{1,128}$"
SAFE_TASK_KEY = r"^[A-Za-z][A-Za-z0-9_-]{0,31}-[1-9][0-9]{0,8}$"
EVENT_TYPES = frozenset(
    {
        "kanbo.project.created",
        "kanbo.project.mapped",
        "kanbo.task.created",
        "kanbo.task.assigned",
        "kanbo.task.status_changed",
        "kanbo.local_source.plan_approved",
    }
)
TASK_EVENT_TYPES = frozenset(
    {
        "kanbo.task.created",
        "kanbo.task.assigned",
        "kanbo.task.status_changed",
    }
)
ALL_PROJECT_ROLES = {"owner", "developer", "reviewer", "viewer", "super_admin"}
MANAGER_PROJECT_ROLES = {"owner", "super_admin"}


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class WorkTaskState(_StrictModel):
    key: str = Field(min_length=3, max_length=64, pattern=SAFE_TASK_KEY)
    column: Literal["backlog", "progress", "review", "done"]
    priority: Literal["high", "urgent"] | None = None
    points: int | None = Field(default=None, ge=0, le=100)
    assignee_ids: list[str] = Field(default_factory=list, max_length=30)

    @field_validator("assignee_ids")
    @classmethod
    def safe_assignee_ids(cls, values: list[str]) -> list[str]:
        if len(set(values)) != len(values):
            raise ValueError("assignee_ids must not contain duplicates")
        if any(not re.fullmatch(SAFE_PLATFORM_ID, value) for value in values):
            raise ValueError("assignee_ids must use bounded platform IDs")
        return values


class TaskPayload(_StrictModel):
    task: WorkTaskState


class ProjectCreatedPayload(_StrictModel):
    projection_scope: Literal["work_state"]


class ProjectMappedPayload(_StrictModel):
    no7_tenant_id: UUID
    no7_project_id: UUID


class LocalSourcePlanPayload(_StrictModel):
    # A plan ID is an opaque Kanbo audit identifier. It is not a folder path,
    # file name, command, or source reference.
    plan_id: str = Field(min_length=1, max_length=128, pattern=SAFE_PLATFORM_ID)
    task_count: int = Field(ge=0, le=16)
    projection_scope: Literal["work_state"]


class CrossProjectEnvelope(_StrictModel):
    event_id: UUID
    event_type: Literal[
        "kanbo.project.created",
        "kanbo.project.mapped",
        "kanbo.task.created",
        "kanbo.task.assigned",
        "kanbo.task.status_changed",
        "kanbo.local_source.plan_approved",
    ]
    schema_version: Literal["1.0"]
    producer: Literal["kanbo"]
    platform_workspace_id: str = Field(min_length=1, max_length=128, pattern=SAFE_PLATFORM_ID)
    platform_project_id: str = Field(min_length=1, max_length=128, pattern=SAFE_PLATFORM_ID)
    platform_task_id: str | None = Field(default=None, max_length=128, pattern=SAFE_PLATFORM_ID)
    run_id: str | None = Field(default=None, max_length=128, pattern=SAFE_PLATFORM_ID)
    agent_id: str | None = Field(default=None, max_length=128, pattern=SAFE_PLATFORM_ID)
    correlation_id: UUID
    sequence: int | None = Field(default=None, ge=0)
    occurred_at: datetime
    recorded_at: datetime
    payload: dict[str, Any]

    @field_validator("occurred_at", "recorded_at")
    @classmethod
    def timestamp_is_aware(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            raise ValueError("timestamps must include a timezone")
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def run_sequence_is_consistent(self) -> CrossProjectEnvelope:
        if self.run_id is not None and self.sequence is None:
            raise ValueError("sequence is required when run_id is present")
        if self.run_id is None and self.sequence is not None:
            raise ValueError("sequence is only valid when run_id is present")
        if self.event_type in TASK_EVENT_TYPES and self.platform_task_id is None:
            raise ValueError("task events require platform_task_id")
        if self.event_type not in TASK_EVENT_TYPES and self.platform_task_id is not None:
            raise ValueError("non-task events must not include platform_task_id")
        return self


class KanboLinkCreate(_StrictModel):
    no7_project_id: UUID
    platform_workspace_id: str = Field(min_length=1, max_length=128, pattern=SAFE_PLATFORM_ID)
    platform_project_id: str = Field(min_length=1, max_length=128, pattern=SAFE_PLATFORM_ID)


class KanboLinkRead(_StrictModel):
    id: UUID
    no7_project_id: UUID
    no7_tenant_id: UUID
    platform_workspace_id: str
    platform_project_id: str
    enabled: bool
    created_at: datetime


class CrossProjectReceipt(_StrictModel):
    event_id: UUID
    status: Literal["accepted", "duplicate"]


class ProjectionTaskRead(_StrictModel):
    platform_task_id: str
    key: str
    column: Literal["backlog", "progress", "review", "done"]
    priority: Literal["high", "urgent"] | None
    points: int | None
    assignee_ids: list[str]
    updated_at: datetime


class ProjectionEventRead(_StrictModel):
    event_id: UUID
    event_type: str
    platform_task_id: str | None
    correlation_id: UUID
    occurred_at: datetime
    received_at: datetime
    payload: dict[str, Any]


class KanboProjectionRead(_StrictModel):
    no7_project_id: UUID
    platform_workspace_id: str
    platform_project_id: str
    last_event_id: UUID | None
    last_event_type: str | None
    last_occurred_at: datetime | None
    last_received_at: datetime | None
    task_counts: dict[str, int]
    tasks: list[ProjectionTaskRead]
    transport: Literal["projection_only"] = "projection_only"
    agent_execution: Literal["disabled"] = "disabled"


def receiver_state(settings: Settings | None = None) -> str:
    """A coarse state safe for /status; never reveal configuration values."""
    resolved = settings or get_settings()
    if not resolved.cross_project_events_enabled:
        return "disabled"
    if (
        not resolved.cross_project_kanbo_hmac_secret
        or len(resolved.cross_project_kanbo_hmac_secret) < 32
    ):
        return "misconfigured"
    return "configured"


def _require_receiver_ready(settings: Settings) -> str:
    if not settings.cross_project_events_enabled:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="cross_project_events_disabled"
        )
    secret = settings.cross_project_kanbo_hmac_secret
    if not secret or len(secret) < 32:
        # A misconfigured endpoint fails closed; it never falls back to OIDC,
        # a token in the body, a default key, or an unsigned event.
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="cross_project_events_not_configured",
        )
    return secret


def signing_message(timestamp: str, body: bytes) -> bytes:
    return timestamp.encode("utf-8") + b"." + body


def expected_signature(secret: str, timestamp: str, body: bytes) -> str:
    # Canonical HS256 encoding shared with Kanbo's node:crypto `base64url`
    # output. The body bytes (not parsed/re-serialized JSON) are signed.
    digest = hmac.new(
        secret.encode("utf-8"), signing_message(timestamp, body), hashlib.sha256
    ).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def verify_signature(secret: str, timestamp: str, body: bytes, signature: str) -> bool:
    return hmac.compare_digest(expected_signature(secret, timestamp, body), signature)


def _as_utc(value: datetime) -> datetime:
    """Normalize values from database drivers that return naive UTC datetimes.

    PostgreSQL timestamptz returns aware values, but keeping this boundary
    explicit prevents a read-only projection from failing if a supported test
    or development database adapter preserves UTC without a tzinfo object.
    """
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _parse_transport_timestamp(value: str, settings: Settings) -> None:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid_integration_timestamp"
        ) from error
    if parsed.tzinfo is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid_integration_timestamp"
        )
    distance = abs((utc_now() - parsed.astimezone(UTC)).total_seconds())
    if distance > settings.cross_project_max_clock_skew_seconds:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="integration_timestamp_out_of_range"
        )


def _validate_payload(event: CrossProjectEnvelope) -> dict[str, Any]:
    """Event registry: reject unrecognised keys rather than sanitize and guess."""
    try:
        if event.event_type in TASK_EVENT_TYPES:
            return TaskPayload.model_validate(event.payload).model_dump(mode="json")
        if event.event_type == "kanbo.project.created":
            return ProjectCreatedPayload.model_validate(event.payload).model_dump(mode="json")
        if event.event_type == "kanbo.project.mapped":
            return ProjectMappedPayload.model_validate(event.payload).model_dump(mode="json")
        if event.event_type == "kanbo.local_source.plan_approved":
            return LocalSourcePlanPayload.model_validate(event.payload).model_dump(mode="json")
    except (ValueError, PydanticValidationError) as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="invalid_cross_project_payload",
        ) from error
    raise HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="unsupported_cross_project_event"
    )


async def _link_for_event(session: AsyncSession, event: CrossProjectEnvelope) -> KanboProjectLink:
    result = await session.execute(
        select(KanboProjectLink)
        .where(
            KanboProjectLink.platform_workspace_id == event.platform_workspace_id,
            KanboProjectLink.platform_project_id == event.platform_project_id,
            KanboProjectLink.enabled.is_(True),
        )
        .with_for_update()
    )
    link = result.scalar_one_or_none()
    if link is None:
        # This is deliberately not a dynamic project/mapping creator. A No7
        # Owner must establish the allow-listed link independently first.
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="kanbo_project_not_linked"
        )
    return link


async def _cursor_accepts(
    session: AsyncSession, link_id: UUID, event: CrossProjectEnvelope
) -> bool:
    if event.run_id is None or event.sequence is None:
        return True
    result = await session.execute(
        select(CrossProjectRunCursor)
        .where(
            CrossProjectRunCursor.link_id == link_id, CrossProjectRunCursor.run_id == event.run_id
        )
        .with_for_update()
    )
    cursor = result.scalar_one_or_none()
    if cursor is not None and event.sequence <= cursor.last_sequence:
        return False
    if cursor is None:
        session.add(
            CrossProjectRunCursor(
                link_id=link_id, run_id=event.run_id, last_sequence=event.sequence
            )
        )
    else:
        cursor.last_sequence = event.sequence
        cursor.updated_at = utc_now()
    return True


async def _project_projection(
    session: AsyncSession,
    link: KanboProjectLink,
    event: CrossProjectEnvelope,
    received_at: datetime,
) -> None:
    result = await session.execute(
        select(KanboProjectProjection)
        .where(KanboProjectProjection.link_id == link.id)
        .with_for_update()
    )
    projection = result.scalar_one_or_none()
    if projection is None:
        session.add(
            KanboProjectProjection(
                link_id=link.id,
                last_event_id=event.event_id,
                last_event_type=event.event_type,
                last_occurred_at=event.occurred_at,
                last_received_at=received_at,
            )
        )
        return
    # An older outbox retry is preserved in the event log but cannot move the
    # materialized current state backwards.
    if projection.last_occurred_at is None or event.occurred_at >= _as_utc(
        projection.last_occurred_at
    ):
        projection.last_event_id = event.event_id
        projection.last_event_type = event.event_type
        projection.last_occurred_at = event.occurred_at
        projection.last_received_at = received_at


async def _task_projection(
    session: AsyncSession,
    link: KanboProjectLink,
    event: CrossProjectEnvelope,
    payload: dict[str, Any],
) -> None:
    if event.event_type not in TASK_EVENT_TYPES or event.platform_task_id is None:
        return
    task = payload["task"]
    result = await session.execute(
        select(KanboTaskProjection)
        .where(
            KanboTaskProjection.link_id == link.id,
            KanboTaskProjection.platform_task_id == event.platform_task_id,
        )
        .with_for_update()
    )
    projection = result.scalar_one_or_none()
    if projection is not None and _as_utc(projection.updated_at) > event.occurred_at:
        return
    if projection is None:
        session.add(
            KanboTaskProjection(
                link_id=link.id,
                platform_task_id=event.platform_task_id,
                key=task["key"],
                column=task["column"],
                priority=task["priority"],
                points=task["points"],
                assignee_ids=task["assignee_ids"],
                updated_at=event.occurred_at,
                last_event_id=event.event_id,
            )
        )
        return
    projection.key = task["key"]
    projection.column = task["column"]
    projection.priority = task["priority"]
    projection.points = task["points"]
    projection.assignee_ids = task["assignee_ids"]
    projection.updated_at = event.occurred_at
    projection.last_event_id = event.event_id


@router.post(
    "/events",
    response_model=CrossProjectReceipt,
    dependencies=[Security(kanbo_hmac_signature_scheme)],
)
async def receive_kanbo_event(
    request: Request,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    x_no7_key_id: Annotated[str | None, Header()] = None,
    x_no7_timestamp: Annotated[str | None, Header()] = None,
    x_no7_signature: Annotated[str | None, Header()] = None,
) -> CrossProjectReceipt:
    """Receive an HMAC-signed Kanbo projection event; no OIDC fallback exists."""
    settings = get_settings()
    secret = _require_receiver_ready(settings)
    if x_no7_key_id != settings.cross_project_kanbo_key_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="unknown_integration_key"
        )
    if not x_no7_timestamp or not x_no7_signature:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="integration_signature_required"
        )
    _parse_transport_timestamp(x_no7_timestamp, settings)
    raw = await request.body()
    if not raw or len(raw) > MAX_EVENT_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="cross_project_event_too_large",
        )
    if not verify_signature(secret, x_no7_timestamp, raw, x_no7_signature):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid_integration_signature"
        )
    try:
        raw_event = json.loads(raw)
        if not isinstance(raw_event, dict):
            raise ValueError("event must be an object")
        validate_cross_project_event(raw_event)
        event = CrossProjectEnvelope.model_validate(raw_event)
    except (
        ValueError,
        TypeError,
        json.JSONDecodeError,
        JsonSchemaValidationError,
        PydanticValidationError,
    ) as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="invalid_cross_project_event"
        ) from error
    payload = _validate_payload(event)
    link = await _link_for_event(session, event)
    if event.event_type == "kanbo.project.mapped":
        # The body cannot retarget a signed Kanbo source to a different No7
        # tenant/project than the independently created No7 allow-list link.
        if payload["no7_tenant_id"] != str(link.tenant_id) or payload["no7_project_id"] != str(
            link.project_id
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT, detail="kanbo_mapping_mismatch"
            )
    existing = await session.get(CrossProjectEvent, event.event_id)
    if existing is not None:
        if existing.link_id != link.id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT, detail="cross_project_event_conflict"
            )
        return CrossProjectReceipt(event_id=event.event_id, status="duplicate")
    if not await _cursor_accepts(session, link.id, event):
        # A stale sequence is deliberately not acknowledged as delivery success;
        # an operator must investigate future ordered run streams.
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="stale_cross_project_sequence"
        )

    received_at = utc_now()
    session.add(
        CrossProjectEvent(
            id=event.event_id,
            link_id=link.id,
            event_type=event.event_type,
            platform_task_id=event.platform_task_id,
            correlation_id=event.correlation_id,
            run_id=event.run_id,
            sequence=event.sequence,
            payload=payload,
            occurred_at=event.occurred_at,
            received_at=received_at,
            signature_key_id=settings.cross_project_kanbo_key_id,
        )
    )
    await _project_projection(session, link, event, received_at)
    await _task_projection(session, link, event, payload)
    session.add(
        AuditLog(
            actor_user_id=None,
            tenant_id=link.tenant_id,
            project_id=link.project_id,
            action="integration.kanbo_event_received",
            resource_type="integration_event",
            resource_id=str(event.event_id),
            details=sanitize_audit_details(
                attach_request_id(
                    {
                        "event_type": event.event_type,
                        "correlation_id": str(event.correlation_id),
                        "platform_workspace_id": event.platform_workspace_id,
                        "platform_project_id": event.platform_project_id,
                    }
                )
            ),
        )
    )
    try:
        await session.commit()
    except IntegrityError:
        # A concurrent identical request can win the event-id primary key. The
        # losing request is still idempotent, never a source of a second state
        # transition or audit row.
        await session.rollback()
        existing = await session.get(CrossProjectEvent, event.event_id)
        if existing is not None and existing.link_id == link.id:
            return CrossProjectReceipt(event_id=event.event_id, status="duplicate")
        raise
    logger.info(
        "cross_project_event_accepted type=%s key_id=%s",
        event.event_type,
        settings.cross_project_kanbo_key_id,
    )
    return CrossProjectReceipt(event_id=event.event_id, status="accepted")


@router.post("/kanbo/links", response_model=KanboLinkRead, status_code=status.HTTP_201_CREATED)
async def create_kanbo_link(
    payload: KanboLinkCreate,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> KanboLinkRead:
    """Allow a No7 project Owner to explicitly allow-list one Kanbo project."""
    project = await session.get(Project, payload.no7_project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="project_not_found")
    await require_project_role(session, project.id, user, MANAGER_PROJECT_ROLES)
    link = KanboProjectLink(
        id=uuid4(),
        tenant_id=project.tenant_id,
        project_id=project.id,
        platform_workspace_id=payload.platform_workspace_id,
        platform_project_id=payload.platform_project_id,
        created_by=user.id,
    )
    session.add(link)
    session.add(
        AuditLog(
            actor_user_id=user.id,
            tenant_id=project.tenant_id,
            project_id=project.id,
            action="integration.kanbo_link_created",
            resource_type="integration_link",
            resource_id=str(link.id),
            details=sanitize_audit_details(
                attach_request_id(
                    {
                        "platform_workspace_id": payload.platform_workspace_id,
                        "platform_project_id": payload.platform_project_id,
                    }
                )
            ),
        )
    )
    try:
        await session.commit()
    except IntegrityError as error:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="kanbo_link_already_exists"
        ) from error
    await session.refresh(link)
    return KanboLinkRead(
        id=link.id,
        no7_project_id=link.project_id,
        no7_tenant_id=link.tenant_id,
        platform_workspace_id=link.platform_workspace_id,
        platform_project_id=link.platform_project_id,
        enabled=link.enabled,
        created_at=link.created_at,
    )


async def _readable_link(session: AsyncSession, project_id: UUID, user: User) -> KanboProjectLink:
    await require_project_role(session, project_id, user, ALL_PROJECT_ROLES)
    link = await session.scalar(
        select(KanboProjectLink).where(
            KanboProjectLink.project_id == project_id, KanboProjectLink.enabled.is_(True)
        )
    )
    if link is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="kanbo_link_not_found")
    return link


@router.get("/kanbo/projects/{project_id}/projection", response_model=KanboProjectionRead)
async def read_kanbo_projection(
    project_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> KanboProjectionRead:
    """Read a safe, derived Kanbo state snapshot; it never authorizes work."""
    link = await _readable_link(session, project_id, user)
    projection = await session.get(KanboProjectProjection, link.id)
    tasks = (
        await session.scalars(
            select(KanboTaskProjection)
            .where(KanboTaskProjection.link_id == link.id)
            .order_by(KanboTaskProjection.updated_at.desc(), KanboTaskProjection.platform_task_id)
            .limit(200)
        )
    ).all()
    # The detail list is bounded, but its aggregate must remain truthful even
    # for a project with more than 200 safe task projections.
    count_rows = await session.execute(
        select(KanboTaskProjection.column, func.count())
        .where(KanboTaskProjection.link_id == link.id)
        .group_by(KanboTaskProjection.column)
    )
    task_counts = {column: 0 for column in ("backlog", "progress", "review", "done")}
    for column, count in count_rows:
        task_counts[column] = count
    return KanboProjectionRead(
        no7_project_id=link.project_id,
        platform_workspace_id=link.platform_workspace_id,
        platform_project_id=link.platform_project_id,
        last_event_id=projection.last_event_id if projection else None,
        last_event_type=projection.last_event_type if projection else None,
        last_occurred_at=_as_utc(projection.last_occurred_at)
        if projection and projection.last_occurred_at
        else None,
        last_received_at=_as_utc(projection.last_received_at)
        if projection and projection.last_received_at
        else None,
        task_counts=task_counts,
        tasks=[
            ProjectionTaskRead(
                platform_task_id=task.platform_task_id,
                key=task.key,
                column=task.column,
                priority=task.priority,
                points=task.points,
                assignee_ids=task.assignee_ids,
                updated_at=_as_utc(task.updated_at),
            )
            for task in tasks
        ],
    )


@router.get("/kanbo/projects/{project_id}/events", response_model=list[ProjectionEventRead])
async def list_kanbo_projection_events(
    project_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> list[ProjectionEventRead]:
    """Bounded event history for audit/replay diagnostics; read-only and RBAC-scoped."""
    link = await _readable_link(session, project_id, user)
    events = (
        await session.scalars(
            select(CrossProjectEvent)
            .where(CrossProjectEvent.link_id == link.id)
            .order_by(CrossProjectEvent.received_at.desc(), CrossProjectEvent.id)
            .limit(100)
        )
    ).all()
    return [
        ProjectionEventRead(
            event_id=event.id,
            event_type=event.event_type,
            platform_task_id=event.platform_task_id,
            correlation_id=event.correlation_id,
            occurred_at=_as_utc(event.occurred_at),
            received_at=_as_utc(event.received_at),
            payload=event.payload,
        )
        for event in events
    ]
