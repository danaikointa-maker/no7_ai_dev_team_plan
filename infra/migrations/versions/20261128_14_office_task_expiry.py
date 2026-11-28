"""Record tasks that pass their declared expiry without being completed.

Revision ID: 20261128_14
Revises: 20261128_13
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261128_14"
down_revision: str | None = "20261128_13"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint("ck_office_tasks_state", "office_tasks", type_="check")
    op.create_check_constraint(
        "ck_office_tasks_state",
        "office_tasks",
        "state IN ('queued', 'blocked', 'leased', 'completed', 'cancelled', "
        "'dead_letter', 'expired')",
    )


def downgrade() -> None:
    expired = (
        op.get_bind()
        .execute(sa.text("SELECT COUNT(*) FROM office_tasks WHERE state = 'expired'"))
        .scalar_one()
    )
    if expired:
        raise RuntimeError("refusing to remove Office task expiry history")
    op.drop_constraint("ck_office_tasks_state", "office_tasks", type_="check")
    op.create_check_constraint(
        "ck_office_tasks_state",
        "office_tasks",
        "state IN ('queued', 'blocked', 'leased', 'completed', 'cancelled', 'dead_letter')",
    )
