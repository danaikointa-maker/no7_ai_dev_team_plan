"""Add composite indexes for scoped audit readouts.

Revision ID: 20261110_03
Revises: 20261110_02
"""

from collections.abc import Sequence

from alembic import op

revision: str = "20261110_03"
down_revision: str | None = "20261110_02"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.create_index(
        "ix_audit_logs_tenant_created",
        "audit_logs",
        ["tenant_id", "created_at", "id"],
    )
    op.create_index(
        "ix_audit_logs_project_created",
        "audit_logs",
        ["project_id", "created_at", "id"],
    )


def downgrade() -> None:
    op.drop_index("ix_audit_logs_project_created", table_name="audit_logs")
    op.drop_index("ix_audit_logs_tenant_created", table_name="audit_logs")
