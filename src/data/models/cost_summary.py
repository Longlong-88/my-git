"""CostSummary 模型 — 按会话聚合的费用汇总。

多租户: CostSummary 隶属于某个组织。
"""

from __future__ import annotations

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from src.data.base import Base


class CostSummaryModel(Base):
    __tablename__ = "cost_summaries"
    __table_args__ = (
        sa.Index("idx_cost_summaries_created", "created_at"),
        sa.Index("idx_cost_summaries_project", "project_name"),
        sa.Index("idx_cost_summaries_project_created", "project_name", "created_at"),
        sa.Index("idx_cost_summaries_session", "session_id"),
        sa.Index("idx_cost_summaries_org", "org_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    org_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True,
        comment="所属组织 ID"
    )
    session_id: Mapped[str] = mapped_column(
        String, ForeignKey("sessions.id"), unique=True, nullable=False
    )
    project_name: Mapped[str | None] = mapped_column(String, nullable=True)
    model: Mapped[str | None] = mapped_column(String, nullable=True)
    total_input_tokens: Mapped[int] = mapped_column(Integer, server_default=sa.text("0"))
    total_output_tokens: Mapped[int] = mapped_column(Integer, server_default=sa.text("0"))
    total_cache_hit_tokens: Mapped[int] = mapped_column(Integer, server_default=sa.text("0"))
    total_cost_rmb: Mapped[float] = mapped_column(Float, server_default=sa.text("0.0"))
    local_cost_rmb: Mapped[float] = mapped_column(Float, server_default=sa.text("0.0"))
    api_cost_rmb: Mapped[float] = mapped_column(Float, server_default=sa.text("0.0"))
    tool_calls_count: Mapped[int] = mapped_column(Integer, server_default=sa.text("0"))
    duration_minutes: Mapped[float] = mapped_column(Float, server_default=sa.text("0.0"))
    tokens_per_rmb: Mapped[float] = mapped_column(Float, server_default=sa.text("0.0"))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
