"""Add durable, local-only control-plane event ledger and replay checkpoints.

Revision ID: 20261202_11
Revises: 20261202_10

This is a bounded P4.1 persistence seam for human-authenticated metadata-only
``control.*`` events attached to an existing U14 non-enqueued runtime task. It
is deliberately distinct from signed Kanbo ingestion and does not wire the
future worker-event-v1 contract to a worker, queue, WebSocket, source/artifact
reader, model, shell, test runner, external dispatch, deployment, or host.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "20261202_11"
down_revision: str | None = "20261202_10"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None

LOCAL_CONTROL_EVENT_TYPES = (
    "control.run.opened",
    "control.review.recorded",
    "control.approval.requested",
    "control.approval.resolved",
    "control.run.closed",
)


def upgrade() -> None:
    op.create_table(
        "local_control_events",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", UUID(as_uuid=True), nullable=False),
        sa.Column("runtime_task_id", sa.String(length=64), nullable=False),
        sa.Column("run_id", sa.String(length=64), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("correlation_id", UUID(as_uuid=True), nullable=False),
        sa.Column("event_sha256", sa.String(length=64), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "received_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("recorded_by", UUID(as_uuid=True), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "project_id"],
            ["projects.tenant_id", "projects.id"],
            ondelete="CASCADE",
            name="fk_local_control_events_tenant_project",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "project_id", "runtime_task_id"],
            [
                "unified_work_runtime_tasks.tenant_id",
                "unified_work_runtime_tasks.project_id",
                "unified_work_runtime_tasks.runtime_task_id",
            ],
            ondelete="RESTRICT",
            name="fk_local_control_events_runtime_task",
        ),
        sa.ForeignKeyConstraint(["recorded_by"], ["users.id"], ondelete="RESTRICT"),
        sa.UniqueConstraint(
            "tenant_id",
            "project_id",
            "run_id",
            "sequence",
            name="uq_local_control_events_scope_run_sequence",
        ),
        sa.CheckConstraint(
            "event_type IN (" + ",".join(repr(value) for value in LOCAL_CONTROL_EVENT_TYPES) + ")",
            name="ck_local_control_events_type",
        ),
        sa.CheckConstraint("sequence >= 0", name="ck_local_control_events_sequence"),
        sa.CheckConstraint(
            "length(event_sha256) = 64",
            name="ck_local_control_events_sha256_length",
        ),
    )
    op.create_index(
        "ix_local_control_events_tenant_id",
        "local_control_events",
        ["tenant_id"],
    )
    op.create_index(
        "ix_local_control_events_project_id",
        "local_control_events",
        ["project_id"],
    )
    op.create_index(
        "ix_local_control_events_received_at",
        "local_control_events",
        ["received_at"],
    )
    op.create_index(
        "ix_local_control_events_correlation_id",
        "local_control_events",
        ["correlation_id"],
    )
    op.create_index(
        "ix_local_control_events_project_run_sequence",
        "local_control_events",
        ["project_id", "run_id", "sequence"],
    )
    op.create_index(
        "ix_local_control_events_project_task_received",
        "local_control_events",
        ["project_id", "runtime_task_id", "received_at", "id"],
    )

    op.create_table(
        "local_control_run_cursors",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", UUID(as_uuid=True), nullable=False),
        sa.Column("runtime_task_id", sa.String(length=64), nullable=False),
        sa.Column("run_id", sa.String(length=64), nullable=False),
        sa.Column("last_sequence", sa.Integer(), nullable=False),
        sa.Column("last_event_id", UUID(as_uuid=True), nullable=False),
        sa.Column("event_count", sa.Integer(), nullable=False),
        sa.Column("stream_state", sa.String(length=16), nullable=False),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "project_id"],
            ["projects.tenant_id", "projects.id"],
            ondelete="CASCADE",
            name="fk_local_control_cursors_tenant_project",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "project_id", "runtime_task_id"],
            [
                "unified_work_runtime_tasks.tenant_id",
                "unified_work_runtime_tasks.project_id",
                "unified_work_runtime_tasks.runtime_task_id",
            ],
            ondelete="RESTRICT",
            name="fk_local_control_cursors_runtime_task",
        ),
        sa.ForeignKeyConstraint(
            ["last_event_id"],
            ["local_control_events.id"],
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint(
            "tenant_id",
            "project_id",
            "run_id",
            name="uq_local_control_run_cursors_scope_run",
        ),
        sa.CheckConstraint("last_sequence >= 0", name="ck_local_control_cursors_last_sequence"),
        sa.CheckConstraint("event_count >= 1", name="ck_local_control_cursors_event_count"),
        sa.CheckConstraint(
            "event_count = last_sequence + 1",
            name="ck_local_control_cursors_contiguous_count",
        ),
        sa.CheckConstraint(
            "stream_state IN ('open','closed')",
            name="ck_local_control_cursors_stream_state",
        ),
    )
    op.create_index(
        "ix_local_control_run_cursors_tenant_id",
        "local_control_run_cursors",
        ["tenant_id"],
    )
    op.create_index(
        "ix_local_control_run_cursors_project_id",
        "local_control_run_cursors",
        ["project_id"],
    )
    op.create_index(
        "ix_local_control_cursors_project_task_updated",
        "local_control_run_cursors",
        ["project_id", "runtime_task_id", "updated_at", "id"],
    )

    op.create_table(
        "local_control_run_snapshots",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", UUID(as_uuid=True), nullable=False),
        sa.Column("runtime_task_id", sa.String(length=64), nullable=False),
        sa.Column("run_id", sa.String(length=64), nullable=False),
        sa.Column("snapshot_version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("snapshot_sequence", sa.Integer(), nullable=False),
        sa.Column("snapshot_event_id", UUID(as_uuid=True), nullable=False),
        sa.Column("event_count", sa.Integer(), nullable=False),
        sa.Column("stream_state", sa.String(length=16), nullable=False),
        sa.Column("last_event_type", sa.String(length=64), nullable=False),
        sa.Column("last_occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("snapshot_sha256", sa.String(length=64), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "project_id"],
            ["projects.tenant_id", "projects.id"],
            ondelete="CASCADE",
            name="fk_local_control_snapshots_tenant_project",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "project_id", "runtime_task_id"],
            [
                "unified_work_runtime_tasks.tenant_id",
                "unified_work_runtime_tasks.project_id",
                "unified_work_runtime_tasks.runtime_task_id",
            ],
            ondelete="RESTRICT",
            name="fk_local_control_snapshots_runtime_task",
        ),
        sa.ForeignKeyConstraint(
            ["snapshot_event_id"],
            ["local_control_events.id"],
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint(
            "tenant_id",
            "project_id",
            "run_id",
            name="uq_local_control_run_snapshots_scope_run",
        ),
        sa.CheckConstraint("snapshot_version = 1", name="ck_local_control_snapshots_version"),
        sa.CheckConstraint("snapshot_sequence >= 0", name="ck_local_control_snapshots_sequence"),
        sa.CheckConstraint("event_count >= 1", name="ck_local_control_snapshots_event_count"),
        sa.CheckConstraint(
            "event_count = snapshot_sequence + 1",
            name="ck_local_control_snapshots_contiguous_count",
        ),
        sa.CheckConstraint(
            "stream_state IN ('open','closed')",
            name="ck_local_control_snapshots_stream_state",
        ),
        sa.CheckConstraint(
            "length(snapshot_sha256) = 64",
            name="ck_local_control_snapshots_sha256_length",
        ),
    )
    op.create_index(
        "ix_local_control_run_snapshots_tenant_id",
        "local_control_run_snapshots",
        ["tenant_id"],
    )
    op.create_index(
        "ix_local_control_run_snapshots_project_id",
        "local_control_run_snapshots",
        ["project_id"],
    )
    op.create_index(
        "ix_local_control_snapshots_project_updated",
        "local_control_run_snapshots",
        ["project_id", "updated_at", "id"],
    )


def downgrade() -> None:
    op.drop_table("local_control_run_snapshots")
    op.drop_table("local_control_run_cursors")
    op.drop_table("local_control_events")
