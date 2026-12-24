"""Durable, local-only metadata events for non-executing Unified Work controls.

P4.1 adds a narrowly scoped persistence seam, not a worker runtime. Every
accepted event is bound to an existing U14 ``registered_not_enqueued`` task,
uses a finite ``control.*`` registry and stores no source, artifact, log,
command, credential, agent, worker, model, shell, test, network, or dispatch
material. It is intentionally separate from both the signed Kanbo boundary and
the future worker-event-v1 producer contract.

The logical ``run_id`` here names only a locally persisted control-event stream;
it does not create, admit, assign, start, retry, or otherwise authorize a run.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from typing import Annotated, Any, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Response, status
from jsonschema.exceptions import ValidationError as JsonSchemaValidationError
from pydantic import BaseModel, ConfigDict, Field
from pydantic import ValidationError as PydanticValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from no7_api.auth import get_current_user
from no7_api.contracts import validate_local_control_event
from no7_api.database import get_db_session
from no7_api.models import (
    AuditLog,
    LocalControlEvent,
    LocalControlRunCursor,
    LocalControlRunSnapshot,
    Project,
    Tenant,
    UnifiedWorkRuntimeTask,
    User,
    utc_now,
)
from no7_api.pagination import DEFAULT_PAGE_SIZE, PageLimit, PageOffset
from no7_api.policy import project_role, tenant_role
from no7_api.redaction import attach_request_id, sanitize_audit_details
from no7_api.schemas import (
    LocalControlEventCreate,
    LocalControlEventRead,
    LocalControlEventReceipt,
    LocalControlProjectBoardRead,
    LocalControlReplayAfterSequence,
    LocalControlReplayCursor,
    LocalControlRunId,
    LocalControlRunReplayRead,
    LocalControlRunSnapshotRead,
)
from no7_api.unified_work import RUNTIME_TASK_NON_EXECUTING_STATES

router = APIRouter(
    prefix="/api/v1/projects/{project_id}/control-events",
    tags=["local control events"],
)

MAX_LOCAL_CONTROL_EVENT_BYTES = 4 * 1024
MAX_SEQUENCE = 2_147_483_647
LOCAL_CONTROL_EVENT_TYPES = frozenset(
    {
        "control.run.opened",
        "control.review.recorded",
        "control.approval.requested",
        "control.approval.resolved",
        "control.run.closed",
    }
)
LOCAL_CONTROL_EVENT_WRITER_ROLES = frozenset({"owner", "admin", "super_admin"})
# P5.1's first dashboard slice has a deliberately small default. The generic
# 200-row ceiling still applies to a direct, authenticated HTTP reader.
LOCAL_CONTROL_PROJECT_BOARD_DEFAULT_PAGE_SIZE = 25


def _refusal(status_code: int, detail: str) -> HTTPException:
    return HTTPException(status_code=status_code, detail=detail)


def _as_utc(value: datetime) -> datetime:
    """Normalize SQLite's legacy-naive UTC values at the API boundary."""

    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _utc_text(value: datetime) -> str:
    return _as_utc(value).isoformat().replace("+00:00", "Z")


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class _RunOpenedPayload(_StrictModel):
    control_state: Literal["registered_not_enqueued"]


class _ReviewRecordedPayload(_StrictModel):
    review_state: Literal["metadata_reviewed"]


class _ApprovalRequestedPayload(_StrictModel):
    approval_state: Literal["pending"]


class _ApprovalResolvedPayload(_StrictModel):
    approval_state: Literal["approved", "rejected"]


class _RunClosedPayload(_StrictModel):
    closure_state: Literal["closed_without_execution"]


_PAYLOAD_MODELS = {
    "control.run.opened": _RunOpenedPayload,
    "control.review.recorded": _ReviewRecordedPayload,
    "control.approval.requested": _ApprovalRequestedPayload,
    "control.approval.resolved": _ApprovalResolvedPayload,
    "control.run.closed": _RunClosedPayload,
}


