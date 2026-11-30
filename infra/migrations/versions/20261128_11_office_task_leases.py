"""Add fenced, expiring Office task leases.

Revision ID: 20261128_11
Revises: 20261128_10
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "20261128_11"
down_revision: str | None = "20261128_10"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint("ck_office_tasks_state", "office_tasks", type_="check")
    op.create_check_constraint(
        "ck_office_tasks_state",
        "office_tasks",
        "state IN ('queued', 'blocked', 'leased', 'cancelled')",
    )
    op.add_column(
        "office_tasks",
        sa.Column("lease_generation", sa.Integer(), server_default="0", nullable=False),
    )
    op.add_column(
        "office_tasks",
        sa.Column("leased_by_credential_id", UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "office_tasks", sa.Column("lease_expires_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.create_foreign_key(
        "fk_office_tasks_lease_credential",
        "office_tasks",
        "office_worker_credentials",
        ["leased_by_credential_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        "ix_office_tasks_project_lease_expiry",
        "office_tasks",
        ["project_id", "state", "lease_expires_at", "created_at", "id"],
    )


def downgrade() -> None:
    leased_count = (
        op.get_bind()
        .execute(sa.text("SELECT COUNT(*) FROM office_tasks WHERE state = 'leased'"))
        .scalar_one()
    )
    if leased_count:
        raise RuntimeError("refusing to remove active Office task leases")
    op.drop_index("ix_office_tasks_project_lease_expiry", table_name="office_tasks")
    op.drop_constraint("fk_office_tasks_lease_credential", "office_tasks", type_="foreignkey")
    op.drop_column("office_tasks", "lease_expires_at")
    op.drop_column("office_tasks", "leased_by_credential_id")
    op.drop_column("office_tasks", "lease_generation")
    op.drop_constraint("ck_office_tasks_state", "office_tasks", type_="check")
    op.create_check_constraint(
        "ck_office_tasks_state",
        "office_tasks",
        "state IN ('queued', 'blocked', 'cancelled')",
    )
