"""Add immutable non-executing Unified Work runtime-task controls.

Revision ID: 20261202_09
Revises: 20261202_08

The table is a bounded control-plane record for an already approved Unified
Work package. It is not a scheduler queue and does not add worker assignment,
source access, model/shell invocation, budget/quota reservation, external
dispatch, release, deployment, or delivery capability.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "20261202_09"
down_revision: str | None = "20261202_08"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "unified_work_runtime_tasks",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", UUID(as_uuid=True), nullable=False),
        sa.Column("runtime_task_id", sa.String(length=64), nullable=False),
        sa.Column("work_item_id", sa.String(length=64), nullable=False),
        sa.Column("plan_id", sa.String(length=64), nullable=False),
        sa.Column("plan_sha256", sa.String(length=64), nullable=False),
        sa.Column("work_package_id", sa.String(length=64), nullable=False),
        sa.Column("runtime_task_state", sa.String(length=32), nullable=False),
        sa.Column("queue_admission_state", sa.String(length=32), nullable=False),
        sa.Column("queue_state", sa.String(length=32), nullable=False),
        sa.Column("worker_assignment_state", sa.String(length=32), nullable=False),
        sa.Column("worker_runtime_state", sa.String(length=32), nullable=False),
        sa.Column("execution_state", sa.String(length=32), nullable=False),
        sa.Column("source_access_state", sa.String(length=32), nullable=False),
        sa.Column("quota_reservation_state", sa.String(length=32), nullable=False),
        sa.Column("budget_allocation_state", sa.String(length=32), nullable=False),
        sa.Column("external_dispatch_state", sa.String(length=32), nullable=False),
        sa.Column("document_sha256", sa.String(length=64), nullable=False),
        sa.Column("document", sa.JSON(), nullable=False),
        sa.Column("registered_by", UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "project_id"],
            ["projects.tenant_id", "projects.id"],
            ondelete="CASCADE",
            name="fk_unified_work_runtime_tasks_tenant_project",
        ),
        sa.ForeignKeyConstraint(["registered_by"], ["users.id"], ondelete="RESTRICT"),
        sa.UniqueConstraint(
            "tenant_id",
            "project_id",
            "runtime_task_id",
            name="uq_unified_work_runtime_tasks_scope_task",
        ),
        sa.UniqueConstraint(
            "tenant_id",
            "project_id",
            "plan_id",
            "work_package_id",
            name="uq_unified_work_runtime_tasks_scope_plan_package",
        ),
        sa.CheckConstraint(
            "length(plan_sha256) = 64",
            name="ck_unified_work_runtime_tasks_plan_sha256_length",
        ),
        sa.CheckConstraint(
            "length(document_sha256) = 64",
            name="ck_unified_work_runtime_tasks_document_sha256_length",
        ),
        sa.CheckConstraint(
            "runtime_task_state = 'registered_not_enqueued'",
            name="ck_unified_work_runtime_tasks_state",
        ),
        sa.CheckConstraint(
            "queue_admission_state = 'not_admitted'",
            name="ck_unified_work_runtime_tasks_queue_admission",
        ),
        sa.CheckConstraint(
            "queue_state = 'not_created'",
            name="ck_unified_work_runtime_tasks_queue_state",
        ),
        sa.CheckConstraint(
            "worker_assignment_state = 'not_created'",
            name="ck_unified_work_runtime_tasks_worker_assignment",
        ),
        sa.CheckConstraint(
            "worker_runtime_state = 'disabled'",
            name="ck_unified_work_runtime_tasks_worker_runtime",
        ),
        sa.CheckConstraint(
            "execution_state = 'disabled'",
            name="ck_unified_work_runtime_tasks_execution",
        ),
        sa.CheckConstraint(
            "source_access_state = 'not_granted'",
            name="ck_unified_work_runtime_tasks_source_access",
        ),
        sa.CheckConstraint(
            "quota_reservation_state = 'not_reserved'",
            name="ck_unified_work_runtime_tasks_quota_reservation",
        ),
        sa.CheckConstraint(
            "budget_allocation_state = 'not_allocated'",
            name="ck_unified_work_runtime_tasks_budget_allocation",
        ),
        sa.CheckConstraint(
            "external_dispatch_state = 'disabled'",
            name="ck_unified_work_runtime_tasks_external_dispatch",
        ),
    )
    op.create_index(
        "ix_unified_work_runtime_tasks_tenant_id",
        "unified_work_runtime_tasks",
        ["tenant_id"],
    )
    op.create_index(
        "ix_unified_work_runtime_tasks_project_id",
        "unified_work_runtime_tasks",
        ["project_id"],
    )
    op.create_index(
        "ix_unified_work_runtime_tasks_project_created",
        "unified_work_runtime_tasks",
        ["project_id", "created_at", "id"],
    )
    op.create_index(
        "ix_unified_work_runtime_tasks_project_work_item",
        "unified_work_runtime_tasks",
        ["project_id", "work_item_id", "created_at", "id"],
    )


def downgrade() -> None:
    op.drop_table("unified_work_runtime_tasks")
