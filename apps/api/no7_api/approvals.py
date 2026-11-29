"""Durable human approval inbox. Queued records are data, never shell commands."""

import json
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from no7_api.artifact_store import ARTIFACT_KINDS, ArtifactStoreError, ImmutableArtifactStore
from no7_api.auth import get_current_user
from no7_api.database import get_db_session
from no7_api.models import OfficeApproval, User
from no7_api.policy import project_role, require_project_role
from no7_api.projects import _audit, _lock_project, _require_writable
from no7_api.settings import get_settings

router = APIRouter(prefix="/api/v1/projects/{project_id}/approvals", tags=["approvals"])
Session = Annotated[AsyncSession, Depends(get_db_session)]
Actor = Annotated[User, Depends(get_current_user)]


class ApprovalManifest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    task_ref: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")
    office_task_id: UUID | None = None
    action: Literal["staging.deploy", "service.restart", "database.migrate", "pull_request.merge"]
    environment: Literal["staging", "isolated_worktree"]
    host_ref: Literal["vm100-office-staging", "windows-dev-worktree"]
    base_sha: str = Field(pattern=r"^[a-f0-9]{40}$")
    patch_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    evidence_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    rollback_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    paths: list[str] = Field(min_length=1, max_length=100)

    @field_validator("paths")
    @classmethod
    def safe_paths(cls, values: list[str]) -> list[str]:
        for value in values:
            parts = value.lower().split("/")
            if (
                len(value) > 240
                or "\\" in value
                or ":" in value
                or any(ord(c) < 32 for c in value)
                or any(
                    p in {"", ".", "..", ".git", ".ssh", "secrets", "credentials"}
                    or p.startswith(".env")
                    for p in parts
                )
            ):
                raise ValueError("invalid_or_sensitive_path")
        return sorted(set(values))


class ApprovalCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    idempotency_key: UUID
    manifest: ApprovalManifest


class ApprovalDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")
    decision: Literal["approve", "reject"]


def clock() -> datetime:
    return datetime.now(UTC)


def as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def public(row: OfficeApproval) -> dict:
    state = row.state
    if state in {"pending", "queued"} and as_utc(row.expires_at) <= clock():
        state = "expired"
    return {
        "id": row.id,
        "project_id": row.project_id,
        "tenant_id": row.tenant_id,
        "requested_by": row.requested_by,
        "decided_by": row.decided_by,
        "manifest": row.manifest,
        "fingerprint": row.fingerprint,
        "state": state,
        "created_at": row.created_at,
        "expires_at": row.expires_at,
        "decided_at": row.decided_at,
        "execution_enabled": False,
        "review_state": row.review_state,
        "review_cursor": row.review_cursor,
        "review_report": row.review_report,
        "review_decision": row.review_decision,
        "review_decided_by": row.review_decided_by,
        "review_decided_at": row.review_decided_at,
    }


async def authorized(session: AsyncSession, project_id: UUID, user: User, roles: set[str]):
    # Existing project/tenant locks serialize with membership revocation.
    await require_project_role(session, project_id, user, roles)
    project = await _lock_project(session, project_id)
    _require_writable(project)
    await require_project_role(session, project_id, user, roles)
    return project


