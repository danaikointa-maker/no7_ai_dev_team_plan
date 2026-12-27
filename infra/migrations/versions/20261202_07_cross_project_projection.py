"""Add signed Kanbo cross-project links, event log, and read-only projections.

Revision ID: 20261202_07
Revises: 20261110_06

This migration only adds storage for a display-safe projection boundary. It does
not create workers, execution batches, source mounts, shell access, GitHub
credentials, or deployment capability.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "20261202_07"
down_revision: str | None = "20261110_06"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None

EVENT_TYPES = (
    "kanbo.project.created",
    "kanbo.project.mapped",
    "kanbo.task.created",
    "kanbo.task.assigned",
    "kanbo.task.status_changed",
    "kanbo.local_source.plan_approved",
)


def upgrade() -> None:
    op.create_table(
        "kanbo_project_links",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", UUID(as_uuid=True), nullable=False),
        sa.Column("platform_workspace_id", sa.String(length=128), nullable=False),
        sa.Column("platform_project_id", sa.String(length=128), nullable=False),
        sa.Column("enabled", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("created_by", UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "project_id"],
            ["projects.tenant_id", "projects.id"],
            ondelete="CASCADE",
            name="fk_kanbo_project_links_tenant_project",
        ),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="RESTRICT"),
        sa.UniqueConstraint(
            "platform_workspace_id",
            "platform_project_id",
            name="uq_kanbo_project_links_platform_project",
        ),
        sa.UniqueConstraint("project_id", name="uq_kanbo_project_links_project"),
    )
    op.create_index("ix_kanbo_project_links_tenant_id", "kanbo_project_links", ["tenant_id"])
    op.create_index("ix_kanbo_project_links_project_id", "kanbo_project_links", ["project_id"])

    op.create_table(
        "cross_project_events",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("link_id", UUID(as_uuid=True), nullable=False),
        sa.Column("event_type", sa.String(length=80), nullable=False),
        sa.Column("platform_task_id", sa.String(length=128), nullable=True),
        sa.Column("correlation_id", UUID(as_uuid=True), nullable=False),
        sa.Column("run_id", sa.String(length=128), nullable=True),
        sa.Column("sequence", sa.Integer(), nullable=True),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "received_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("signature_key_id", sa.String(length=128), nullable=False),
        sa.ForeignKeyConstraint(["link_id"], ["kanbo_project_links.id"], ondelete="CASCADE"),
        sa.CheckConstraint(
            "event_type IN (" + ",".join(repr(value) for value in EVENT_TYPES) + ")",
            name="ck_cross_project_events_type",
        ),
        sa.CheckConstraint(
            "sequence IS NULL OR sequence >= 0", name="ck_cross_project_events_sequence"
        ),
    )
    op.create_index("ix_cross_project_events_link_id", "cross_project_events", ["link_id"])
    op.create_index(
        "ix_cross_project_events_correlation_id", "cross_project_events", ["correlation_id"]
    )
    op.create_index(
        "ix_cross_project_events_link_received",
        "cross_project_events",
        ["link_id", "received_at", "id"],
    )
    op.create_index(
        "ix_cross_project_events_link_occurred",
        "cross_project_events",
        ["link_id", "occurred_at", "id"],
    )

    op.create_table(
        "cross_project_run_cursors",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("link_id", UUID(as_uuid=True), nullable=False),
        sa.Column("run_id", sa.String(length=128), nullable=False),
        sa.Column("last_sequence", sa.Integer(), nullable=False),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["link_id"], ["kanbo_project_links.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("link_id", "run_id", name="uq_cross_project_run_cursor"),
        sa.CheckConstraint("last_sequence >= 0", name="ck_cross_project_run_cursor_sequence"),
    )
    op.create_index(
        "ix_cross_project_run_cursors_link_id", "cross_project_run_cursors", ["link_id"]
    )

    op.create_table(
        "kanbo_project_projections",
        sa.Column("link_id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("last_event_id", UUID(as_uuid=True), nullable=True),
        sa.Column("last_event_type", sa.String(length=80), nullable=True),
        sa.Column("last_occurred_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_received_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["link_id"], ["kanbo_project_links.id"], ondelete="CASCADE"),
    )

    op.create_table(
        "kanbo_task_projections",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("link_id", UUID(as_uuid=True), nullable=False),
        sa.Column("platform_task_id", sa.String(length=128), nullable=False),
        sa.Column("key", sa.String(length=64), nullable=False),
        sa.Column("column", sa.String(length=32), nullable=False),
        sa.Column("priority", sa.String(length=32), nullable=True),
        sa.Column("points", sa.Integer(), nullable=True),
        sa.Column("assignee_ids", sa.JSON(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_event_id", UUID(as_uuid=True), nullable=False),
        sa.ForeignKeyConstraint(["link_id"], ["kanbo_project_links.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("link_id", "platform_task_id", name="uq_kanbo_task_projection"),
        sa.CheckConstraint(
            "\"column\" IN ('backlog','progress','review','done')",
            name="ck_kanbo_task_projection_column",
        ),
        sa.CheckConstraint(
            "priority IS NULL OR priority IN ('high','urgent')",
            name="ck_kanbo_task_projection_priority",
        ),
        sa.CheckConstraint(
            "points IS NULL OR (points >= 0 AND points <= 100)",
            name="ck_kanbo_task_projection_points",
        ),
    )
    op.create_index("ix_kanbo_task_projections_link_id", "kanbo_task_projections", ["link_id"])
    op.create_index(
        "ix_kanbo_task_projection_link_updated",
        "kanbo_task_projections",
        ["link_id", "updated_at", "id"],
    )


def downgrade() -> None:
    op.drop_table("kanbo_task_projections")
    op.drop_table("kanbo_project_projections")
    op.drop_table("cross_project_run_cursors")
    op.drop_table("cross_project_events")
    op.drop_table("kanbo_project_links")
