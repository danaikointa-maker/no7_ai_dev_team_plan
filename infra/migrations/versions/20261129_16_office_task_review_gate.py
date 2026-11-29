"""Add the optional Office task human-review waiting state.

Revision ID: 20261129_16
Revises: 20261129_15
"""

from collections.abc import Sequence

from alembic import op

revision: str = "20261129_16"
down_revision: str | None = "20261129_15"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint("ck_office_tasks_state", "office_tasks", type_="check")
    op.create_check_constraint(
        "ck_office_tasks_state",
        "office_tasks",
        "state IN ('queued', 'blocked', 'leased', 'review', 'completed', 'cancelled', "
        "'dead_letter', 'expired')",
    )


def downgrade() -> None:
    waiting = (
        op.get_bind()
        .exec_driver_sql("SELECT COUNT(*) FROM office_tasks WHERE state = 'review'")
        .scalar_one()
    )
    if waiting:
        raise RuntimeError("resolve Office tasks awaiting human review before downgrade")
    op.drop_constraint("ck_office_tasks_state", "office_tasks", type_="check")
    op.create_check_constraint(
        "ck_office_tasks_state",
        "office_tasks",
        "state IN ('queued', 'blocked', 'leased', 'completed', 'cancelled', "
        "'dead_letter', 'expired')",
    )
