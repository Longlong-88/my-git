"""ToolEvent 模型 — 记录会话中的每次工具调用。

多租户: ToolEvent 隶属于某个组织。
"""

from __future__ import annotations

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from src.data.base import Base


class ToolEventModel(Base):
    __tablename__ = "tool_events"
    __table_args__ = (
        sa.Index("idx_tool_events_session", "session_id"),
        sa.Index("idx_tool_events_session_tool", "session_id", "tool_name"),
        sa.Index("idx_tool_events_org", "org_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    org_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True,
        comment="所属组织 ID"
    )
    session_id: Mapped[str] = mapped_column(
        String, ForeignKey("sessions.id"), nullable=False
    )
    tool_name: Mapped[str] = mapped_column(String, nullable=False)
    tool_input_size: Mapped[int] = mapped_column(Integer, server_default=sa.text("0"))
    tool_result_size: Mapped[int] = mapped_column(Integer, server_default=sa.text("0"))
    estimated_input_tokens: Mapped[int] = mapped_column(Integer, server_default=sa.text("0"))
    estimated_result_tokens: Mapped[int] = mapped_column(Integer, server_default=sa.text("0"))
    latency_ms: Mapped[int] = mapped_column(Integer, server_default=sa.text("0"))
    event_type: Mapped[str] = mapped_column(
        String, nullable=False, server_default=sa.text("'post'")
    )
    timestamp: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
