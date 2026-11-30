"""Project-scoped Office backlog API. Queue entries are inert; this module never dispatches work."""

from __future__ import annotations

import hashlib
import hmac
import json
import math
import re
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import (
    APIRouter,
    Depends,
    Header,
    HTTPException,
    Query,
    Request,
    Response,
    Security,
    status,
)
from fastapi.security import APIKeyHeader
from jsonschema.exceptions import ValidationError
from sqlalchemy import and_, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from no7_api.artifact_store import (
    ARTIFACT_KINDS,
    MAX_ARTIFACT_BYTES,
    ArtifactStoreError,
    ImmutableArtifactStore,
)
from no7_api.auth import get_current_user
from no7_api.contracts import validate_office_task
from no7_api.database import get_db_session
from no7_api.models import (
    AuditLog,
    OfficeTask,
    OfficeTaskDependency,
    OfficeWorkerCredential,
    Project,
    Tenant,
    User,
    utc_now,
)
from no7_api.office_task_reviews import _unblock_dependents, has_accepted_task_review
from no7_api.pagination import DEFAULT_PAGE_SIZE, PageLimit, PageOffset
from no7_api.policy import project_role, require_project_role
from no7_api.rate_limit import (
    FixedWindowRequestLimiter,
    RedisRequestLimiter,
    RequestLimiterProtocol,
    build_office_worker_limiter,
)
from no7_api.redaction import attach_request_id, sanitize_audit_details
from no7_api.schemas import (
    OfficeTaskClaimRequest,
    OfficeTaskCompleteRequest,
    OfficeTaskExpiryRead,
    OfficeTaskHeartbeatRead,
    OfficeTaskHeartbeatRequest,
    OfficeTaskLeaseRead,
    OfficeTaskRead,
    OfficeTaskReleaseRequest,
    OfficeTaskSubmit,
    OfficeWorkerCredentialCreate,
    OfficeWorkerCredentialIssued,
    OfficeWorkerCredentialSummary,
    OfficeWorkerIdentityRead,
)
from no7_api.settings import get_settings

router = APIRouter(prefix="/api/v1/projects/{project_id}/office-tasks", tags=["office-tasks"])
IDEMPOTENCY_KEY_PATTERN = re.compile(r"\A[A-Za-z0-9._:-]{16,128}\Z")
WORKER_TOKEN_PATTERN = re.compile(r"\Ano7ow1\.([0-9a-f-]{36})\.([A-Za-z0-9_-]{40,64})\Z")
office_worker_header = APIKeyHeader(
    name="X-No7-Office-Worker", scheme_name="OfficeWorkerToken", auto_error=False
)
MAX_TASK_LIFETIME = timedelta(days=7)
MAX_TASK_DEPENDENTS = 100
EXPIRY_SWEEP_BATCH_SIZE = 100
OFFICE_TASK_EVENT_VERSION = 1
OFFICE_WORKER_REQUEST_LIMITER: RequestLimiterProtocol = FixedWindowRequestLimiter()


def install_office_worker_limiter(settings=None) -> RequestLimiterProtocol:
    """Select shared Redis limits when configured, otherwise bounded per-process limits."""
    global OFFICE_WORKER_REQUEST_LIMITER
    OFFICE_WORKER_REQUEST_LIMITER = build_office_worker_limiter(settings or get_settings())
    return OFFICE_WORKER_REQUEST_LIMITER


def office_worker_limiter_backend() -> str:
    return (
        "redis" if isinstance(OFFICE_WORKER_REQUEST_LIMITER, RedisRequestLimiter) else "in_process"
    )


def _audit(actor: User, project: Project, action: str, details: dict) -> AuditLog:
    is_task = "task_id" in details
    if is_task:
        details = {**details, "event_version": OFFICE_TASK_EVENT_VERSION}
    return AuditLog(
        actor_user_id=actor.id,
        tenant_id=project.tenant_id,
        project_id=project.id,
        action=action,
        resource_type="office_task" if is_task else "office_worker_credential",
        resource_id=str(details.get("task_id", details.get("credential_id", ""))),
        details=sanitize_audit_details(attach_request_id(details)),
    )


async def _visible_project_role(
    session: AsyncSession, project_id: UUID, user: User
) -> tuple[Project, str]:
    project = await session.get(Project, project_id)
    role = await project_role(session, project_id, user)
    if project is None or role is None:
        raise HTTPException(status_code=404, detail="project_not_found")
    return project, role


