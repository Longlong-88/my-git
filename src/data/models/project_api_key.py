"""项目 API Key 模型 — 用于数据采集的认证凭证。

每个项目可以有多个 API Key，支持读写/只写权限控制。
Secret Key 使用 JWT HMAC 签名存储前缀 + 哈希值。
"""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
from datetime import UTC, datetime

import sqlalchemy as sa
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from src.data.base import Base

# Key 前缀，用于视觉识别 (类似 sk- / cc_pk_)
KEY_PREFIX = "cc_pk_"
# Secret Key 字节长度 (前缀之后)
SECRET_KEY_BYTES = 32
# 前缀哈希用盐 (从环境变量读取, 回退到随机值)
_SALT = os.environ.get("COST_CONTROL_KEY_SALT", secrets.token_hex(16))


def generate_api_key() -> tuple[str, str, str]:
    """生成新的 API Key 三元组。

    Returns:
        (full_key, key_prefix, key_hash)
        - full_key: 完整 Key，仅返回给用户一次 (如 cc_pk_a1b2c3...)
        - key_prefix: 前缀 8 字符，用于列表展示 (如 cc_pk_a1b2)
        - key_hash: 存储在数据库中的 HMAC-SHA256 哈希
    """
    raw = secrets.token_hex(SECRET_KEY_BYTES)
    full_key = f"{KEY_PREFIX}{raw}"
    key_prefix = full_key[:12]  # 前 12 个字符
    key_hash = _hash_key(full_key)
    return full_key, key_prefix, key_hash


def verify_api_key(plain_key: str, stored_hash: str) -> bool:
    """验证明文 Key 是否匹配存储的哈希值 (恒定时间比较)。"""
    return hmac.compare_digest(_hash_key(plain_key), stored_hash)


def _hash_key(key: str) -> str:
    """对 Key 进行 HMAC-SHA256 哈希 (加盐)。"""
    return hashlib.sha256(f"{key}:{_SALT}".encode()).hexdigest()


class ProjectApiKeyModel(Base):
    """项目 API Key — 用于 SDK/Agent 数据上报认证。

    Key 格式: cc_pk_<64 hex chars>
    示例: cc_pk_a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6
    """

    __tablename__ = "project_api_keys"
    __table_args__ = (
        sa.Index("idx_pak_key_hash", "key_hash", unique=True),
        sa.Index("idx_pak_project_active", "project_id", "is_active"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False,
        comment="关联项目 ID",
    )
    name: Mapped[str] = mapped_column(
        String(200), nullable=False, server_default=sa.text("'default'"),
        comment="Key 名称 (便于识别)",
    )
    key_prefix: Mapped[str] = mapped_column(
        String(20), nullable=False, comment="Key 前缀 (cc_pk_xxxx)"
    )
    key_hash: Mapped[str] = mapped_column(
        String(128), nullable=False, unique=True, comment="Key 的 HMAC-SHA256 哈希"
    )
    permission: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=sa.text("'write'"),
        comment="权限: write (只写) 或 read_write (读写)"
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, server_default=sa.text("1"), comment="是否启用"
    )
    last_used_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True, comment="最近使用时间"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
