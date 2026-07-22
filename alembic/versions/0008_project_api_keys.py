"""Phase 4: 项目 API Key — 数据采集认证凭证

Revision ID: 0008_project_api_keys
Revises: 0007_pattern_i18n
Create Date: 2026-07-21

此迁移新增:
    - project_api_keys: 项目级 API Key 表 (用于 SDK/Agent 数据上报认证)
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0008_project_api_keys"
down_revision: str | tuple[str, ...] = "0007_pattern_i18n"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "project_api_keys",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("project_id", sa.Integer(), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, comment="关联项目 ID"),
        sa.Column("name", sa.String(200), nullable=False, server_default=sa.text("'default'"), comment="Key 名称 (便于识别)"),
        sa.Column("key_prefix", sa.String(20), nullable=False, comment="Key 前缀 (cc_pk_xxxx)"),
        sa.Column("key_hash", sa.String(128), nullable=False, comment="Key 的 HMAC-SHA256 哈希"),
        sa.Column("permission", sa.String(20), nullable=False, server_default=sa.text("'write'"), comment="权限: write (只写) 或 read_write (读写)"),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("1"), comment="是否启用"),
        sa.Column("last_used_at", sa.DateTime(), nullable=True, comment="最近使用时间"),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Index("idx_pak_key_hash", "key_hash", unique=True),
        sa.Index("idx_pak_project_active", "project_id", "is_active"),
    )


def downgrade() -> None:
    op.drop_table("project_api_keys")
