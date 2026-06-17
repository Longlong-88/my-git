"""OptimizationLog 模型 — 规则检测和操作记录。"""

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from src.data.base import Base


class OptimizationLogModel(Base):
    __tablename__ = "optimization_log"
    __table_args__ = (
        sa.Index("idx_optimization_log_session", "session_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    rule_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("optimization_rules.id"), nullable=True
    )
    session_id: Mapped[str | None] = mapped_column(
        String, ForeignKey("sessions.id"), nullable=True
    )
    detected_pattern: Mapped[str | None] = mapped_column(String, nullable=True)
    affected_tokens: Mapped[int] = mapped_column(Integer, server_default=sa.text("0"))
    potential_savings_rmb: Mapped[float] = mapped_column(Float, server_default=sa.text("0.0"))
    was_applied: Mapped[bool] = mapped_column(Boolean, server_default=sa.text("0"))
    applied_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
