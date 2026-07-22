"""DailyAggregate 模型 — 每日费用和 Token 指标汇总。

多租户: DailyAggregate 使用 (date + org_id) 复合主键，
确保每个组织每天有一条独立记录。
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy import Date, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from src.data.base import Base


class DailyAggregateModel(Base):
    __tablename__ = "daily_aggregates"

    __table_args__ = (
        sa.PrimaryKeyConstraint("date", "org_id", name="pk_daily_aggregates"),
        sa.Index("idx_daily_aggregates_model", "dominant_model"),
        sa.Index("idx_daily_aggregates_org", "org_id"),
    )

    date: Mapped[str] = mapped_column(Date, nullable=False)
    org_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True,
        comment="所属组织 ID"
    )
    total_sessions: Mapped[int] = mapped_column(Integer, server_default=sa.text("0"))
    total_input_tokens: Mapped[int] = mapped_column(Integer, server_default=sa.text("0"))
    total_output_tokens: Mapped[int] = mapped_column(Integer, server_default=sa.text("0"))
    total_cost_rmb: Mapped[float] = mapped_column(Float, server_default=sa.text("0.0"))
    api_cost_rmb: Mapped[float] = mapped_column(Float, server_default=sa.text("0.0"))
    local_cost_rmb: Mapped[float] = mapped_column(Float, server_default=sa.text("0.0"))
    dominant_model: Mapped[str | None] = mapped_column(String, nullable=True)
    optimization_savings_rmb: Mapped[float] = mapped_column(Float, server_default=sa.text("0.0"))
    avg_tokens_per_session: Mapped[int] = mapped_column(Integer, server_default=sa.text("0"))
