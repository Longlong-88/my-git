"""Token 黑名单模型 — 登出/吊销的 Access Token JTI 存储。"""

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import DateTime, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from src.data.base import Base


class TokenBlacklistModel(Base):
    """Access Token 黑名单 — 记录已登出的 JWT JTI。

    每条记录在 expires_at 后可由定时任务清理。
    热路径通过内存 LRU 缓存优化, 减少 DB 查询。
    """

    __tablename__ = "token_blacklist"
    __table_args__ = (
        sa.Index("idx_token_blacklist_jti", "jti", unique=True),
        sa.Index("idx_token_blacklist_expires_at", "expires_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    jti: Mapped[str] = mapped_column(String(36), unique=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
