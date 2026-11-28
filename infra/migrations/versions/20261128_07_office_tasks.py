"""Add the non-executing, project-scoped Office task backlog.

Revision ID: 20261128_07
Revises: 20261110_06
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "20261128_07"
down_revision: str | None = "20261110_06"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "office_tasks",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", UUID(as_uuid=True), nullable=False),
        sa.Column("requester_id", UUID(as_uuid=True), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("request_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("task_type", sa.String(length=32), nullable=False),
        sa.Column("state", sa.String(length=32), nullable=False),
        sa.Column("task_contract", sa.JSON(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("tenant_id", "project_id", "id", name="uq_office_tasks_scope_id"),
        sa.UniqueConstraint(
            "tenant_id",
            "project_id",
            "requester_id",
            "idempotency_key",
            name="uq_office_tasks_idempotency",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "project_id"],
            ["projects.tenant_id", "projects.id"],
            ondelete="CASCADE",
            name="fk_office_tasks_tenant_project",
        ),
        sa.ForeignKeyConstraint(
            ["requester_id"], ["users.id"], ondelete="RESTRICT", name="fk_office_tasks_requester"
        ),
        sa.CheckConstraint(
            "task_type IN ('software', 'quality_review', 'documentation', 'creative_video')",
            name="ck_office_tasks_type",
        ),
        sa.CheckConstraint(
            "state IN ('queued', 'blocked', 'cancelled')", name="ck_office_tasks_state"
        ),
    )
    op.create_index(
        "ix_office_tasks_project_state_created",
        "office_tasks",
        ["project_id", "state", "created_at", "id"],
    )


def downgrade() -> None:
    bind = op.get_bind()
    task_count = bind.execute(sa.text("SELECT COUNT(*) FROM office_tasks")).scalar_one()
    if task_count:
        raise RuntimeError(
            "refusing to remove non-empty office task backlog; "
            "archive task and audit evidence first"
        )
    op.drop_index("ix_office_tasks_project_state_created", table_name="office_tasks")
    op.drop_table("office_tasks")
