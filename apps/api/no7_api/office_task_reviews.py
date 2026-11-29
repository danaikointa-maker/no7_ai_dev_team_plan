"""Link optional human review outcomes to Office task DAG completion."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from no7_api.models import AuditLog, OfficeApproval, OfficeTask, OfficeTaskDependency
from no7_api.redaction import attach_request_id, sanitize_audit_details

EVENT_VERSION = 1


def _as_utc(value: datetime) -> datetime:
    from datetime import UTC

    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


async def has_accepted_task_review(
    session: AsyncSession, *, tenant_id: UUID, project_id: UUID, task_id: UUID
) -> bool:
    """Return true only for an independently accepted, still-queued approval bound to this task."""
    approvals = await session.scalars(
        select(OfficeApproval).where(
            OfficeApproval.tenant_id == tenant_id,
            OfficeApproval.project_id == project_id,
            OfficeApproval.state == "queued",
            OfficeApproval.review_decision == "accepted",
        )
    )
    return any(
        row.manifest.get("manifest", {}).get("office_task_id") == str(task_id)
        for row in approvals.all()
        if isinstance(row.manifest, dict)
    )


async def _unblock_dependents(
    session: AsyncSession,
    *,
    task: OfficeTask,
    actor_user_id: UUID | None,
    now: datetime,
) -> None:
    dependent_ids = await session.scalars(
        select(OfficeTaskDependency.task_id)
        .where(
            OfficeTaskDependency.tenant_id == task.tenant_id,
            OfficeTaskDependency.project_id == task.project_id,
            OfficeTaskDependency.depends_on_id == task.id,
        )
        .order_by(OfficeTaskDependency.task_id)
    )
    for dependent_id in dependent_ids.all():
        dependent = await session.scalar(
            select(OfficeTask)
            .where(
                OfficeTask.tenant_id == task.tenant_id,
                OfficeTask.project_id == task.project_id,
                OfficeTask.id == dependent_id,
                OfficeTask.state == "blocked",
            )
            .with_for_update()
        )
        if dependent is None or _as_utc(dependent.expires_at) <= _as_utc(now):
            continue
        prerequisite_states = await session.scalars(
            select(OfficeTask.state)
            .join(
                OfficeTaskDependency,
                (OfficeTaskDependency.tenant_id == OfficeTask.tenant_id)
                & (OfficeTaskDependency.project_id == OfficeTask.project_id)
                & (OfficeTaskDependency.depends_on_id == OfficeTask.id),
            )
            .where(
                OfficeTaskDependency.tenant_id == task.tenant_id,
                OfficeTaskDependency.project_id == task.project_id,
                OfficeTaskDependency.task_id == dependent.id,
            )
        )
        states = prerequisite_states.all()
        if not states or any(state != "completed" for state in states):
            continue
        dependent.state = "queued"
        session.add(
            AuditLog(
                actor_user_id=actor_user_id,
                tenant_id=task.tenant_id,
                project_id=task.project_id,
                action="office.task_unblocked",
                resource_type="office_task",
                resource_id=str(dependent.id),
                details=sanitize_audit_details(
                    attach_request_id(
                        {
                            "event_version": EVENT_VERSION,
                            "task_id": str(dependent.id),
                            "dependency_task_id": str(task.id),
                        }
                    )
                ),
            )
        )


async def accept_reviewed_office_task(
    session: AsyncSession,
    *,
    tenant_id: UUID,
    project_id: UUID,
    task_id: UUID,
    approval_id: UUID,
    reviewer_id: UUID,
    accepted_at: datetime,
) -> None:
    """Complete a gated task only after its independent reviewer accepts the linked approval."""
    task = await session.scalar(
        select(OfficeTask)
        .where(
            OfficeTask.tenant_id == tenant_id,
            OfficeTask.project_id == project_id,
            OfficeTask.id == task_id,
        )
        .with_for_update()
    )
    if (
        task is None
        or task.state != "review"
        or task.task_contract.get("human_review_required") is not True
        or _as_utc(task.expires_at) <= _as_utc(accepted_at)
    ):
        return
    approval = await session.scalar(
        select(OfficeApproval).where(
            OfficeApproval.id == approval_id,
            OfficeApproval.tenant_id == tenant_id,
            OfficeApproval.project_id == project_id,
            OfficeApproval.state == "queued",
            OfficeApproval.review_decision == "accepted",
        )
    )
    if approval is None or approval.manifest.get("manifest", {}).get("office_task_id") != str(
        task.id
    ):
        return
    task.state = "completed"
    task.completed_at = accepted_at
    session.add(
        AuditLog(
            actor_user_id=reviewer_id,
            tenant_id=tenant_id,
            project_id=project_id,
            action="office.task_review_accepted",
            resource_type="office_task",
            resource_id=str(task.id),
            details=sanitize_audit_details(
                attach_request_id(
                    {
                        "event_version": EVENT_VERSION,
                        "task_id": str(task.id),
                        "approval_id": str(approval.id),
                        "reviewer_id": str(reviewer_id),
                    }
                )
            ),
        )
    )
    await _unblock_dependents(session, task=task, actor_user_id=reviewer_id, now=accepted_at)
