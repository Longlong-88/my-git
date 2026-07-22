"""ChatSession SQLAlchemy ORM 模型。

多租户: ChatSession 隶属于某个组织。
"""

from __future__ import annotations

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from src.data.base import Base


class ChatSessionModel(Base):
    __tablename__ = "chat_sessions"
    __table_args__ = (
        sa.Index("idx_chat_sessions_created", "created_at"),
        sa.Index("idx_chat_sessions_updated", "updated_at"),
        sa.Index("idx_chat_sessions_org", "org_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    org_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True,
        comment="所属组织 ID"
    )
    title: Mapped[str] = mapped_column(
        String(200), server_default=sa.text("'New Chat'")
    )
    message_count: Mapped[int] = mapped_column(Integer, server_default=sa.text("0"))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )
