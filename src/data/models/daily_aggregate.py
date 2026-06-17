"""DailyAggregate 模型 — 每日费用和 Token 指标汇总。"""

import sqlalchemy as sa
from sqlalchemy import Date, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from src.data.base import Base


class DailyAggregateModel(Base):
    __tablename__ = "daily_aggregates"

    __table_args__ = (
        sa.Index("idx_daily_aggregates_model", "dominant_model"),
    )

    date: Mapped[str] = mapped_column(Date, primary_key=True)
    total_sessions: Mapped[int] = mapped_column(Integer, server_default=sa.text("0"))
    total_input_tokens: Mapped[int] = mapped_column(Integer, server_default=sa.text("0"))
    total_output_tokens: Mapped[int] = mapped_column(Integer, server_default=sa.text("0"))
    total_cost_rmb: Mapped[float] = mapped_column(Float, server_default=sa.text("0.0"))
    api_cost_rmb: Mapped[float] = mapped_column(Float, server_default=sa.text("0.0"))
    local_cost_rmb: Mapped[float] = mapped_column(Float, server_default=sa.text("0.0"))
    dominant_model: Mapped[str | None] = mapped_column(String, nullable=True)
    optimization_savings_rmb: Mapped[float] = mapped_column(Float, server_default=sa.text("0.0"))
    avg_tokens_per_session: Mapped[int] = mapped_column(Integer, server_default=sa.text("0"))
