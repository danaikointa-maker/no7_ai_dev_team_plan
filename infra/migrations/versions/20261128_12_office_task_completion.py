"""Add fenced Office task completion and normalized dependency edges.

Revision ID: 20261128_12
Revises: 20261128_11
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "20261128_12"
down_revision: str | None = "20261128_11"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint("ck_office_tasks_state", "office_tasks", type_="check")
    op.create_check_constraint(
        "ck_office_tasks_state",
        "office_tasks",
        "state IN ('queued', 'blocked', 'leased', 'completed', 'cancelled')",
    )
    op.add_column("office_tasks", sa.Column("completed_at", sa.DateTime(timezone=True)))
    op.create_table(
        "office_task_dependencies",
        sa.Column("tenant_id", UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", UUID(as_uuid=True), nullable=False),
        sa.Column("task_id", UUID(as_uuid=True), nullable=False),
        sa.Column("depends_on_id", UUID(as_uuid=True), nullable=False),
        sa.PrimaryKeyConstraint(
            "tenant_id",
            "project_id",
            "task_id",
            "depends_on_id",
            name="pk_office_task_dependencies",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "project_id", "task_id"],
            ["office_tasks.tenant_id", "office_tasks.project_id", "office_tasks.id"],
            ondelete="CASCADE",
            name="fk_office_task_dependencies_task",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "project_id", "depends_on_id"],
            ["office_tasks.tenant_id", "office_tasks.project_id", "office_tasks.id"],
            ondelete="CASCADE",
            name="fk_office_task_dependencies_parent",
        ),
        sa.CheckConstraint("task_id <> depends_on_id", name="ck_office_task_dependencies_not_self"),
    )
    op.create_index(
        "ix_office_task_dependencies_parent",
        "office_task_dependencies",
        ["tenant_id", "project_id", "depends_on_id", "task_id"],
    )
    op.execute(
        sa.text(
            """
            INSERT INTO office_task_dependencies (tenant_id, project_id, task_id, depends_on_id)
            SELECT task.tenant_id, task.project_id, task.id, dependency.value::uuid
            FROM office_tasks AS task
            CROSS JOIN LATERAL json_array_elements_text(
                COALESCE(task.task_contract -> 'depends_on', '[]'::json)
            ) AS dependency(value)
            ON CONFLICT DO NOTHING
            """
        )
    )


def downgrade() -> None:
    dependency_count = (
        op.get_bind().execute(sa.text("SELECT COUNT(*) FROM office_task_dependencies")).scalar_one()
    )
    completed_count = (
        op.get_bind()
        .execute(
            sa.text(
                "SELECT COUNT(*) FROM office_tasks WHERE state = 'completed' OR completed_at IS NOT NULL"
            )
        )
        .scalar_one()
    )
    if dependency_count or completed_count:
        raise RuntimeError(
            "refusing to remove Office task completion/dependency history; archive evidence first"
        )
    op.drop_index("ix_office_task_dependencies_parent", table_name="office_task_dependencies")
    op.drop_table("office_task_dependencies")
    op.drop_column("office_tasks", "completed_at")
    op.drop_constraint("ck_office_tasks_state", "office_tasks", type_="check")
    op.create_check_constraint(
        "ck_office_tasks_state",
        "office_tasks",
        "state IN ('queued', 'blocked', 'leased', 'cancelled')",
    )