async def _locked_project_role(
    session: AsyncSession, project_id: UUID, user: User
) -> tuple[Project, str]:
    project = await session.scalar(
        select(Project).where(Project.id == project_id).with_for_update()
    )
    if project is None:
        raise HTTPException(status_code=404, detail="project_not_found")
    # Use the same project-then-tenant lock order as project mutations so revocation serializes.
    await session.execute(select(Tenant.id).where(Tenant.id == project.tenant_id).with_for_update())
    role = await project_role(session, project_id, user)
    if role is None:
        raise HTTPException(status_code=404, detail="project_not_found")
    return project, role


def _fingerprint(payload: OfficeTaskSubmit) -> tuple[dict, str]:
    contract = payload.model_dump(mode="json", exclude_none=True, exclude_defaults=True)
    encoded = json.dumps(contract, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return contract, hashlib.sha256(encoded).hexdigest()


def _read(task: OfficeTask) -> OfficeTaskRead:
    return OfficeTaskRead.model_validate(task)


def task_artifact_store() -> ImmutableArtifactStore:
    root = get_settings().artifact_root
    if not root:
        raise HTTPException(status_code=503, detail="artifact_storage_not_configured")
    try:
        return ImmutableArtifactStore(root)
    except ArtifactStoreError as exc:
        raise HTTPException(status_code=503, detail="artifact_storage_not_ready") from exc


def _as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def _max_attempts(task: OfficeTask) -> int:
    """Read the immutable, schema-validated attempt cap from the task contract."""
    limits = task.task_contract.get("limits")
    value = limits.get("max_attempts") if isinstance(limits, dict) else None
    return value if isinstance(value, int) and not isinstance(value, bool) else 1


async def require_office_worker(
    project_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    token: Annotated[str | None, Security(office_worker_header)],
) -> OfficeWorkerCredential:
    match = WORKER_TOKEN_PATTERN.fullmatch(token or "")
    if match is None:
        raise HTTPException(status_code=401, detail="office_worker_token_invalid")
    credential = await session.scalar(
        select(OfficeWorkerCredential).where(
            OfficeWorkerCredential.id == UUID(match.group(1)),
            OfficeWorkerCredential.project_id == project_id,
        )
    )
    if credential is None or credential.revoked_at is not None:
        raise HTTPException(status_code=401, detail="office_worker_token_invalid")
    expected_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    if not hmac.compare_digest(credential.token_hash, expected_hash):
        raise HTTPException(status_code=401, detail="office_worker_token_invalid")
    expires_at = _as_utc(credential.expires_at)
    if expires_at <= datetime.now(UTC):
        raise HTTPException(status_code=401, detail="office_worker_token_expired")
    retry_after = OFFICE_WORKER_REQUEST_LIMITER.consume(str(credential.id))
    if retry_after is not None:
        raise HTTPException(
            status_code=429,
            detail="office_worker_rate_limited",
            headers={"Retry-After": str(max(1, math.ceil(retry_after)))},
        )
    credential.last_used_at = utc_now()
    await session.commit()
    return credential


async def _lock_active_worker(
    session: AsyncSession, project_id: UUID, credential_id: UUID
) -> OfficeWorkerCredential:
    # Match the project -> tenant -> credential lock order used by owner-side scope mutations.
    # A suspended tenant or archived project must stop already-issued service identities too.
    project = await session.scalar(
        select(Project).where(Project.id == project_id).with_for_update()
    )
    if project is None:
        raise HTTPException(status_code=401, detail="office_worker_token_invalid")
    tenant = await session.scalar(
        select(Tenant).where(Tenant.id == project.tenant_id).with_for_update()
    )
    if tenant is None:
        raise HTTPException(status_code=401, detail="office_worker_token_invalid")
    if tenant.status != "active":
        raise HTTPException(status_code=409, detail="tenant_suspended")
    if project.status == "archived":
        raise HTTPException(status_code=409, detail="project_archived")
    credential = await session.scalar(
        select(OfficeWorkerCredential)
        .where(
            OfficeWorkerCredential.id == credential_id,
            OfficeWorkerCredential.project_id == project_id,
            OfficeWorkerCredential.tenant_id == tenant.id,
        )
        .with_for_update()
    )
    if (
        credential is None
        or credential.revoked_at is not None
        or _as_utc(credential.expires_at) <= utc_now()
    ):
        raise HTTPException(status_code=401, detail="office_worker_token_invalid")
    return credential


@router.post("/worker-credentials", response_model=OfficeWorkerCredentialIssued, status_code=201)
async def issue_office_worker_credential(
    project_id: UUID,
    payload: OfficeWorkerCredentialCreate,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
    response: Response,
) -> OfficeWorkerCredentialIssued:
    project, role = await _locked_project_role(session, project_id, user)
    if role not in {"owner", "super_admin"}:
        raise HTTPException(status_code=403, detail="project_role_insufficient")
    if project.status == "archived":
        raise HTTPException(status_code=409, detail="project_archived")
    credential_id = uuid4()
    token = f"no7ow1.{credential_id}.{secrets.token_urlsafe(32)}"
    expires_at = utc_now() + timedelta(seconds=payload.ttl_seconds)
    credential = OfficeWorkerCredential(
        id=credential_id,
        tenant_id=project.tenant_id,
        project_id=project_id,
        created_by=user.id,
        token_hash=hashlib.sha256(token.encode("utf-8")).hexdigest(),
        name=payload.name,
        expires_at=expires_at,
    )
    session.add(credential)
    session.add(
        _audit(
            user,
            project,
            "office.worker_credential_issued",
            {"credential_id": str(credential_id), "name": payload.name},
        )
    )
    await session.commit()
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    return OfficeWorkerCredentialIssued(
        credential_id=credential_id,
        project_id=project_id,
        name=payload.name,
        token=token,
        expires_at=expires_at,
    )


@router.get("/worker-credentials", response_model=list[OfficeWorkerCredentialSummary])
async def list_office_worker_credentials(
    project_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
    limit: PageLimit = DEFAULT_PAGE_SIZE,
    offset: PageOffset = 0,
) -> list[OfficeWorkerCredentialSummary]:
    project, role = await _visible_project_role(session, project_id, user)
    if role not in {"owner", "super_admin"}:
        raise HTTPException(status_code=403, detail="project_role_insufficient")
    credentials = await session.scalars(
        select(OfficeWorkerCredential)
        .where(
            OfficeWorkerCredential.tenant_id == project.tenant_id,
            OfficeWorkerCredential.project_id == project_id,
        )
        .order_by(OfficeWorkerCredential.created_at.desc(), OfficeWorkerCredential.id)
        .limit(limit)
        .offset(offset)
    )
    return [OfficeWorkerCredentialSummary.model_validate(entry) for entry in credentials.all()]


@router.post("/worker-credentials/{credential_id}/revoke", status_code=204)
async def revoke_office_worker_credential(
    project_id: UUID,
    credential_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> Response:
    project, role = await _locked_project_role(session, project_id, user)
    if role not in {"owner", "super_admin"}:
        raise HTTPException(status_code=403, detail="project_role_insufficient")
    credential = await session.scalar(
        select(OfficeWorkerCredential)
        .where(
            OfficeWorkerCredential.project_id == project_id,
            OfficeWorkerCredential.id == credential_id,
        )
        .with_for_update()
    )
    if credential is None:
        raise HTTPException(status_code=404, detail="office_worker_credential_not_found")
    if credential.revoked_at is None:
        credential.revoked_at = utc_now()
        session.add(
            _audit(
                user,
                project,
                "office.worker_credential_revoked",
                {"credential_id": str(credential_id)},
            )
        )
        await session.commit()
    return Response(status_code=204)


@router.get("/worker-identity", response_model=OfficeWorkerIdentityRead)
async def read_office_worker_identity(
    project_id: UUID,
    worker: Annotated[OfficeWorkerCredential, Depends(require_office_worker)],
) -> OfficeWorkerIdentityRead:
    return OfficeWorkerIdentityRead(
        credential_id=worker.id,
        project_id=worker.project_id,
        name=worker.name,
        expires_at=worker.expires_at,
    )


@router.post("/claim", response_model=OfficeTaskLeaseRead)
async def claim_office_task(
    project_id: UUID,
    payload: OfficeTaskClaimRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    worker: Annotated[OfficeWorkerCredential, Depends(require_office_worker)],
) -> OfficeTaskLeaseRead | Response:
    """Reserve one queued task for this worker; this does not execute the task."""
    worker = await _lock_active_worker(session, project_id, worker.id)
    now = utc_now()
    task = await session.scalar(
        select(OfficeTask)
        .where(
            OfficeTask.tenant_id == worker.tenant_id,
            OfficeTask.project_id == project_id,
            OfficeTask.expires_at > now,
            or_(
                OfficeTask.state == "queued",
                and_(
                    OfficeTask.state == "leased",
                    OfficeTask.lease_expires_at.is_not(None),
                    OfficeTask.lease_expires_at <= now,
                ),
            ),
        )
        .order_by(OfficeTask.created_at, OfficeTask.id)
        .with_for_update(skip_locked=True)
        .limit(1)
    )
    if task is None:
        return Response(status_code=204)

    max_attempts = _max_attempts(task)
    if task.attempt_count >= max_attempts:
        # An expired final lease cannot be issued again. Record its terminal state on
        # the next worker poll; a periodic expiry sweeper remains a separate queue item.
        task.state = "dead_letter"
        task.lease_generation += 1
        task.leased_by_credential_id = None
        task.lease_expires_at = None
        session.add(
            AuditLog(
                actor_user_id=None,
                tenant_id=worker.tenant_id,
                project_id=project_id,
                action="office.task_dead_lettered",
                resource_type="office_task",
                resource_id=str(task.id),
                details=sanitize_audit_details(
                    attach_request_id(
                        {
                            "event_version": OFFICE_TASK_EVENT_VERSION,
                            "task_id": str(task.id),
                            "reason": "attempts_exhausted",
                            "attempt_count": task.attempt_count,
                            "max_attempts": max_attempts,
                        }
                    )
                ),
            )
        )
        await session.commit()
        return Response(status_code=204)

    task.state = "leased"
    task.attempt_count += 1
    task.lease_generation += 1
    task.leased_by_credential_id = worker.id
    task.lease_expires_at = min(
        now + timedelta(seconds=payload.lease_seconds), _as_utc(task.expires_at)
    )
    session.add(
        AuditLog(
            actor_user_id=None,
            tenant_id=worker.tenant_id,
            project_id=project_id,
            action="office.task_claimed",
            resource_type="office_task",
            resource_id=str(task.id),
            details=sanitize_audit_details(
                attach_request_id(
                    {
                        "event_version": OFFICE_TASK_EVENT_VERSION,
                        "task_id": str(task.id),
                        "worker_credential_id": str(worker.id),
                        "lease_generation": task.lease_generation,
                        "lease_expires_at": task.lease_expires_at.isoformat(),
                    }
                )
            ),
        )
    )
    await session.commit()
    return OfficeTaskLeaseRead(
        id=task.id,
        project_id=task.project_id,
        task_type=task.task_type,
        task_contract=task.task_contract,
        lease_generation=task.lease_generation,
        lease_expires_at=task.lease_expires_at,
        attempt_count=task.attempt_count,
    )


@router.post("/{task_id}/heartbeat", response_model=OfficeTaskHeartbeatRead)
async def heartbeat_office_task_lease(
    project_id: UUID,
    task_id: UUID,
    payload: OfficeTaskHeartbeatRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    worker: Annotated[OfficeWorkerCredential, Depends(require_office_worker)],
) -> OfficeTaskHeartbeatRead:
    worker = await _lock_active_worker(session, project_id, worker.id)
    task = await session.scalar(
        select(OfficeTask)
        .where(
            OfficeTask.tenant_id == worker.tenant_id,
            OfficeTask.project_id == project_id,
            OfficeTask.id == task_id,
        )
        .with_for_update()
    )
    now = utc_now()
    if (
        task is None
        or task.state != "leased"
        or task.leased_by_credential_id != worker.id
        or task.lease_generation != payload.lease_generation
        or task.lease_expires_at is None
        or _as_utc(task.lease_expires_at) <= now
        or _as_utc(task.expires_at) <= now
    ):
        raise HTTPException(status_code=409, detail="office_task_lease_lost")

    task.lease_expires_at = min(
        now + timedelta(seconds=payload.lease_seconds), _as_utc(task.expires_at)
    )
    await session.commit()
    return OfficeTaskHeartbeatRead(
        id=task.id,
        lease_generation=task.lease_generation,
        lease_expires_at=task.lease_expires_at,
    )


@router.post("/{task_id}/release", response_model=OfficeTaskRead)
async def release_office_task_lease(
    project_id: UUID,
    task_id: UUID,
    payload: OfficeTaskReleaseRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    worker: Annotated[OfficeWorkerCredential, Depends(require_office_worker)],
) -> OfficeTaskRead:
    worker = await _lock_active_worker(session, project_id, worker.id)
    task = await session.scalar(
        select(OfficeTask)
        .where(
            OfficeTask.tenant_id == worker.tenant_id,
            OfficeTask.project_id == project_id,
            OfficeTask.id == task_id,
        )
        .with_for_update()
    )
    now = utc_now()
    if (
        task is None
        or task.state != "leased"
        or task.leased_by_credential_id != worker.id
        or task.lease_generation != payload.lease_generation
        or task.lease_expires_at is None
        or _as_utc(task.lease_expires_at) <= now
        or _as_utc(task.expires_at) <= now
    ):
        raise HTTPException(status_code=409, detail="office_task_lease_lost")

    max_attempts = _max_attempts(task)
    exhausted = task.attempt_count >= max_attempts
    task.state = "dead_letter" if exhausted else "queued"
    task.lease_generation += 1
    task.leased_by_credential_id = None
    task.lease_expires_at = None
    session.add(
        AuditLog(
            actor_user_id=None,
            tenant_id=worker.tenant_id,
            project_id=project_id,
            action="office.task_released",
            resource_type="office_task",
            resource_id=str(task.id),
            details=sanitize_audit_details(
                attach_request_id(
                    {
                        "event_version": OFFICE_TASK_EVENT_VERSION,
                        "task_id": str(task.id),
                        "worker_credential_id": str(worker.id),
                        "lease_generation": task.lease_generation,
                        "reason": payload.reason,
                    }
                )
            ),
        )
    )
    if exhausted:
        session.add(
            AuditLog(
                actor_user_id=None,
                tenant_id=worker.tenant_id,
                project_id=project_id,
                action="office.task_dead_lettered",
                resource_type="office_task",
                resource_id=str(task.id),
                details=sanitize_audit_details(
                    attach_request_id(
                        {
                            "event_version": OFFICE_TASK_EVENT_VERSION,
                            "task_id": str(task.id),
                            "reason": "attempts_exhausted",
                            "attempt_count": task.attempt_count,
                            "max_attempts": max_attempts,
                        }
                    )
                ),
            )
        )
    await session.commit()
    await session.refresh(task)
    return _read(task)


@router.post("/{task_id}/complete", response_model=OfficeTaskRead)
async def complete_office_task(
    project_id: UUID,
    task_id: UUID,
    payload: OfficeTaskCompleteRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    worker: Annotated[OfficeWorkerCredential, Depends(require_office_worker)],
) -> OfficeTaskRead:
    """Record a fenced worker completion report; this endpoint does not execute or verify code."""
    worker = await _lock_active_worker(session, project_id, worker.id)
    task = await session.scalar(
        select(OfficeTask)
        .where(
            OfficeTask.tenant_id == worker.tenant_id,
            OfficeTask.project_id == project_id,
            OfficeTask.id == task_id,
        )
        .with_for_update()
    )
    now = utc_now()
    if (
        task is None
        or task.state != "leased"
        or task.leased_by_credential_id != worker.id
        or task.lease_generation != payload.lease_generation
        or task.lease_expires_at is None
        or _as_utc(task.lease_expires_at) <= now
        or _as_utc(task.expires_at) <= now
    ):
        raise HTTPException(status_code=409, detail="office_task_lease_lost")

    review_required = task.task_contract.get("human_review_required") is True
    review_accepted = (
        await has_accepted_task_review(
            session, tenant_id=worker.tenant_id, project_id=project_id, task_id=task.id
        )
        if review_required
        else True
    )
    task.state = "completed" if review_accepted else "review"
    task.completed_at = now if review_accepted else None
    task.lease_generation += 1
    task.leased_by_credential_id = None
    task.lease_expires_at = None
    session.add(
        AuditLog(
            actor_user_id=None,
            tenant_id=worker.tenant_id,
            project_id=project_id,
            action="office.task_completion_reported",
            resource_type="office_task",
            resource_id=str(task.id),
            details=sanitize_audit_details(
                attach_request_id(
                    {
                        "event_version": OFFICE_TASK_EVENT_VERSION,
                        "task_id": str(task.id),
                        "worker_credential_id": str(worker.id),
                        "accepted_lease_generation": payload.lease_generation,
                        "human_review_required": review_required,
                        "awaiting_human_review": review_required and not review_accepted,
                    }
                )
            ),
        )
    )

    if review_accepted:
        await _unblock_dependents(session, task=task, actor_user_id=None, now=now)
    await session.commit()
    await session.refresh(task)
    return _read(task)


@router.put("/{task_id}/artifacts/{kind}")
async def upload_office_task_artifact(
    project_id: UUID,
    task_id: UUID,
    kind: str,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    worker: Annotated[OfficeWorkerCredential, Depends(require_office_worker)],
    lease_generation: Annotated[int, Header(alias="X-No7-Office-Lease-Generation")],
    x_artifact_sha256: Annotated[str, Header()],
) -> dict[str, str | int | bool]:
    """Store a fenced worker result in the existing immutable artifact store."""
    if kind not in ARTIFACT_KINDS:
        raise HTTPException(status_code=422, detail="invalid_artifact_kind")
    if not re.fullmatch(r"[a-f0-9]{64}", x_artifact_sha256):
        raise HTTPException(status_code=422, detail="invalid_artifact_digest")
    if (
        request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
        != "application/octet-stream"
    ):
        raise HTTPException(status_code=415, detail="artifact_content_type_required")

    worker = await _lock_active_worker(session, project_id, worker.id)
    task = await session.scalar(
        select(OfficeTask)
        .where(
            OfficeTask.tenant_id == worker.tenant_id,
            OfficeTask.project_id == project_id,
            OfficeTask.id == task_id,
        )
        .with_for_update()
    )
    now = utc_now()
    if (
        task is None
        or task.state != "leased"
        or task.leased_by_credential_id != worker.id
        or task.lease_generation != lease_generation
        or task.lease_expires_at is None
        or _as_utc(task.lease_expires_at) <= now
        or _as_utc(task.expires_at) <= now
    ):
        raise HTTPException(status_code=409, detail="office_task_lease_lost")

    capabilities = set(task.task_contract.get("requested_capabilities", []))
    if kind in {"patch", "rollback"} and "patch.propose" not in capabilities:
        raise HTTPException(status_code=409, detail="office_task_artifact_not_allowed")

    manifest = dict(task.artifact_manifest or {})
    existing = manifest.get(kind)
    if existing is not None and existing.get("sha256") != x_artifact_sha256:
        raise HTTPException(status_code=409, detail="office_task_artifact_immutable")

    content_buffer = bytearray()
    async for chunk in request.stream():
        content_buffer.extend(chunk)
        if len(content_buffer) > MAX_ARTIFACT_BYTES:
            raise HTTPException(status_code=413, detail="artifact_size_invalid")
    content = bytes(content_buffer)
    try:
        reference = task_artifact_store().put_task(
            project_id=project_id,
            task_id=task_id,
            kind=kind,
            content=content,
            expected_sha256=x_artifact_sha256,
        )
    except ArtifactStoreError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except OSError as exc:
        raise HTTPException(status_code=503, detail="artifact_storage_unavailable") from exc

    if existing is None:
        manifest[kind] = {"sha256": reference.sha256, "size_bytes": reference.size_bytes}
        task.artifact_manifest = manifest
        session.add(
            AuditLog(
                actor_user_id=None,
                tenant_id=worker.tenant_id,
                project_id=project_id,
                action="office.task.artifact_stored",
                resource_type="office_task",
                resource_id=str(task.id),
                details=sanitize_audit_details(
                    attach_request_id(
                        {
                            "event_version": OFFICE_TASK_EVENT_VERSION,
                            "task_id": str(task.id),
                            "worker_credential_id": str(worker.id),
                            "lease_generation": lease_generation,
                            "kind": kind,
                            "sha256": reference.sha256,
                            "size_bytes": reference.size_bytes,
                        }
                    )
                ),
            )
        )
        await session.commit()

    return {
        "task_id": str(task_id),
        "kind": kind,
        "sha256": reference.sha256,
        "size_bytes": reference.size_bytes,
        "immutable": True,
    }


@router.get("/{task_id}/artifacts/{kind}")
async def read_office_task_artifact(
    project_id: UUID,
    task_id: UUID,
    kind: str,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> Response:
    if kind not in ARTIFACT_KINDS:
        raise HTTPException(status_code=422, detail="invalid_artifact_kind")
    await require_project_role(
        session, project_id, user, {"owner", "developer", "reviewer", "viewer", "super_admin"}
    )
    task = await session.scalar(
        select(OfficeTask).where(OfficeTask.project_id == project_id, OfficeTask.id == task_id)
    )
    if task is None:
        raise HTTPException(status_code=404, detail="office_task_not_found")
    entry = (task.artifact_manifest or {}).get(kind)
    if not isinstance(entry, dict) or not isinstance(entry.get("sha256"), str):
        raise HTTPException(status_code=404, detail="office_task_artifact_not_found")
    try:
        reference, content = task_artifact_store().read_task_digest(
            project_id=project_id,
            task_id=task_id,
            kind=kind,
            expected_sha256=entry["sha256"],
        )
    except ArtifactStoreError as exc:
        code = str(exc)
        status_code = 404 if code == "artifact_not_found" else 409
        raise HTTPException(status_code=status_code, detail=code) from exc
    except OSError as exc:
        raise HTTPException(status_code=503, detail="artifact_storage_unavailable") from exc
    if reference.size_bytes != entry.get("size_bytes"):
        raise HTTPException(status_code=409, detail="artifact_size_changed")
    return Response(content=content, media_type="text/plain; charset=utf-8")


@router.post("/expire", response_model=OfficeTaskExpiryRead)
async def expire_office_tasks(
    project_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    worker: Annotated[OfficeWorkerCredential, Depends(require_office_worker)],
) -> OfficeTaskExpiryRead:
    """Expire one bounded page of overdue tasks; a scheduler may safely call this repeatedly."""
    worker = await _lock_active_worker(session, project_id, worker.id)
    now = utc_now()
    tasks = await session.scalars(
        select(OfficeTask)
        .where(
            OfficeTask.tenant_id == worker.tenant_id,
            OfficeTask.project_id == project_id,
            OfficeTask.expires_at <= now,
            OfficeTask.state.in_(("queued", "blocked", "leased", "review")),
        )
        .order_by(OfficeTask.expires_at, OfficeTask.id)
        .with_for_update(skip_locked=True)
        .limit(EXPIRY_SWEEP_BATCH_SIZE)
    )
    expired = tasks.all()
    for task in expired:
        prior_state = task.state
        task.state = "expired"
        task.lease_generation += 1
        task.leased_by_credential_id = None
        task.lease_expires_at = None
        session.add(
            AuditLog(
                actor_user_id=None,
                tenant_id=worker.tenant_id,
                project_id=project_id,
                action="office.task_expired",
                resource_type="office_task",
                resource_id=str(task.id),
                details=sanitize_audit_details(
                    attach_request_id(
                        {
                            "event_version": OFFICE_TASK_EVENT_VERSION,
                            "task_id": str(task.id),
                            "previous_state": prior_state,
                            "lease_generation": task.lease_generation,
                        }
                    )
                ),
            )
        )

    has_more = await session.scalar(
        select(OfficeTask.id)
        .where(
            OfficeTask.tenant_id == worker.tenant_id,
            OfficeTask.project_id == project_id,
            OfficeTask.expires_at <= now,
            OfficeTask.state.in_(("queued", "blocked", "leased", "review")),
        )
        .limit(1)
    )
    await session.commit()
    return OfficeTaskExpiryRead(expired_count=len(expired), has_more=has_more is not None)


@router.post("", response_model=OfficeTaskRead, status_code=status.HTTP_201_CREATED)
async def submit_office_task(
    project_id: UUID,
    payload: OfficeTaskSubmit,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
    response: Response,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
) -> OfficeTaskRead:
    project, role = await _locked_project_role(session, project_id, user)
    if role not in {"owner", "developer", "super_admin"}:
        raise HTTPException(status_code=403, detail="project_role_insufficient")
    if project.status == "archived":
        raise HTTPException(status_code=409, detail="project_archived")
    if not IDEMPOTENCY_KEY_PATTERN.fullmatch(idempotency_key):
        raise HTTPException(status_code=422, detail="invalid_idempotency_key")
    if payload.project_id != project_id:
        raise HTTPException(status_code=422, detail="office_task_project_scope_mismatch")

    contract, fingerprint = _fingerprint(payload)
    try:
        validate_office_task(contract)
    except (ValidationError, ValueError) as exc:
        raise HTTPException(status_code=422, detail="office_task_contract_invalid") from exc

    now = datetime.now(UTC)
    expires_at = payload.expires_at
    if expires_at.tzinfo is None or not now < expires_at <= now + MAX_TASK_LIFETIME:
        raise HTTPException(status_code=422, detail="office_task_expiry_invalid")

    prior = await session.scalar(
        select(OfficeTask).where(
            OfficeTask.tenant_id == project.tenant_id,
            OfficeTask.project_id == project_id,
            OfficeTask.requester_id == user.id,
            OfficeTask.idempotency_key == idempotency_key,
        )
    )
    if prior is not None:
        if prior.request_fingerprint != fingerprint:
            raise HTTPException(status_code=409, detail="idempotency_scope_conflict")
        response.status_code = status.HTTP_200_OK
        return _read(prior)

    dependencies = payload.depends_on
    dependency_rows = []
    if dependencies:
        dependency_rows = list(
            (
                await session.scalars(
                    select(OfficeTask)
                    .where(
                        OfficeTask.tenant_id == project.tenant_id,
                        OfficeTask.project_id == project_id,
                        OfficeTask.id.in_(dependencies),
                    )
                    .order_by(OfficeTask.id)
                    .with_for_update()
                )
            ).all()
        )
        if len(dependency_rows) != len(dependencies):
            raise HTTPException(status_code=422, detail="office_task_dependency_not_found")
        if any(task.state in {"cancelled", "expired", "dead_letter"} for task in dependency_rows):
            raise HTTPException(status_code=409, detail="office_task_dependency_unavailable")
        fanout_rows = await session.execute(
            select(OfficeTaskDependency.depends_on_id, func.count())
            .where(
                OfficeTaskDependency.tenant_id == project.tenant_id,
                OfficeTaskDependency.project_id == project_id,
                OfficeTaskDependency.depends_on_id.in_(dependencies),
            )
            .group_by(OfficeTaskDependency.depends_on_id)
        )
        fanout = dict(fanout_rows.all())
        if any(fanout.get(dependency, 0) >= MAX_TASK_DEPENDENTS for dependency in dependencies):
            raise HTTPException(status_code=409, detail="office_task_dependency_fanout_limit")

    task_id = uuid4()
    task = OfficeTask(
        id=task_id,
        tenant_id=project.tenant_id,
        project_id=project_id,
        requester_id=user.id,
        idempotency_key=idempotency_key,
        request_fingerprint=fingerprint,
        task_type=payload.task_type,
        state="blocked" if dependencies else "queued",
        task_contract=contract,
        expires_at=expires_at,
    )
    try:
        session.add(task)
        await session.flush()
        session.add_all(
            OfficeTaskDependency(
                tenant_id=project.tenant_id,
                project_id=project_id,
                task_id=task_id,
                depends_on_id=dependency,
            )
            for dependency in dependencies
        )
        session.add(
            _audit(
                user,
                project,
                "office.task_queued",
                {"task_id": str(task_id), "task_type": task.task_type, "state": task.state},
            )
        )
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        prior = await session.scalar(
            select(OfficeTask).where(
                OfficeTask.tenant_id == project.tenant_id,
                OfficeTask.project_id == project_id,
                OfficeTask.requester_id == user.id,
                OfficeTask.idempotency_key == idempotency_key,
            )
        )
        if prior is not None and prior.request_fingerprint == fingerprint:
            response.status_code = status.HTTP_200_OK
            return _read(prior)
        if prior is not None:
            raise HTTPException(status_code=409, detail="idempotency_scope_conflict") from exc
        raise HTTPException(status_code=409, detail="office_task_conflict") from exc
    await session.refresh(task)
    return _read(task)


@router.get("", response_model=list[OfficeTaskRead])
async def list_office_tasks(
    project_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
    state_filter: Annotated[
        Literal[
            "queued",
            "blocked",
            "leased",
            "review",
            "completed",
            "cancelled",
            "dead_letter",
            "expired",
        ]
        | None,
        Query(alias="state", description="Filter tasks by their inert backlog state."),
    ] = None,
    limit: PageLimit = DEFAULT_PAGE_SIZE,
    offset: PageOffset = 0,
) -> list[OfficeTaskRead]:
    project, _role = await _visible_project_role(session, project_id, user)
    statement = select(OfficeTask).where(
        OfficeTask.tenant_id == project.tenant_id,
        OfficeTask.project_id == project_id,
    )
    if state_filter is not None:
        statement = statement.where(OfficeTask.state == state_filter)
    tasks = await session.scalars(
        statement.order_by(OfficeTask.created_at.desc(), OfficeTask.id).limit(limit).offset(offset)
    )
    return [_read(task) for task in tasks.all()]


@router.post("/{task_id}/cancel", response_model=OfficeTaskRead)
async def cancel_office_task(
    project_id: UUID,
    task_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> OfficeTaskRead:
    project, role = await _locked_project_role(session, project_id, user)
    task = await session.scalar(
        select(OfficeTask)
        .where(
            OfficeTask.tenant_id == project.tenant_id,
            OfficeTask.project_id == project_id,
            OfficeTask.id == task_id,
        )
        .with_for_update()
    )
    if task is None:
        raise HTTPException(status_code=404, detail="office_task_not_found")
    if task.requester_id != user.id and role not in {"owner", "super_admin"}:
        raise HTTPException(status_code=403, detail="office_task_cancel_forbidden")
    if task.state == "cancelled":
        return _read(task)
    if task.state not in {"queued", "blocked", "leased", "review"}:
        raise HTTPException(status_code=409, detail="office_task_not_cancellable")

    previous_state = task.state
    task.state = "cancelled"
    task.cancelled_at = utc_now()
    task.leased_by_credential_id = None
    task.lease_expires_at = None
    session.add(
        _audit(
            user,
            project,
            "office.task_cancelled",
            {"task_id": str(task.id), "previous_state": previous_state},
        )
    )
    await session.commit()
    await session.refresh(task)
    return _read(task)
