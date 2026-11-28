"""Add short-lived, project-scoped Office worker identities.

Revision ID: 20261128_10
Revises: 20261128_09
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "20261128_10"
down_revision: str | None = "20261128_09"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "office_worker_credentials",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", UUID(as_uuid=True), nullable=False),
        sa.Column("created_by", UUID(as_uuid=True), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("token_hash", name="uq_office_worker_credentials_hash"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "project_id"],
            ["projects.tenant_id", "projects.id"],
            ondelete="CASCADE",
            name="fk_office_worker_credentials_project",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            ondelete="RESTRICT",
            name="fk_office_worker_credentials_created_by",
        ),
    )
    op.create_index(
        "ix_office_worker_credentials_project_expiry",
        "office_worker_credentials",
        ["project_id", "expires_at", "revoked_at"],
    )


def downgrade() -> None:
    count = (
        op.get_bind()
        .execute(sa.text("SELECT COUNT(*) FROM office_worker_credentials"))
        .scalar_one()
    )
    if count:
        raise RuntimeError(
            "refusing to remove Office worker credential history; retain revocation/audit evidence"
        )
    op.drop_index(
        "ix_office_worker_credentials_project_expiry", table_name="office_worker_credentials"
    )
    op.drop_table("office_worker_credentials")
