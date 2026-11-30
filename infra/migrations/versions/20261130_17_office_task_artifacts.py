"""Add task-scoped immutable artifact metadata.

Revision ID: 20261130_17
Revises: 20261129_16
"""

import json
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261130_17"
down_revision: str | None = "20261129_16"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "office_tasks",
        sa.Column(
            "artifact_manifest",
            sa.JSON(),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
    )


def downgrade() -> None:
    rows = op.get_bind().exec_driver_sql("SELECT artifact_manifest FROM office_tasks").fetchall()
    for (value,) in rows:
        manifest = json.loads(value) if isinstance(value, str) else value
        if manifest:
            raise RuntimeError("resolve task artifact manifests before downgrade")
    op.drop_column("office_tasks", "artifact_manifest")
