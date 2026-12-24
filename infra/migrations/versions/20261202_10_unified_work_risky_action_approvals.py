"""Add time-bounded, metadata-only Unified Work risky-action approvals.

Revision ID: 20261202_10
Revises: 20261202_09

The table records an auditable human request/decision scoped to an immutable
non-enqueued U14 runtime-task control. An approval is not runtime authorization:
this migration adds no queue, scheduler, worker, source access, model/shell/test
invocation, mutation, budget reservation, external dispatch, release, deployment,
or delivery capability.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "20261202_10"
down_revision: str | None = "20261202_09"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None

RISKY_ACTIONS = (
    "queue_admission",
    "worker_assignment",
    "worker_start",
    "worker_retry",
    "source_access",
    "shell_test_execution",
    "external_dispatch",
)


def upgrade() -> None:
    op.create_table(
        "unified_work_risky_action_approvals",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", UUID(as_uuid=True), nullable=False),
        sa.Column("approval_request_key", sa.String(length=64), nullable=False),
        sa.Column("runtime_task_id", sa.String(length=64), nullable=False),
        sa.Column("work_item_id", sa.String(length=64), nullable=False),
        sa.Column("plan_id", sa.String(length=64), nullable=False),
        sa.Column("plan_sha256", sa.String(length=64), nullable=False),
        sa.Column("work_package_id", sa.String(length=64), nullable=False),
        sa.Column("requested_action", sa.String(length=32), nullable=False),
        sa.Column("request_reason_ref", sa.String(length=128), nullable=False),
        sa.Column("requested_duration_minutes", sa.Integer(), nullable=False),
        sa.Column("request_sha256", sa.String(length=64), nullable=False),
        sa.Column("requested_by", UUID(as_uuid=True), nullable=False),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("decision", sa.String(length=16), nullable=True),
        sa.Column("decision_reason_ref", sa.String(length=128), nullable=True),
        sa.Column("decided_by", UUID(as_uuid=True), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "project_id"],
            ["projects.tenant_id", "projects.id"],
            ondelete="CASCADE",
            name="fk_uw_risky_approval_tenant_project",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "project_id", "runtime_task_id"],
            [
                "unified_work_runtime_tasks.tenant_id",
                "unified_work_runtime_tasks.project_id",
                "unified_work_runtime_tasks.runtime_task_id",
            ],
            ondelete="RESTRICT",
            name="fk_uw_risky_approval_runtime_task",
        ),
        sa.ForeignKeyConstraint(["requested_by"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["decided_by"], ["users.id"], ondelete="RESTRICT"),
        sa.UniqueConstraint(
            "tenant_id",
            "project_id",
            "approval_request_key",
            name="uq_uw_risky_approval_scope_key",
        ),
        sa.CheckConstraint(
            "requested_action IN (" + ",".join(repr(value) for value in RISKY_ACTIONS) + ")",
            name="ck_uw_risky_approval_action",
        ),
        sa.CheckConstraint(
            "requested_duration_minutes >= 5 AND requested_duration_minutes <= 60",
            name="ck_uw_risky_approval_duration",
        ),
        sa.CheckConstraint(
            "length(plan_sha256) = 64",
            name="ck_uw_risky_approval_plan_sha256",
        ),
        sa.CheckConstraint(
            "length(request_sha256) = 64",
            name="ck_uw_risky_approval_request_sha256",
        ),
        sa.CheckConstraint("expires_at > requested_at", name="ck_uw_risky_approval_expiry"),
        sa.CheckConstraint(
            "decision IS NULL OR decision IN ('approved','rejected')",
            name="ck_uw_risky_approval_decision",
        ),
        sa.CheckConstraint(
            "(decision IS NULL AND decision_reason_ref IS NULL AND decided_by IS NULL "
            "AND decided_at IS NULL) OR (decision IN ('approved','rejected') "
            "AND decision_reason_ref IS NOT NULL AND decided_by IS NOT NULL "
            "AND decided_at IS NOT NULL)",
            name="ck_uw_risky_approval_resolution",
        ),
        sa.CheckConstraint(
            "decided_by IS NULL OR decided_by <> requested_by",
            name="ck_uw_risky_approval_separation",
        ),
    )
    op.create_index(
        "ix_unified_work_risky_action_approvals_tenant_id",
        "unified_work_risky_action_approvals",
        ["tenant_id"],
    )
    op.create_index(
        "ix_unified_work_risky_action_approvals_project_id",
        "unified_work_risky_action_approvals",
        ["project_id"],
    )
    op.create_index(
        "ix_unified_work_risky_action_approvals_expires_at",
        "unified_work_risky_action_approvals",
        ["expires_at"],
    )
    op.create_index(
        "ix_uw_risky_approval_project_created",
        "unified_work_risky_action_approvals",
        ["project_id", "created_at", "id"],
    )
    op.create_index(
        "ix_uw_risky_approval_project_task_created",
        "unified_work_risky_action_approvals",
        ["project_id", "runtime_task_id", "created_at", "id"],
    )


def downgrade() -> None:
    op.drop_table("unified_work_risky_action_approvals")