class LocalControlEventEnvelope(_StrictModel):
    """The typed counterpart of the source-controlled local-control schema."""

    event_id: UUID
    event_type: Literal[
        "control.run.opened",
        "control.review.recorded",
        "control.approval.requested",
        "control.approval.resolved",
        "control.run.closed",
    ]
    schema_version: Literal["1.0"]
    runtime_task_id: str = Field(
        min_length=7,
        max_length=64,
        pattern=r"^urt_[a-z0-9][a-z0-9_-]{2,61}$",
    )
    run_id: str = Field(
        min_length=7,
        max_length=64,
        pattern=r"^ucr_[a-z0-9][a-z0-9_-]{2,61}$",
    )
    sequence: int = Field(ge=0, le=MAX_SEQUENCE)
    occurred_at: datetime
    correlation_id: UUID
    payload: dict[str, Any]

    @staticmethod
    def _aware_utc(value: datetime) -> datetime:
        if value.tzinfo is None:
            raise ValueError("occurred_at must include a timezone")
        return value.astimezone(UTC)

    @classmethod
    def _validate_payload(
        cls,
        event_type: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        model = _PAYLOAD_MODELS.get(event_type)
        if model is None:
            raise ValueError("unsupported local control event type")
        return model.model_validate(payload).model_dump(mode="json")

    def model_post_init(self, __context: Any) -> None:
        self.occurred_at = self._aware_utc(self.occurred_at)
        self.payload = self._validate_payload(self.event_type, self.payload)


def _canonical_event(document: dict[str, Any]) -> bytes:
    try:
        encoded = json.dumps(
            document,
            ensure_ascii=True,
            separators=(",", ":"),
            sort_keys=True,
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError) as error:
        raise ValueError("local control event must be strict JSON") from error
    if len(encoded) > MAX_LOCAL_CONTROL_EVENT_BYTES:
        raise ValueError("local control event exceeds the metadata-only storage bound")
    return encoded


def _validate_event(document: object) -> tuple[LocalControlEventEnvelope, str]:
    if not isinstance(document, dict):
        raise _refusal(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "invalid_local_control_event_contract",
        )
    try:
        validate_local_control_event(document)
        event = LocalControlEventEnvelope.model_validate(document)
        canonical = _canonical_event(event.model_dump(mode="json"))
    except (JsonSchemaValidationError, PydanticValidationError, TypeError, ValueError) as error:
        raise _refusal(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "invalid_local_control_event_contract",
        ) from error
    return event, hashlib.sha256(canonical).hexdigest()


async def _locked_project(session: AsyncSession, project_id: UUID) -> tuple[Project, Tenant]:
    """Serialize writes per project before advancing an in-project run cursor."""

    project = await session.scalar(
        select(Project).where(Project.id == project_id).with_for_update()
    )
    if project is None:
        raise _refusal(status.HTTP_404_NOT_FOUND, "project_not_found")
    tenant = await session.scalar(
        select(Tenant).where(Tenant.id == project.tenant_id).with_for_update()
    )
    if tenant is None:
        raise _refusal(status.HTTP_404_NOT_FOUND, "project_not_found")
    return project, tenant


async def _readable_project(session: AsyncSession, project_id: UUID) -> Project:
    project = await session.get(Project, project_id)
    if project is None:
        raise _refusal(status.HTTP_404_NOT_FOUND, "project_not_found")
    return project


async def _local_control_role(
    session: AsyncSession,
    project: Project,
    user: User,
    *,
    write: bool,
) -> str:
    """Project roles read safe metadata; managers alone may append it.

    Direct project membership takes precedence. An explicit project developer,
    reviewer or viewer does not inherit a broader tenant role into this append
    surface. A tenant Owner/Admin/Super Admin without a direct project role has
    inherited manager access, matching the existing U14 task-control boundary.
    """

    role = await project_role(session, project.id, user)
    if role is not None:
        if write and role not in LOCAL_CONTROL_EVENT_WRITER_ROLES:
            raise _refusal(
                status.HTTP_403_FORBIDDEN,
                "local_control_event_role_insufficient",
            )
        return role
    inherited_role = await tenant_role(session, project.tenant_id, user)
    if inherited_role in LOCAL_CONTROL_EVENT_WRITER_ROLES:
        return inherited_role
    raise _refusal(status.HTTP_404_NOT_FOUND, "project_not_found")


async def _runtime_task_exists(
    session: AsyncSession,
    project: Project,
    runtime_task_id: str,
) -> bool:
    """Bind to U14 identity without loading its opaque document body."""

    task_id = await session.scalar(
        select(UnifiedWorkRuntimeTask.runtime_task_id).where(
            UnifiedWorkRuntimeTask.tenant_id == project.tenant_id,
            UnifiedWorkRuntimeTask.project_id == project.id,
            UnifiedWorkRuntimeTask.runtime_task_id == runtime_task_id,
        )
    )
    return task_id is not None


async def _snapshot_for_run(
    session: AsyncSession,
    project: Project,
    run_id: str,
    *,
    lock: bool = False,
) -> LocalControlRunSnapshot | None:
    statement = select(LocalControlRunSnapshot).where(
        LocalControlRunSnapshot.tenant_id == project.tenant_id,
        LocalControlRunSnapshot.project_id == project.id,
        LocalControlRunSnapshot.run_id == run_id,
    )
    if lock:
        statement = statement.with_for_update()
    return await session.scalar(statement)


async def _cursor_for_run(
    session: AsyncSession,
    project: Project,
    run_id: str,
) -> LocalControlRunCursor | None:
    return await session.scalar(
        select(LocalControlRunCursor)
        .where(
            LocalControlRunCursor.tenant_id == project.tenant_id,
            LocalControlRunCursor.project_id == project.id,
            LocalControlRunCursor.run_id == run_id,
        )
        .with_for_update()
    )


async def _advance_cursor(
    session: AsyncSession,
    project: Project,
    event: LocalControlEventEnvelope,
    now: datetime,
) -> LocalControlRunCursor:
    """Validate and stage exactly one contiguous metadata-only stream transition."""

    cursor = await _cursor_for_run(session, project, event.run_id)
    if cursor is None:
        if event.sequence != 0:
            raise _refusal(status.HTTP_409_CONFLICT, "local_control_event_sequence_gap")
        if event.event_type != "control.run.opened":
            raise _refusal(
                status.HTTP_409_CONFLICT,
                "local_control_event_first_event_must_open_run",
            )
        cursor = LocalControlRunCursor(
            id=uuid4(),
            tenant_id=project.tenant_id,
            project_id=project.id,
            runtime_task_id=event.runtime_task_id,
            run_id=event.run_id,
            last_sequence=event.sequence,
            last_event_id=event.event_id,
            event_count=1,
            stream_state="open",
            updated_at=now,
        )
        session.add(cursor)
        return cursor

    if cursor.runtime_task_id != event.runtime_task_id:
        raise _refusal(status.HTTP_409_CONFLICT, "local_control_event_run_binding_conflict")
    if cursor.stream_state == "closed":
        raise _refusal(status.HTTP_409_CONFLICT, "local_control_event_run_closed")

    expected_sequence = cursor.last_sequence + 1
    if event.sequence < expected_sequence:
        raise _refusal(status.HTTP_409_CONFLICT, "local_control_event_sequence_stale")
    if event.sequence > expected_sequence:
        raise _refusal(status.HTTP_409_CONFLICT, "local_control_event_sequence_gap")
    if event.event_type == "control.run.opened":
        raise _refusal(status.HTTP_409_CONFLICT, "local_control_event_run_already_open")

    cursor.last_sequence = event.sequence
    cursor.last_event_id = event.event_id
    cursor.event_count += 1
    cursor.stream_state = "closed" if event.event_type == "control.run.closed" else "open"
    cursor.updated_at = now
    return cursor


def _snapshot_sha256(
    cursor: LocalControlRunCursor,
    event: LocalControlEventEnvelope,
) -> str:
    """Hash the complete safe projection that the snapshot row represents."""

    payload = {
        "event_count": cursor.event_count,
        "last_event_type": event.event_type,
        "last_occurred_at": _utc_text(event.occurred_at),
        "runtime_authorization_state": "not_authorized",
        "runtime_task_id": cursor.runtime_task_id,
        "runtime_task_persistence_state": "unchanged",
        "run_id": cursor.run_id,
        "snapshot_event_id": str(event.event_id),
        "snapshot_sequence": cursor.last_sequence,
        "snapshot_state": "metadata_only_non_authoritative",
        "snapshot_version": 1,
        "stream_state": cursor.stream_state,
        **RUNTIME_TASK_NON_EXECUTING_STATES,
    }
    encoded = json.dumps(
        payload,
        ensure_ascii=True,
        separators=(",", ":"),
        sort_keys=True,
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


async def _materialize_snapshot(
    session: AsyncSession,
    project: Project,
    cursor: LocalControlRunCursor,
    event: LocalControlEventEnvelope,
    now: datetime,
) -> LocalControlRunSnapshot:
    """Keep exactly one current checkpoint per run, never an unbounded snapshot list."""

    snapshot = await _snapshot_for_run(session, project, event.run_id, lock=True)
    snapshot_sha256 = _snapshot_sha256(cursor, event)
    if snapshot is None:
        snapshot = LocalControlRunSnapshot(
            id=uuid4(),
            tenant_id=project.tenant_id,
            project_id=project.id,
            runtime_task_id=cursor.runtime_task_id,
            run_id=cursor.run_id,
            snapshot_version=1,
            snapshot_sequence=cursor.last_sequence,
            snapshot_event_id=event.event_id,
            event_count=cursor.event_count,
            stream_state=cursor.stream_state,
            last_event_type=event.event_type,
            last_occurred_at=event.occurred_at,
            snapshot_sha256=snapshot_sha256,
            created_at=now,
            updated_at=now,
        )
        session.add(snapshot)
        return snapshot

    snapshot.runtime_task_id = cursor.runtime_task_id
    snapshot.snapshot_sequence = cursor.last_sequence
    snapshot.snapshot_event_id = event.event_id
    snapshot.event_count = cursor.event_count
    snapshot.stream_state = cursor.stream_state
    snapshot.last_event_type = event.event_type
    snapshot.last_occurred_at = event.occurred_at
    snapshot.snapshot_sha256 = snapshot_sha256
    snapshot.updated_at = now
    return snapshot


def _event_read(event: LocalControlEvent) -> LocalControlEventRead:
    return LocalControlEventRead(
        event_id=event.id,
        event_type=event.event_type,
        runtime_task_id=event.runtime_task_id,
        run_id=event.run_id,
        sequence=event.sequence,
        correlation_id=event.correlation_id,
        occurred_at=_as_utc(event.occurred_at),
        received_at=_as_utc(event.received_at),
        event_sha256=event.event_sha256,
        payload=event.payload,
    )


def _snapshot_read(snapshot: LocalControlRunSnapshot) -> LocalControlRunSnapshotRead:
    return LocalControlRunSnapshotRead(
        id=snapshot.id,
        snapshot_version=snapshot.snapshot_version,
        snapshot_state="metadata_only_non_authoritative",
        runtime_task_id=snapshot.runtime_task_id,
        run_id=snapshot.run_id,
        snapshot_sequence=snapshot.snapshot_sequence,
        snapshot_event_id=snapshot.snapshot_event_id,
        event_count=snapshot.event_count,
        stream_state=snapshot.stream_state,
        last_event_type=snapshot.last_event_type,
        last_occurred_at=_as_utc(snapshot.last_occurred_at),
        snapshot_sha256=snapshot.snapshot_sha256,
        runtime_authorization_state="not_authorized",
        runtime_task_persistence_state="unchanged",
        persisted_runtime_task_state=RUNTIME_TASK_NON_EXECUTING_STATES["runtime_task_state"],
        queue_admission_state=RUNTIME_TASK_NON_EXECUTING_STATES["queue_admission_state"],
        queue_state=RUNTIME_TASK_NON_EXECUTING_STATES["queue_state"],
        worker_assignment_state=RUNTIME_TASK_NON_EXECUTING_STATES["worker_assignment_state"],
        worker_runtime_state=RUNTIME_TASK_NON_EXECUTING_STATES["worker_runtime_state"],
        execution_state=RUNTIME_TASK_NON_EXECUTING_STATES["execution_state"],
        source_access_state=RUNTIME_TASK_NON_EXECUTING_STATES["source_access_state"],
        quota_reservation_state=RUNTIME_TASK_NON_EXECUTING_STATES["quota_reservation_state"],
        budget_allocation_state=RUNTIME_TASK_NON_EXECUTING_STATES["budget_allocation_state"],
        external_dispatch_state=RUNTIME_TASK_NON_EXECUTING_STATES["external_dispatch_state"],
        created_at=_as_utc(snapshot.created_at),
        updated_at=_as_utc(snapshot.updated_at),
    )


def _cursor_metadata(run_id: str, sequence: int, event_id: UUID | None) -> LocalControlReplayCursor:
    return LocalControlReplayCursor(
        run_id=run_id,
        after_sequence=sequence,
        after_event_id=event_id,
    )


def _receipt(
    event: LocalControlEvent,
    snapshot: LocalControlRunSnapshot,
    storage_state: str,
) -> LocalControlEventReceipt:
    return LocalControlEventReceipt(
        storage_state=storage_state,
        event=_event_read(event),
        snapshot=_snapshot_read(snapshot),
        event_cursor=_cursor_metadata(event.run_id, event.sequence, event.id),
    )


def _audit_recorded(
    actor: User,
    project: Project,
    event: LocalControlEvent,
    snapshot: LocalControlRunSnapshot,
) -> AuditLog:
    """Audit fixed envelope identity only; payload remains in its bounded event row."""

    return AuditLog(
        actor_user_id=actor.id,
        tenant_id=project.tenant_id,
        project_id=project.id,
        action="local_control.event_recorded",
        resource_type="local_control_event",
        resource_id=str(event.id),
        details=sanitize_audit_details(
            attach_request_id(
                {
                    "event_type": event.event_type,
                    "runtime_task_id": event.runtime_task_id,
                    "run_id": event.run_id,
                    "sequence": event.sequence,
                    "event_sha256": event.event_sha256,
                    "snapshot_id": str(snapshot.id),
                    "snapshot_sha256": snapshot.snapshot_sha256,
                }
            )
        ),
    )


async def _duplicate_or_conflict(
    session: AsyncSession,
    project: Project,
    event: LocalControlEventEnvelope,
    event_sha256: str,
    response: Response,
) -> LocalControlEventReceipt | None:
    """Return exact retries before sequence validation; conflicted IDs stay fail-closed."""

    existing = await session.get(LocalControlEvent, event.event_id)
    if existing is None:
        return None
    if (
        existing.tenant_id != project.tenant_id
        or existing.project_id != project.id
        or existing.event_sha256 != event_sha256
    ):
        raise _refusal(status.HTTP_409_CONFLICT, "local_control_event_conflict")
    snapshot = await _snapshot_for_run(session, project, existing.run_id)
    if snapshot is None:
        raise _refusal(status.HTTP_409_CONFLICT, "local_control_event_snapshot_not_found")
    response.status_code = status.HTTP_200_OK
    return _receipt(existing, snapshot, "duplicate")


@router.post("", response_model=LocalControlEventReceipt, status_code=status.HTTP_201_CREATED)
async def create_local_control_event(
    project_id: UUID,
    payload: LocalControlEventCreate,
    response: Response,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> LocalControlEventReceipt:
    """Atomically persist one safe event, its contiguous cursor, checkpoint, and audit row."""

    project, tenant = await _locked_project(session, project_id)
    scope_tenant_id, scope_project_id = project.tenant_id, project.id
    await _local_control_role(session, project, user, write=True)
    if tenant.status != "active":
        raise _refusal(status.HTTP_409_CONFLICT, "tenant_suspended")
    if project.status == "archived":
        raise _refusal(status.HTTP_409_CONFLICT, "project_archived")

    event_document, event_sha256 = _validate_event(payload.event)
    if not await _runtime_task_exists(session, project, event_document.runtime_task_id):
        raise _refusal(status.HTTP_409_CONFLICT, "local_control_event_runtime_task_not_found")
    duplicate = await _duplicate_or_conflict(
        session,
        project,
        event_document,
        event_sha256,
        response,
    )
    if duplicate is not None:
        return duplicate

    now = utc_now()
    event = LocalControlEvent(
        id=event_document.event_id,
        tenant_id=project.tenant_id,
        project_id=project.id,
        runtime_task_id=event_document.runtime_task_id,
        run_id=event_document.run_id,
        sequence=event_document.sequence,
        event_type=event_document.event_type,
        correlation_id=event_document.correlation_id,
        event_sha256=event_sha256,
        payload=event_document.payload,
        occurred_at=event_document.occurred_at,
        received_at=now,
        recorded_by=user.id,
    )
    try:
        cursor = await _advance_cursor(session, project, event_document, now)
        session.add(event)
        snapshot = await _materialize_snapshot(session, project, cursor, event_document, now)
        session.add(_audit_recorded(user, project, event, snapshot))
        await session.commit()
    except IntegrityError as error:
        # The project row lock serializes normal same-project appends. This
        # fallback only handles a concurrent global event-ID reuse or a direct
        # database race without ever leaving a partial event/cursor/snapshot/audit.
        await session.rollback()
        existing = await session.get(LocalControlEvent, event_document.event_id)
        if (
            existing is not None
            and existing.tenant_id == scope_tenant_id
            and existing.project_id == scope_project_id
            and existing.event_sha256 == event_sha256
        ):
            # The rollback expires ORM objects, so use the captured primitive
            # scope rather than touching the previously locked project row.
            snapshot = await session.scalar(
                select(LocalControlRunSnapshot).where(
                    LocalControlRunSnapshot.tenant_id == scope_tenant_id,
                    LocalControlRunSnapshot.project_id == scope_project_id,
                    LocalControlRunSnapshot.run_id == existing.run_id,
                )
            )
            if snapshot is not None:
                response.status_code = status.HTTP_200_OK
                return _receipt(existing, snapshot, "duplicate")
        raise _refusal(status.HTTP_409_CONFLICT, "local_control_event_conflict") from error

    await session.refresh(event)
    await session.refresh(snapshot)
    return _receipt(event, snapshot, "stored")


@router.get("/board", response_model=LocalControlProjectBoardRead)
async def get_local_control_project_board(
    project_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
    limit: PageLimit = LOCAL_CONTROL_PROJECT_BOARD_DEFAULT_PAGE_SIZE,
    offset: PageOffset = 0,
) -> LocalControlProjectBoardRead:
    """Index persisted P4.1 checkpoints without asserting a task board or live runtime.

    An empty page means only that this project has no checkpoint in the
    requested persisted page. It never means that work is idle, complete,
    queued, assigned, executing, subscribed, or observable outside this
    deliberately narrow durable metadata ledger.
    """

    project = await _readable_project(session, project_id)
    await _local_control_role(session, project, user, write=False)
    scope = (
        LocalControlRunSnapshot.tenant_id == project.tenant_id,
        LocalControlRunSnapshot.project_id == project.id,
    )
    total_persisted_snapshots = await session.scalar(
        select(func.count()).select_from(LocalControlRunSnapshot).where(*scope)
    )
    snapshots = (
        await session.scalars(
            select(LocalControlRunSnapshot)
            .where(*scope)
            .order_by(
                LocalControlRunSnapshot.updated_at.desc(),
                LocalControlRunSnapshot.id.desc(),
            )
            .limit(limit)
            .offset(offset)
        )
    ).all()
    return LocalControlProjectBoardRead(
        board_state="persisted_local_control_metadata_only",
        source_state="local_control_run_snapshots",
        transport_state="http_read_only",
        websocket_state="not_available",
        live_progress_state="not_available",
        total_persisted_snapshots=total_persisted_snapshots or 0,
        limit=limit,
        offset=offset,
        snapshots=[_snapshot_read(snapshot) for snapshot in snapshots],
    )


@router.get("/runs/{run_id}/snapshot", response_model=LocalControlRunSnapshotRead)
async def get_local_control_run_snapshot(
    project_id: UUID,
    run_id: LocalControlRunId,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> LocalControlRunSnapshotRead:
    """Read a bounded latest checkpoint; this has no live subscription or side effect."""

    project = await _readable_project(session, project_id)
    await _local_control_role(session, project, user, write=False)
    snapshot = await _snapshot_for_run(session, project, run_id)
    if snapshot is None:
        raise _refusal(status.HTTP_404_NOT_FOUND, "local_control_run_not_found")
    return _snapshot_read(snapshot)


@router.get("/runs/{run_id}/replay", response_model=LocalControlRunReplayRead)
async def replay_local_control_run(
    project_id: UUID,
    run_id: LocalControlRunId,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
    after_sequence: LocalControlReplayAfterSequence = -1,
    limit: PageLimit = DEFAULT_PAGE_SIZE,
) -> LocalControlRunReplayRead:
    """Return a bounded ascending event page plus a server-verified positional cursor."""

    project = await _readable_project(session, project_id)
    await _local_control_role(session, project, user, write=False)
    snapshot = await _snapshot_for_run(session, project, run_id)
    if snapshot is None:
        raise _refusal(status.HTTP_404_NOT_FOUND, "local_control_run_not_found")
    if after_sequence > snapshot.snapshot_sequence:
        raise _refusal(status.HTTP_409_CONFLICT, "local_control_replay_cursor_out_of_range")

    anchor_event_id: UUID | None = None
    if after_sequence >= 0:
        anchor_event_id = await session.scalar(
            select(LocalControlEvent.id).where(
                LocalControlEvent.tenant_id == project.tenant_id,
                LocalControlEvent.project_id == project.id,
                LocalControlEvent.run_id == run_id,
                LocalControlEvent.sequence == after_sequence,
            )
        )
        if anchor_event_id is None:
            raise _refusal(status.HTTP_409_CONFLICT, "local_control_replay_cursor_not_found")

    rows = (
        await session.scalars(
            select(LocalControlEvent)
            .where(
                LocalControlEvent.tenant_id == project.tenant_id,
                LocalControlEvent.project_id == project.id,
                LocalControlEvent.run_id == run_id,
                LocalControlEvent.sequence > after_sequence,
            )
            .order_by(LocalControlEvent.sequence.asc())
            .limit(limit + 1)
        )
    ).all()
    has_more = len(rows) > limit
    events = rows[:limit]
    next_sequence = after_sequence
    next_event_id = anchor_event_id
    if events:
        next_sequence = events[-1].sequence
        next_event_id = events[-1].id

    return LocalControlRunReplayRead(
        replay_state="historical_metadata_only",
        transport_state="http_read_only",
        websocket_state="not_available",
        snapshot=_snapshot_read(snapshot),
        requested_cursor=_cursor_metadata(run_id, after_sequence, anchor_event_id),
        events=[_event_read(event) for event in events],
        next_cursor=_cursor_metadata(run_id, next_sequence, next_event_id),
        has_more=has_more,
    )
