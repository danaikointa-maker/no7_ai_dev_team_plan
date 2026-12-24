"""Add the immutable tenant/project-scoped unified-work metadata registry.

Revision ID: 20261202_08
Revises: 20261202_07

The table stores only validated metadata documents for intake, plan, evidence,
and QC decision records. It does not add a worker, queue, source/artifact
storage, shell execution, Kanbo transport, GitHub action, deployment, release,
or external delivery capability.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "20261202_08"
down_revision: str | None = "20261202_07"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None

CONTRACT_TYPES = ("intake", "plan", "evidence", "qc_decision")


def upgrade() -> None:
    op.create_table(
        "unified_work_records",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", UUID(as_uuid=True), nullable=False),
        sa.Column("contract_type", sa.String(length=32), nullable=False),
        sa.Column("record_key", sa.String(length=64), nullable=False),
        sa.Column("work_item_id", sa.String(length=64), nullable=False),
        sa.Column("plan_id", sa.String(length=64), nullable=True),
        sa.Column("work_package_id", sa.String(length=64), nullable=True),
        sa.Column("document_sha256", sa.String(length=64), nullable=False),
        sa.Column("document", sa.JSON(), nullable=False),
        sa.Column("recorded_by", UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "project_id"],
            ["projects.tenant_id", "projects.id"],
            ondelete="CASCADE",
            name="fk_unified_work_records_tenant_project",
        ),
        sa.ForeignKeyConstraint(["recorded_by"], ["users.id"], ondelete="RESTRICT"),
        sa.UniqueConstraint(
            "tenant_id",
            "project_id",
            "contract_type",
            "record_key",
            name="uq_unified_work_records_scope_type_key",
        ),
        sa.CheckConstraint(
            "contract_type IN (" + ",".join(repr(value) for value in CONTRACT_TYPES) + ")",
            name="ck_unified_work_records_contract_type",
        ),
        sa.CheckConstraint(
            "length(document_sha256) = 64",
            name="ck_unified_work_records_document_sha256_length",
        ),
    )
    op.create_index("ix_unified_work_records_tenant_id", "unified_work_records", ["tenant_id"])
    op.create_index("ix_unified_work_records_project_id", "unified_work_records", ["project_id"])
    op.create_index(
        "ix_unified_work_records_project_created",
        "unified_work_records",
        ["project_id", "created_at", "id"],
    )
    op.create_index(
        "ix_unified_work_records_project_work_item",
        "unified_work_records",
        ["project_id", "work_item_id", "created_at", "id"],
    )


def downgrade() -> None:
    op.drop_table("unified_work_records")
