"""Add isolated No7 task metadata, without importing existing task data."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261224_12"
down_revision: str | None = "20261202_11"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "central_tasks",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="backlog"),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column(
            "created_by", sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "project_id"],
            ["projects.tenant_id", "projects.id"],
            name="fk_central_tasks_project",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("status IN ('backlog')", name="ck_central_tasks_status"),
        sa.CheckConstraint("version >= 1", name="ck_central_tasks_version"),
    )
    op.create_index(
        "ix_central_tasks_project_created", "central_tasks", ["project_id", "created_at", "id"]
    )


def downgrade() -> None:
    op.drop_index("ix_central_tasks_project_created", table_name="central_tasks")
    op.drop_table("central_tasks")
