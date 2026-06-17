"""Refresh Token 持久化模型 — 支持令牌轮换和吊销检测。"""

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from src.data.base import Base


class RefreshTokenModel(Base):
    """Refresh Token 记录 — 存储 SHA-256 哈希后的令牌值。

    token_hash: 原始 refresh token 的 SHA-256 哈希 (不可逆, 防止数据库泄露)
    jti:        JWT ID, 与 access token 的 jti 关联用于批量吊销
    revoked:    是否已吊销 (登出/令牌轮换时标记)
    """

    __tablename__ = "refresh_tokens"
    __table_args__ = (
        sa.Index("idx_refresh_tokens_token_hash", "token_hash", unique=True),
        sa.Index("idx_refresh_tokens_jti", "jti", unique=True),
        sa.Index("idx_refresh_tokens_user_id", "user_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    jti: Mapped[str] = mapped_column(String(36), unique=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    revoked: Mapped[bool] = mapped_column(Boolean, server_default=sa.text("0"))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
