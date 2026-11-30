"""Cap Office task lease attempts and record terminal dead letters.

Revision ID: 20261128_13
Revises: 20261128_12
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261128_13"
down_revision: str | None = "20261128_12"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "office_tasks",
        sa.Column("attempt_count", sa.Integer(), server_default="0", nullable=False),
    )
    # Older task rows have no attempt counter. The fence is a conservative upper bound:
    # it can end an old task early after releases, but can never grant extra retries.
    op.execute(
        sa.text(
            """
            UPDATE office_tasks
            SET attempt_count = LEAST(
                GREATEST(lease_generation, CASE WHEN state = 'leased' THEN 1 ELSE 0 END),
                COALESCE(NULLIF(task_contract #>> '{limits,max_attempts}', '')::integer, 1)
            )
            WHERE lease_generation > 0 OR state = 'leased'
            """
        )
    )
    op.create_check_constraint(
        "ck_office_tasks_attempt_count", "office_tasks", "attempt_count >= 0"
    )
    op.drop_constraint("ck_office_tasks_state", "office_tasks", type_="check")
    op.create_check_constraint(
        "ck_office_tasks_state",
        "office_tasks",
        "state IN ('queued', 'blocked', 'leased', 'completed', 'cancelled', 'dead_letter')",
    )


def downgrade() -> None:
    attempts = (
        op.get_bind()
        .execute(sa.text("SELECT COUNT(*) FROM office_tasks WHERE attempt_count > 0"))
        .scalar_one()
    )
    dead_letters = (
        op.get_bind()
        .execute(sa.text("SELECT COUNT(*) FROM office_tasks WHERE state = 'dead_letter'"))
        .scalar_one()
    )
    if attempts or dead_letters:
        raise RuntimeError("refusing to remove Office task attempt/dead-letter history")
    op.drop_constraint("ck_office_tasks_state", "office_tasks", type_="check")
    op.create_check_constraint(
        "ck_office_tasks_state",
        "office_tasks",
        "state IN ('queued', 'blocked', 'leased', 'completed', 'cancelled')",
    )
    op.drop_constraint("ck_office_tasks_attempt_count", "office_tasks", type_="check")
    op.drop_column("office_tasks", "attempt_count")
