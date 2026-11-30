"""Read-only manifest inspection with durable lease fencing; no execution tools."""

import json
from dataclasses import dataclass
from datetime import timedelta
from hashlib import sha256
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from no7_api import approvals
from no7_api.models import OfficeApproval, User
from no7_api.policy import project_role, require_project_role
from no7_api.projects import _audit, _lock_project, _require_writable

MAX_ATTEMPTS = 2
LEASE_SECONDS = 30


@dataclass(frozen=True)
class ReviewLease:
    project_id: UUID
    approval_id: UUID
    worker_id: UUID
    fingerprint: str
    generation: int
    fence: UUID


def refusal(code: str, status: int = 409) -> HTTPException:
    return HTTPException(status_code=status, detail=code)


async def _context(
    session: AsyncSession, project_id: UUID, approval_id: UUID, worker_id: UUID, fingerprint: str
):
    # Actor comes from the trusted API dependency, not a browser worker_id field.
    worker = await session.scalar(
        select(User).where(User.id == worker_id).execution_options(populate_existing=True)
    )
    if not worker or not worker.is_active:
        raise refusal("review_worker_inactive", 403)
    await require_project_role(session, project_id, worker, {"reviewer"})
    project = await _lock_project(session, project_id)
    await session.refresh(project)
    _require_writable(project)
    await require_project_role(session, project_id, worker, {"reviewer"})
    row = await session.scalar(
        select(OfficeApproval)
        .where(OfficeApproval.id == approval_id, OfficeApproval.project_id == project_id)
        .execution_options(populate_existing=True)
    )
    if row is None:
        raise refusal("review_approval_not_found", 404)
    if row.state != "queued" or approvals.as_utc(row.expires_at) <= approvals.clock():
        raise refusal("review_approval_unavailable")
    if worker_id in {row.requested_by, row.decided_by}:
        raise refusal("review_independent_actor_required", 403)
    try:
        parsed = approvals.ApprovalManifest.model_validate(row.manifest["manifest"])
    except (ValueError, KeyError, TypeError) as exc:
        raise refusal("review_scope_changed") from exc
    scope = {
        "tenant_id": str(project.tenant_id),
        "project_id": str(project.id),
        "repository_url": project.repository_url,
        "manifest": parsed.model_dump(mode="json", exclude_none=True),
    }
    digest = sha256(json.dumps(scope, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    if row.fingerprint != fingerprint or digest != fingerprint or scope != row.manifest:
        raise refusal("review_scope_changed")
    for actor_id, roles in (
        (row.requested_by, {"owner", "developer", "super_admin"}),
        (row.decided_by, {"owner", "super_admin"}),
    ):
        actor = await session.scalar(
            select(User).where(User.id == actor_id).execution_options(populate_existing=True)
        )
        if (
            not actor
            or not actor.is_active
            or await project_role(session, project_id, actor) not in roles
        ):
            raise refusal("review_authority_revoked", 403)
    return project, row, worker, parsed


async def claim_review(
    session: AsyncSession, *, project_id: UUID, approval_id: UUID, worker_id: UUID, fingerprint: str
) -> ReviewLease:
    project, row, worker, _ = await _context(
        session, project_id, approval_id, worker_id, fingerprint
    )
    now = approvals.clock()
    if row.review_state not in {"idle", "running"}:
        raise refusal("review_terminal")
    if row.review_state == "running" and (
        not row.review_lease_until or approvals.as_utc(row.review_lease_until) > now
    ):
        raise refusal("review_already_leased")
    if row.review_attempts >= MAX_ATTEMPTS:
        row.review_state = "exhausted"
        session.add(
            _audit(worker, project, "office.review.exhausted", {"approval_id": str(row.id)})
        )
        await session.commit()
        raise refusal("review_attempts_exhausted")
    old_generation = row.review_generation
    fence = uuid4()
    changed = await session.execute(
        update(OfficeApproval)
        .where(OfficeApproval.id == row.id, OfficeApproval.review_generation == old_generation)
        .values(
            review_generation=old_generation + 1,
            review_worker_id=worker_id,
            review_fence=fence,
            review_attempts=row.review_attempts + 1,
            review_state="running",
            review_lease_until=min(
                now + timedelta(seconds=LEASE_SECONDS), approvals.as_utc(row.expires_at)
            ),
        )
    )
    if changed.rowcount != 1:
        raise refusal("review_claim_conflict")
    session.add(
        _audit(
            worker,
            project,
            "office.review.claimed",
            {"approval_id": str(row.id), "generation": old_generation + 1},
        )
    )
    await session.commit()
    return ReviewLease(project_id, approval_id, worker_id, fingerprint, old_generation + 1, fence)


async def checkpoint_review(
    session: AsyncSession, lease: ReviewLease, *, expected_cursor: int
) -> dict:
    project, row, worker, manifest = await _context(
        session, lease.project_id, lease.approval_id, lease.worker_id, lease.fingerprint
    )
    now = approvals.clock()
    if (
        row.review_state != "running"
        or row.review_worker_id != lease.worker_id
        or row.review_generation != lease.generation
        or row.review_fence != lease.fence
        or not row.review_lease_until
        or approvals.as_utc(row.review_lease_until) <= now
    ):
        raise refusal("review_lease_lost")
    if (
        type(expected_cursor) is not int
        or row.review_cursor != expected_cursor
        or not 0 <= expected_cursor < len(manifest.paths)
    ):
        raise refusal("review_checkpoint_conflict")
    cursor = expected_cursor + 1
    complete = cursor == len(manifest.paths)
    # Inspect declared metadata only. Do not open repository files or certify their contents.
    report = {
        "kind": "manifest_consistency_only",
        "paths_checked": cursor,
        "paths_total": len(manifest.paths),
        "artifact_content_verified": False,
        "execution_enabled": False,
        "complete": complete,
    }
    changed = await session.execute(
        update(OfficeApproval)
        .where(
            OfficeApproval.id == row.id,
            OfficeApproval.review_generation == lease.generation,
            OfficeApproval.review_fence == lease.fence,
            OfficeApproval.review_cursor == expected_cursor,
            OfficeApproval.review_state == "running",
        )
        .values(
            review_cursor=cursor,
            review_state="completed" if complete else "running",
            review_report=report,
            review_lease_until=min(
                now + timedelta(seconds=LEASE_SECONDS), approvals.as_utc(row.expires_at)
            ),
        )
    )
    if changed.rowcount != 1:
        raise refusal("review_checkpoint_conflict")
    session.add(
        _audit(
            worker,
            project,
            "office.review.completed" if complete else "office.review.checkpoint",
            {"approval_id": str(row.id), "cursor": cursor, "generation": lease.generation},
        )
    )
    await session.commit()
    return report


async def run_review_once(
    session: AsyncSession, *, project_id: UUID, approval_id: UUID, worker_id: UUID, fingerprint: str
) -> dict:
    lease = await claim_review(
        session,
        project_id=project_id,
        approval_id=approval_id,
        worker_id=worker_id,
        fingerprint=fingerprint,
    )
    row = await session.get(OfficeApproval, approval_id)
    cursor = row.review_cursor
    # Work is bounded by the manifest's <=100 canonical paths, never arbitrary code.
    for _ in range(100):
        report = await checkpoint_review(session, lease, expected_cursor=cursor)
        if report["complete"]:
            return report
        cursor += 1
    raise refusal("review_budget_exhausted")
