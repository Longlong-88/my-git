"""AgentPlan / AgentExecution 模型 — 优化代理持久化。"""

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import DateTime, Float, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from src.data.base import Base


class AgentPlanModel(Base):
    __tablename__ = "agent_plans"
    __table_args__ = (
        sa.Index("idx_agent_plan_created", "created_at"),
        sa.Index("idx_agent_plan_status", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    status: Mapped[str] = mapped_column(String, nullable=False, server_default=sa.text("'draft'"))
    mode: Mapped[str] = mapped_column(String, nullable=False, server_default=sa.text("'semi_auto'"))
    bottlenecks_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    actions_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    total_estimated_savings_rmb: Mapped[float] = mapped_column(Float, server_default=sa.text("0.0"))
    total_actual_savings_rmb: Mapped[float] = mapped_column(Float, server_default=sa.text("0.0"))
    actions_total: Mapped[int] = mapped_column(Integer, server_default=sa.text("0"))
    actions_executed: Mapped[int] = mapped_column(Integer, server_default=sa.text("0"))
    llm_used: Mapped[bool] = mapped_column(Integer, server_default=sa.text("0"))
    llm_provider: Mapped[str | None] = mapped_column(String, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class AgentExecutionModel(Base):
    __tablename__ = "agent_executions"
    __table_args__ = (sa.Index("idx_agent_exec_plan", "plan_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    plan_id: Mapped[int] = mapped_column(Integer, nullable=False)
    action_index: Mapped[int] = mapped_column(Integer, nullable=False)
    action_title: Mapped[str] = mapped_column(String, nullable=False)
    category: Mapped[str] = mapped_column(String, nullable=False, server_default=sa.text("'other'"))
    mode: Mapped[str] = mapped_column(String, nullable=False, server_default=sa.text("'semi_auto'"))
    result_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    savings_achieved_rmb: Mapped[float] = mapped_column(Float, server_default=sa.text("0.0"))
    status: Mapped[str] = mapped_column(String, nullable=False, server_default=sa.text("'pending'"))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
