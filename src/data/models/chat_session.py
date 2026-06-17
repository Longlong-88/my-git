"""ChatSession SQLAlchemy ORM 模型。"""

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import DateTime, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from src.data.base import Base


class ChatSessionModel(Base):
    __tablename__ = "chat_sessions"
    __table_args__ = (
        sa.Index("idx_chat_sessions_created", "created_at"),
        sa.Index("idx_chat_sessions_updated", "updated_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(
        String(200), server_default=sa.text("'New Chat'")
    )
    message_count: Mapped[int] = mapped_column(Integer, server_default=sa.text("0"))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )
