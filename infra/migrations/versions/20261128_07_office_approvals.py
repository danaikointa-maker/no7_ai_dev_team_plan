"""Durable Office human approval inbox and queued intents.

Revision ID: 20261128_07
Revises: 20261110_06
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261128_07"
down_revision: str | None = "20261110_06"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "office_approvals",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column(
            "requested_by",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("decided_by", sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT")),
        sa.Column("idempotency_key", sa.Uuid(), nullable=False),
        sa.Column("manifest", sa.JSON(), nullable=False),
        sa.Column("fingerprint", sa.String(64), nullable=False),
        sa.Column("state", sa.String(16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("decided_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint(
            "project_id", "requested_by", "idempotency_key", name="uq_office_approval_request"
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "project_id"],
            ["projects.tenant_id", "projects.id"],
            ondelete="RESTRICT",
            name="fk_office_approval_project",
        ),
        sa.CheckConstraint(
            "state IN ('pending', 'queued', 'rejected', 'expired', 'cancelled')",
            name="ck_office_approval_state",
        ),
    )
    op.create_index(
        "ix_office_approval_queue", "office_approvals", ["project_id", "state", "created_at"]
    )


def downgrade() -> None:
    # Never discard approvals/audit evidence during an automatic rollback.
    if op.get_bind().execute(sa.text("SELECT COUNT(*) FROM office_approvals")).scalar():
        raise RuntimeError("archive approval records before downgrade")
    op.drop_index("ix_office_approval_queue", table_name="office_approvals")
    op.drop_table("office_approvals")
