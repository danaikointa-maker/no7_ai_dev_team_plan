"""Add tenants and tenant-scoped project memberships.

Revision ID: 20261110_02
Revises: 20261110_01
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "20261110_02"
down_revision: str | None = "20261110_01"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "tenants",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), server_default="", nullable=False),
        sa.Column("created_by", UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="RESTRICT"),
    )
    op.create_index("ix_tenants_name", "tenants", ["name"])

    op.create_table(
        "tenant_memberships",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("tenant_id", UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", UUID(as_uuid=True), nullable=False),
        sa.Column("role", sa.String(length=32), server_default="member", nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("tenant_id", "user_id", name="uq_tenant_membership"),
        sa.CheckConstraint(
            "role IN ('owner', 'admin', 'member')", name="ck_tenant_membership_role"
        ),
    )
    op.create_index("ix_tenant_memberships_tenant_id", "tenant_memberships", ["tenant_id"])
    op.create_index("ix_tenant_memberships_user_id", "tenant_memberships", ["user_id"])

    op.add_column("projects", sa.Column("tenant_id", UUID(as_uuid=True), nullable=True))
    op.execute("UPDATE projects SET tenant_id = gen_random_uuid()")
    op.execute(
        """
        INSERT INTO tenants (id, name, description, created_by)
        SELECT tenant_id, 'Legacy: ' || LEFT(name, 112),
               'Automatically created during tenant isolation migration.', created_by
        FROM projects
        """
    )
    op.execute(
        """
        INSERT INTO tenant_memberships (id, tenant_id, user_id, role, is_active)
        SELECT gen_random_uuid(), tenant_id, created_by, 'owner', TRUE
        FROM projects
        """
    )
    op.execute(
        """
        INSERT INTO tenant_memberships (id, tenant_id, user_id, role, is_active)
        SELECT gen_random_uuid(), projects.tenant_id, project_memberships.user_id,
               'member', project_memberships.is_active
        FROM project_memberships
        JOIN projects ON projects.id = project_memberships.project_id
        WHERE project_memberships.user_id <> projects.created_by
        """
    )

    op.alter_column("projects", "tenant_id", nullable=False)
    op.create_unique_constraint("uq_projects_tenant_id_id", "projects", ["tenant_id", "id"])
    op.create_foreign_key(
        "fk_projects_tenant_id_tenants",
        "projects",
        "tenants",
        ["tenant_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_index("ix_projects_tenant_id", "projects", ["tenant_id"])

    op.add_column("project_memberships", sa.Column("tenant_id", UUID(as_uuid=True), nullable=True))
    op.execute(
        "UPDATE project_memberships SET tenant_id = projects.tenant_id "
        "FROM projects WHERE project_memberships.project_id = projects.id"
    )
    op.alter_column("project_memberships", "tenant_id", nullable=False)
    op.create_foreign_key(
        "fk_project_memberships_tenant_project",
        "project_memberships",
        "projects",
        ["tenant_id", "project_id"],
        ["tenant_id", "id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_project_memberships_tenant_user",
        "project_memberships",
        "tenant_memberships",
        ["tenant_id", "user_id"],
        ["tenant_id", "user_id"],
        ondelete="CASCADE",
    )
    op.create_index("ix_project_memberships_tenant_id", "project_memberships", ["tenant_id"])

    op.add_column("audit_logs", sa.Column("tenant_id", UUID(as_uuid=True), nullable=True))
    op.create_foreign_key(
        "fk_audit_logs_tenant_id_tenants",
        "audit_logs",
        "tenants",
        ["tenant_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_audit_logs_tenant_id", "audit_logs", ["tenant_id"])
    op.execute(
        "UPDATE audit_logs SET tenant_id = projects.tenant_id "
        "FROM projects WHERE audit_logs.project_id = projects.id"
    )


def downgrade() -> None:
    op.drop_index("ix_audit_logs_tenant_id", table_name="audit_logs")
    op.drop_constraint("fk_audit_logs_tenant_id_tenants", "audit_logs", type_="foreignkey")
    op.drop_column("audit_logs", "tenant_id")
    op.drop_constraint("fk_projects_tenant_id_tenants", "projects", type_="foreignkey")
    op.drop_index("ix_project_memberships_tenant_id", table_name="project_memberships")
    op.drop_constraint(
        "fk_project_memberships_tenant_user", "project_memberships", type_="foreignkey"
    )
    op.drop_constraint(
        "fk_project_memberships_tenant_project", "project_memberships", type_="foreignkey"
    )
    op.drop_column("project_memberships", "tenant_id")
    op.drop_index("ix_projects_tenant_id", table_name="projects")
    op.drop_constraint("fk_projects_tenant_id_tenants", "projects", type_="foreignkey")
    op.drop_constraint("uq_projects_tenant_id_id", "projects", type_="unique")
    op.drop_column("projects", "tenant_id")
    op.drop_index("ix_tenant_memberships_user_id", table_name="tenant_memberships")
    op.drop_index("ix_tenant_memberships_tenant_id", table_name="tenant_memberships")
    op.drop_table("tenant_memberships")
    op.drop_index("ix_tenants_name", table_name="tenants")
    op.drop_table("tenants")
