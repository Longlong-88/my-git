"""添加审计日志表 — audit_logs

记录安全敏感操作（登录/配置修改/权限变更/数据删除等）。

Revision ID: 0004
Revises: 0003 (RBAC org tables)
Create Date: 2026-06-04
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: Union[str, Sequence[str], None] = "0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("username", sa.String(128), nullable=True),
        sa.Column("action", sa.String(64), nullable=False),
        sa.Column("resource", sa.String(128), nullable=True),
        sa.Column("resource_id", sa.String(64), nullable=True),
        sa.Column("detail", sa.Text(), nullable=True),
        sa.Column("ip_address", sa.String(45), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.func.now(),
            nullable=True,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_audit_log_created", "audit_logs", ["created_at"])
    op.create_index("idx_audit_log_user", "audit_logs", ["user_id"])
    op.create_index("idx_audit_log_action", "audit_logs", ["action"])


def downgrade() -> None:
    op.drop_index("idx_audit_log_action", table_name="audit_logs")
    op.drop_index("idx_audit_log_user", table_name="audit_logs")
    op.drop_index("idx_audit_log_created", table_name="audit_logs")
    op.drop_table("audit_logs")
