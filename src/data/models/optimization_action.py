"""OptimizationAction 模型 — 记录规则触发的真实优化操作。

每个操作表示一个已执行（或待执行）的系统变更，而非纯粹的标志位翻转。
"""

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from src.data.base import Base


class OptimizationActionModel(Base):
    __tablename__ = "optimization_actions"
    __table_args__ = (
        sa.Index("idx_opt_actions_log", "log_id"),
        sa.Index("idx_opt_actions_rule", "rule_id"),
        sa.Index("idx_opt_actions_status", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    log_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("optimization_log.id"), nullable=False
    )
    rule_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("optimization_rules.id"), nullable=False
    )
    action_type: Mapped[str] = mapped_column(
        String(32), nullable=False,
        comment="model_downgrade | prompt_compression | cache_policy | "
                "tool_review | off_peak_policy | budget_alert | manual_review",
    )
    action_params: Mapped[str] = mapped_column(
        Text, nullable=False, server_default=sa.text("'{}'"),
        comment="JSON 参数，依 action_type 不同",
    )
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, server_default=sa.text("'pending'"),
        comment="pending | applied | reverted | failed",
    )
    result_summary: Mapped[str] = mapped_column(
        Text, nullable=False, server_default=sa.text("''"),
    )
    savings_achieved_rmb: Mapped[float] = mapped_column(
        Float, nullable=False, server_default=sa.text("0.0"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(),
    )
    applied_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True,
    )
    reverted_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True,
    )
