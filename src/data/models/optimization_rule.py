"""OptimizationRule 模型 — 可配置的成本节省规则。"""

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import Boolean, DateTime, Float, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from src.data.base import Base


class OptimizationRuleModel(Base):
    __tablename__ = "optimization_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    rule_name: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    rule_type: Mapped[str] = mapped_column(String, nullable=False)
    condition_sql: Mapped[str | None] = mapped_column(String, nullable=True)
    threshold: Mapped[float] = mapped_column(Float, server_default=sa.text("0.0"))
    suggestion: Mapped[str] = mapped_column(String, nullable=False)
    severity: Mapped[str] = mapped_column(String, server_default=sa.text("'medium'"))
    enabled: Mapped[bool] = mapped_column(Boolean, server_default=sa.text("1"))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    last_triggered: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
