"""Durable human approval inbox. Queued records are data, never shell commands."""

import json
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from no7_api.auth import get_current_user
from no7_api.database import get_db_session
from no7_api.models import OfficeApproval, User
from no7_api.policy import project_role, require_project_role
from no7_api.projects import _audit, _lock_project, _require_writable

router = APIRouter(prefix="/api/v1/projects/{project_id}/approvals", tags=["approvals"])
Session = Annotated[AsyncSession, Depends(get_db_session)]
Actor = Annotated[User, Depends(get_current_user)]


class ApprovalManifest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    task_ref: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")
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
    if not project.repository_url:
        raise HTTPException(status_code=409, detail="project_repository_required")
    manifest = payload.manifest.model_dump(mode="json")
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
