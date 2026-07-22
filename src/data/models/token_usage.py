"""TokenUsage 模型 — 每次请求的 Token 消耗记录。

多租户: TokenUsage 隶属于某个组织。
"""

from __future__ import annotations

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from src.data.base import Base


class TokenUsageModel(Base):
    __tablename__ = "token_usage"
    __table_args__ = (
        sa.Index("idx_token_usage_session", "session_id"),
        sa.Index("idx_token_usage_recorded", "recorded_at"),
        sa.Index("idx_token_usage_model", "model"),
        sa.Index("idx_token_usage_org", "org_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    org_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True,
        comment="所属组织 ID"
    )
    session_id: Mapped[str] = mapped_column(
        String, ForeignKey("sessions.id"), nullable=False
    )
    model: Mapped[str] = mapped_column(String, nullable=False)
    input_tokens: Mapped[int] = mapped_column(Integer, nullable=False, server_default=sa.text("0"))
    output_tokens: Mapped[int] = mapped_column(Integer, nullable=False, server_default=sa.text("0"))
    cache_hit_tokens: Mapped[int] = mapped_column(Integer, nullable=False, server_default=sa.text("0"))
    cache_write_tokens: Mapped[int] = mapped_column(Integer, nullable=False, server_default=sa.text("0"))
    estimated: Mapped[bool] = mapped_column(Boolean, server_default=sa.text("1"))
    cost_input: Mapped[float] = mapped_column(Float, nullable=False, server_default=sa.text("0.0"))
    cost_output: Mapped[float] = mapped_column(Float, nullable=False, server_default=sa.text("0.0"))
    cost_total: Mapped[float] = mapped_column(Float, nullable=False, server_default=sa.text("0.0"))
    recorded_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
