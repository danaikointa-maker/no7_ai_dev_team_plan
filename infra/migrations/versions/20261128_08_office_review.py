"""Durable read-only review lease/checkpoint fields on the approval queue.

Revision ID: 20261128_08
Revises: 20261128_07
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261128_08"
down_revision: str | None = "20261128_07"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("office_approvals") as batch:
        batch.add_column(
            sa.Column("review_state", sa.String(16), nullable=False, server_default="idle")
        )
        batch.add_column(sa.Column("review_worker_id", sa.Uuid(), nullable=True))
        batch.create_foreign_key(
            "fk_office_review_worker", "users", ["review_worker_id"], ["id"], ondelete="RESTRICT"
        )
        for name in ("review_generation", "review_attempts", "review_cursor"):
            batch.add_column(sa.Column(name, sa.Integer(), nullable=False, server_default="0"))
        batch.add_column(sa.Column("review_fence", sa.Uuid(), nullable=True))
        batch.add_column(sa.Column("review_lease_until", sa.DateTime(timezone=True)))
        batch.add_column(sa.Column("review_report", sa.JSON(), nullable=True))


def downgrade() -> None:
    if (
        op.get_bind()
        .execute(sa.text("SELECT COUNT(*) FROM office_approvals WHERE review_attempts > 0"))
        .scalar()
    ):
        raise RuntimeError("archive review records before downgrade")
    with op.batch_alter_table("office_approvals") as batch:
        batch.drop_constraint("fk_office_review_worker", type_="foreignkey")
        for name in (
            "review_report",
            "review_lease_until",
            "review_fence",
            "review_cursor",
            "review_attempts",
            "review_generation",
            "review_worker_id",
            "review_state",
        ):
            batch.drop_column(name)
