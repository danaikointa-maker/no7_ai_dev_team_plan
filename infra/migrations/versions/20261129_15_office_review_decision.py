"""Record one independent human review outcome on the existing approval row.

Revision ID: 20261129_15
Revises: 20261128_14
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261129_15"
down_revision: str | None = "20261128_14"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint("ck_office_approval_state", "office_approvals", type_="check")
    op.create_check_constraint(
        "ck_office_approval_state",
        "office_approvals",
        "state IN ('pending', 'queued', 'rejected', 'expired', 'cancelled', 'changes_requested')",
    )
    op.add_column("office_approvals", sa.Column("review_decision", sa.String(24)))
    op.add_column(
        "office_approvals",
        sa.Column("review_decided_by", sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT")),
    )
    op.add_column("office_approvals", sa.Column("review_decided_at", sa.DateTime(timezone=True)))
    op.create_check_constraint(
        "ck_office_approval_review_decision",
        "office_approvals",
        "review_decision IS NULL OR review_decision IN ('accepted', 'changes_requested')",
    )


def downgrade() -> None:
    changes_requested = (
        op.get_bind()
        .execute(sa.text("SELECT COUNT(*) FROM office_approvals WHERE state = 'changes_requested'"))
        .scalar_one()
    )
    if changes_requested:
        raise RuntimeError("archive changes-requested approvals before downgrade")
    count = (
        op.get_bind()
        .execute(sa.text("SELECT COUNT(*) FROM office_approvals WHERE review_decision IS NOT NULL"))
        .scalar_one()
    )
    if count:
        raise RuntimeError("archive independent review decisions before downgrade")
    op.drop_constraint("ck_office_approval_review_decision", "office_approvals", type_="check")
    op.drop_column("office_approvals", "review_decided_at")
    op.drop_column("office_approvals", "review_decided_by")
    op.drop_column("office_approvals", "review_decision")
    op.drop_constraint("ck_office_approval_state", "office_approvals", type_="check")
    op.create_check_constraint(
        "ck_office_approval_state",
        "office_approvals",
        "state IN ('pending', 'queued', 'rejected', 'expired', 'cancelled')",
    )
