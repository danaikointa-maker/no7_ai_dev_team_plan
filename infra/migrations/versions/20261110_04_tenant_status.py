"""Add a lifecycle status to tenants.

Revision ID: 20261110_04
Revises: 20261110_03
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261110_04"
down_revision: str | None = "20261110_03"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "tenants",
        sa.Column("status", sa.String(32), nullable=False, server_default="active"),
    )
    op.create_check_constraint(
        "ck_tenants_status", "tenants", "status IN ('active', 'suspended')"
    )


def downgrade() -> None:
    op.drop_constraint("ck_tenants_status", "tenants", type_="check")
    op.drop_column("tenants", "status")
