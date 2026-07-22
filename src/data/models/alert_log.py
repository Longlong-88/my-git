"""AlertLog 模型 — 预算阈值告警历史。

多租户: AlertLog 隶属于某个组织。
"""

from __future__ import annotations

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from src.data.base import Base


class AlertLogModel(Base):
    __tablename__ = "alert_log"
    __table_args__ = (
        sa.Index("idx_alert_log_budget", "budget_id"),
        sa.Index("idx_alert_log_triggered", "triggered_at"),
        sa.Index("idx_alert_log_org", "org_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    org_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True,
        comment="所属组织 ID"
    )
    budget_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("budgets.id"), nullable=True
    )
    budget_name: Mapped[str] = mapped_column(String, nullable=False)
    alert_level: Mapped[str] = mapped_column(String, nullable=False)
    alert_title: Mapped[str] = mapped_column(String, nullable=False)
    alert_message: Mapped[str] = mapped_column(String, nullable=False)
    channels_used: Mapped[str] = mapped_column(String, nullable=False)
    current_spend: Mapped[float] = mapped_column(Float, server_default=sa.text("0.0"))
    monthly_limit: Mapped[float] = mapped_column(Float, server_default=sa.text("0.0"))
    spend_pct: Mapped[float] = mapped_column(Float, server_default=sa.text("0.0"))
    triggered_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
