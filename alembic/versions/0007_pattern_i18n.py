"""add pattern_key + pattern_params to optimization_log

Revision ID: 0007_pattern_i18n
Revises: 0006_subscription_and_license
Create Date: 2026-06-30

Adds pattern_key (VARCHAR 64) and pattern_params (TEXT/JSON) columns
to optimization_log so the frontend can render localized pattern descriptions.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0007_pattern_i18n"
down_revision: str | tuple[str, ...] = ("0006_subscription_and_license",)
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("optimization_log",
                  sa.Column("pattern_key", sa.String(64), nullable=True))
    op.add_column("optimization_log",
                  sa.Column("pattern_params", sa.String(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("optimization_log") as batch_op:
        batch_op.drop_column("pattern_params")
        batch_op.drop_column("pattern_key")
