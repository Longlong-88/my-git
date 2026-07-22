"""Budget 模型 — 带告警阈值的支出限制。

多租户: Budget 隶属于某个组织。
"""

from __future__ import annotations

from datetime import date, datetime

import sqlalchemy as sa
from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from src.data.base import Base


class BudgetModel(Base):
    __tablename__ = "budgets"
    __table_args__ = (
        sa.Index("idx_budgets_enabled", "enabled"),
        sa.Index("idx_budgets_org", "org_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    org_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True,
        comment="所属组织 ID"
    )
    name: Mapped[str] = mapped_column(String, nullable=False)
    project_name: Mapped[str | None] = mapped_column(String, nullable=True)
    monthly_limit_rmb: Mapped[float] = mapped_column(Float, nullable=False, server_default=sa.text("0.0"))
    warning_pct: Mapped[float] = mapped_column(Float, nullable=False, server_default=sa.text("80.0"))
    critical_pct: Mapped[float] = mapped_column(Float, nullable=False, server_default=sa.text("100.0"))
    current_spend_rmb: Mapped[float] = mapped_column(Float, nullable=False, server_default=sa.text("0.0"))
    period_start: Mapped[date | None] = mapped_column(Date, nullable=True)
    period_end: Mapped[date | None] = mapped_column(Date, nullable=True)
    enabled: Mapped[bool] = mapped_column(Boolean, server_default=sa.text("1"))
    notification_channels: Mapped[str] = mapped_column(String, server_default=sa.text("'console'"))
    last_alerted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_alert_level: Mapped[str | None] = mapped_column(String, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
