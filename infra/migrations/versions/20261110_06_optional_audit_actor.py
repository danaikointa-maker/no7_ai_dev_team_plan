"""Allow account-level audit rows written without a signed-in actor.

Revision ID: 20261110_06
Revises: 20261110_05

Account and platform events (provisioning, deactivation) are written by the operator CLI, which has
no authenticated user. The foreign key to `users` stays in place, so an attributed row still has to
reference a real account. Downgrade therefore fails if null actors already exist; that is preferable
to silently deleting or inventing an actor for genuine audit history.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261110_06"
down_revision: str | None = "20261110_05"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column("audit_logs", "actor_user_id", existing_type=sa.Uuid(), nullable=True)


def downgrade() -> None:
    op.alter_column("audit_logs", "actor_user_id", existing_type=sa.Uuid(), nullable=False)