@router.post("", status_code=201)
async def request_approval(
    project_id: UUID, payload: ApprovalCreate, session: Session, user: Actor
):
    project = await authorized(session, project_id, user, {"owner", "developer", "super_admin"})
    if payload.manifest.office_task_id is not None:
        from no7_api.models import OfficeTask

        if payload.manifest.task_ref != str(payload.manifest.office_task_id):
            raise HTTPException(status_code=409, detail="office_review_task_link_invalid")
        linked_task = await session.scalar(
            select(OfficeTask).where(
                OfficeTask.tenant_id == project.tenant_id,
                OfficeTask.project_id == project_id,
                OfficeTask.id == payload.manifest.office_task_id,
            )
        )
        if (
            linked_task is None
            or linked_task.task_contract.get("human_review_required") is not True
        ):
            raise HTTPException(status_code=409, detail="office_review_task_link_invalid")
        existing_approvals = await session.scalars(
            select(OfficeApproval).where(OfficeApproval.project_id == project_id)
        )
        if any(
            row.manifest.get("manifest", {}).get("office_task_id")
            == str(payload.manifest.office_task_id)
            for row in existing_approvals.all()
            if isinstance(row.manifest, dict)
        ):
            raise HTTPException(status_code=409, detail="office_review_task_approval_exists")
    if not project.repository_url:
        raise HTTPException(status_code=409, detail="project_repository_required")
    manifest = payload.manifest.model_dump(mode="json", exclude_none=True)
    scope = {
        "tenant_id": str(project.tenant_id),
        "project_id": str(project.id),
        "repository_url": project.repository_url,
        "manifest": manifest,
    }
    fingerprint = sha256(
        json.dumps(scope, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    previous = await session.scalar(
        select(OfficeApproval).where(
            OfficeApproval.project_id == project.id,
            OfficeApproval.requested_by == user.id,
            OfficeApproval.idempotency_key == payload.idempotency_key,
        )
    )
    if previous:
        if previous.fingerprint != fingerprint:
            raise HTTPException(status_code=409, detail="idempotency_scope_conflict")
        return public(previous)
    row = OfficeApproval(
        tenant_id=project.tenant_id,
        project_id=project.id,
        requested_by=user.id,
        idempotency_key=payload.idempotency_key,
        manifest=scope,
        fingerprint=fingerprint,
        expires_at=clock() + timedelta(minutes=15),
    )
    session.add(row)
    await session.flush()
    session.add(
        _audit(
            user,
            project,
            "office.approval.requested",
            {"approval_id": str(row.id), "fingerprint": fingerprint},
        )
    )
    await session.commit()
    return public(row)


@router.get("")
async def list_approvals(
    project_id: UUID,
    session: Session,
    user: Actor,
    limit: int = 50,
    review_candidates: bool = False,
):
    await require_project_role(
        session, project_id, user, {"owner", "developer", "reviewer", "super_admin"}
    )
    if not 1 <= limit <= 100:
        raise HTTPException(status_code=422, detail="invalid_limit")
    query = select(OfficeApproval).where(OfficeApproval.project_id == project_id)
    if review_candidates:
        query = query.where(
            OfficeApproval.state == "queued",
            OfficeApproval.review_state.in_(["idle", "running"]),
            OfficeApproval.expires_at > clock(),
        )
        query = query.order_by(OfficeApproval.created_at, OfficeApproval.id)
    else:
        query = query.order_by(OfficeApproval.created_at.desc(), OfficeApproval.id)
    rows = await session.scalars(query.limit(limit))
    return [public(row) for row in rows]


@router.post("/{approval_id}/decision")
async def decide(
    project_id: UUID, approval_id: UUID, payload: ApprovalDecision, session: Session, user: Actor
):
    project = await authorized(session, project_id, user, {"owner", "super_admin"})
    row = await session.scalar(
        select(OfficeApproval).where(
            OfficeApproval.id == approval_id, OfficeApproval.project_id == project_id
        )
    )
    if row is None:
        raise HTTPException(status_code=404, detail="approval_not_found")
    if row.requested_by == user.id:
        raise HTTPException(status_code=403, detail="self_approval_forbidden")
    if row.fingerprint != payload.fingerprint:
        raise HTTPException(status_code=409, detail="approval_fingerprint_changed")
    if row.state != "pending":
        raise HTTPException(status_code=409, detail="approval_already_decided")
    if as_utc(row.expires_at) <= clock():
        row.state = "expired"
        session.add(_audit(user, project, "office.approval.expired", {"approval_id": str(row.id)}))
        await session.commit()
        raise HTTPException(status_code=410, detail="approval_expired")
    requester = await session.get(User, row.requested_by)
    requester_role = await project_role(session, project_id, requester) if requester else None
    if (
        not requester
        or not requester.is_active
        or requester_role not in {"owner", "developer", "super_admin"}
        or project.repository_url != row.manifest["repository_url"]
    ):
        raise HTTPException(status_code=409, detail="requester_or_repository_changed")
    if payload.decision == "approve":
        verify_required_artifacts(row, project_id)
    # The request becomes the durable queue record in the same transaction as audit.
    # Conditional update prevents replay even where SELECT FOR UPDATE is unavailable.
    new_state = "queued" if payload.decision == "approve" else "rejected"
    changed = await session.execute(
        update(OfficeApproval)
        .where(OfficeApproval.id == row.id, OfficeApproval.state == "pending")
        .values(state=new_state, decided_by=user.id, decided_at=clock())
    )
    if changed.rowcount != 1:
        raise HTTPException(status_code=409, detail="approval_already_decided")
    session.add(
        _audit(
            user,
            project,
            "office.approval." + new_state,
            {"approval_id": str(row.id), "fingerprint": row.fingerprint},
        )
    )
    await session.commit()
    await session.refresh(row)
    return public(row)


@router.post("/{approval_id}/cancel")
async def cancel(project_id: UUID, approval_id: UUID, session: Session, user: Actor):
    project = await authorized(session, project_id, user, {"owner", "developer", "super_admin"})
    row = await session.scalar(
        select(OfficeApproval).where(
            OfficeApproval.id == approval_id, OfficeApproval.project_id == project_id
        )
    )
    if row is None:
        raise HTTPException(status_code=404, detail="approval_not_found")
    role = await project_role(session, project_id, user)
    if row.requested_by != user.id and role not in {"owner", "super_admin"}:
        raise HTTPException(status_code=403, detail="cancel_role_insufficient")
    changed = await session.execute(
        update(OfficeApproval)
        .where(OfficeApproval.id == row.id, OfficeApproval.state.in_(["pending", "queued"]))
        .values(state="cancelled")
    )
    if changed.rowcount != 1:
        raise HTTPException(status_code=409, detail="approval_terminal")
    session.add(_audit(user, project, "office.approval.cancelled", {"approval_id": str(row.id)}))
    await session.commit()
    await session.refresh(row)
    return public(row)


class ReviewStart(BaseModel):
    model_config = ConfigDict(extra="forbid")
    fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")


class ReviewDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")
    decision: Literal["accepted", "changes_requested"]
    inspected_artifacts: Literal[True]


@router.post("/{approval_id}/review")
async def review_once(
    project_id: UUID, approval_id: UUID, payload: ReviewStart, session: Session, user: Actor
):
    """Bounded metadata review under a reviewer identity, never operational dispatch."""
    from no7_api.office_review import run_review_once

    return await run_review_once(
        session,
        project_id=project_id,
        approval_id=approval_id,
        worker_id=user.id,
        fingerprint=payload.fingerprint,
    )


@router.post("/{approval_id}/review-decision")
async def decide_review(
    project_id: UUID,
    approval_id: UUID,
    payload: ReviewDecision,
    session: Session,
    user: Actor,
):
    """Record an independent human review; this never authorizes execution."""
    from no7_api.office_review import _context

    project, row, _, _ = await _context(
        session,
        project_id=project_id,
        approval_id=approval_id,
        worker_id=user.id,
        fingerprint=payload.fingerprint,
    )
    if row.review_state != "completed" or not isinstance(row.review_report, dict):
        raise HTTPException(status_code=409, detail="approval_metadata_review_required")
    report = row.review_report
    if (
        report.get("kind") != "manifest_consistency_only"
        or report.get("complete") is not True
        or report.get("artifact_content_verified") is not False
        or report.get("execution_enabled") is not False
    ):
        raise HTTPException(status_code=409, detail="approval_metadata_review_invalid")
    verify_required_artifacts(row, project_id)
    decided_at = clock()
    changed = await session.execute(
        update(OfficeApproval)
        .where(
            OfficeApproval.id == row.id,
            OfficeApproval.project_id == project_id,
            OfficeApproval.state == "queued",
            OfficeApproval.review_decision.is_(None),
        )
        .values(
            state=("changes_requested" if payload.decision == "changes_requested" else "queued"),
            review_decision=payload.decision,
            review_decided_by=user.id,
            review_decided_at=decided_at,
        )
    )
    if changed.rowcount != 1:
        raise HTTPException(status_code=409, detail="approval_review_already_decided")
    session.add(
        _audit(
            user,
            project,
            "office.approval." + payload.decision,
            {
                "approval_id": str(row.id),
                "fingerprint": row.fingerprint,
                "decision": payload.decision,
            },
        )
    )
    if payload.decision == "accepted" and row.manifest["manifest"].get("office_task_id"):
        from no7_api.office_task_reviews import accept_reviewed_office_task

        await accept_reviewed_office_task(
            session,
            tenant_id=row.tenant_id,
            project_id=project_id,
            task_id=UUID(row.manifest["manifest"]["office_task_id"]),
            approval_id=row.id,
            reviewer_id=user.id,
            accepted_at=decided_at,
        )
    await session.commit()
    await session.refresh(row)
    return public(row)


ARTIFACT_DIGEST_FIELDS = {
    "patch": "patch_sha256",
    "evidence": "evidence_sha256",
    "rollback": "rollback_sha256",
}


def artifact_store() -> ImmutableArtifactStore:
    root = get_settings().artifact_root
    if not root:
        raise HTTPException(status_code=503, detail="artifact_storage_not_configured")
    try:
        return ImmutableArtifactStore(root)
    except ArtifactStoreError as exc:
        raise HTTPException(status_code=503, detail="artifact_storage_not_ready") from exc


def verify_required_artifacts(row: OfficeApproval, project_id: UUID) -> None:
    """Require every manifest-bound artifact to be present and digest-valid before queueing."""
    store = artifact_store()
    manifest = row.manifest.get("manifest", {})
    for kind, digest_field in ARTIFACT_DIGEST_FIELDS.items():
        try:
            store.read_digest(
                project_id=project_id,
                approval_id=row.id,
                kind=kind,
                expected_sha256=manifest.get(digest_field),
            )
        except ArtifactStoreError as exc:
            if str(exc) == "artifact_not_found":
                raise HTTPException(
                    status_code=409, detail="approval_artifacts_incomplete"
                ) from exc
            if str(exc) == "artifact_unavailable":
                raise HTTPException(status_code=503, detail="artifact_storage_unavailable") from exc
            raise HTTPException(status_code=409, detail="approval_artifact_invalid") from exc
        except OSError as exc:
            raise HTTPException(status_code=503, detail="artifact_storage_unavailable") from exc


async def scoped_approval(session: AsyncSession, project_id: UUID, approval_id: UUID):
    row = await session.scalar(
        select(OfficeApproval).where(
            OfficeApproval.id == approval_id, OfficeApproval.project_id == project_id
        )
    )
    if row is None:
        raise HTTPException(status_code=404, detail="approval_not_found")
    return row


@router.put("/{approval_id}/artifacts/{kind}")
async def upload_artifact(
    project_id: UUID,
    approval_id: UUID,
    kind: str,
    request: Request,
    session: Session,
    user: Actor,
    x_artifact_sha256: Annotated[str, Header()],
):
    """Store one bounded text artifact whose digest is already bound into the approval manifest."""
    if kind not in ARTIFACT_KINDS:
        raise HTTPException(status_code=422, detail="invalid_artifact_kind")
    project = await authorized(session, project_id, user, {"owner", "developer"})
    row = await scoped_approval(session, project_id, approval_id)
    if row.state != "pending" or as_utc(row.expires_at) <= clock():
        raise HTTPException(status_code=409, detail="artifact_approval_unavailable")
    if (
        request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
        != "application/octet-stream"
    ):
        raise HTTPException(status_code=415, detail="artifact_content_type_required")
    expected = row.manifest.get("manifest", {}).get(ARTIFACT_DIGEST_FIELDS[kind])
    if expected != x_artifact_sha256:
        raise HTTPException(status_code=409, detail="artifact_manifest_digest_mismatch")
    try:
        reference = artifact_store().put(
            project_id=project.id,
            approval_id=row.id,
            kind=kind,
            content=await request.body(),
            expected_sha256=x_artifact_sha256,
        )
    except ArtifactStoreError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except OSError as exc:
        raise HTTPException(status_code=503, detail="artifact_storage_unavailable") from exc
    session.add(
        _audit(
            user,
            project,
            "office.artifact.stored",
            {"approval_id": str(row.id), "kind": kind, "sha256": reference.sha256},
        )
    )
    await session.commit()
    return {
        "approval_id": str(row.id),
        "kind": reference.kind,
        "sha256": reference.sha256,
        "size_bytes": reference.size_bytes,
        "immutable": True,
    }


@router.get("/{approval_id}/artifacts/{kind}")
async def read_artifact(
    project_id: UUID,
    approval_id: UUID,
    kind: str,
    session: Session,
    user: Actor,
):
    """Return verified UTF-8 artifact text for an authorized project member."""
    if kind not in ARTIFACT_KINDS:
        raise HTTPException(status_code=422, detail="invalid_artifact_kind")
    await require_project_role(
        session, project_id, user, {"owner", "developer", "reviewer", "viewer", "super_admin"}
    )
    row = await scoped_approval(session, project_id, approval_id)
    expected = row.manifest.get("manifest", {}).get(ARTIFACT_DIGEST_FIELDS[kind])
    try:
        _, content = artifact_store().read_digest(
            project_id=project_id,
            approval_id=approval_id,
            kind=kind,
            expected_sha256=expected,
        )
    except ArtifactStoreError as exc:
        code = str(exc)
        status_code = 404 if code == "artifact_not_found" else 409
        raise HTTPException(status_code=status_code, detail=code) from exc
    except OSError as exc:
        raise HTTPException(status_code=503, detail="artifact_storage_unavailable") from exc
    return Response(
        content=content,
        media_type="text/plain",
        headers={"X-Artifact-SHA256": expected, "Content-Disposition": "inline"},
    )
