"""ModelRouterLog 模型 — LLM 路由决策记录。

多租户: ModelRouterLog 隶属于某个组织。
"""

from __future__ import annotations

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from src.data.base import Base


class ModelRouterLogModel(Base):
    __tablename__ = "model_router_log"
    __table_args__ = (
        sa.Index("idx_model_router_log_org", "org_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    org_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True,
        comment="所属组织 ID"
    )
    session_id: Mapped[str | None] = mapped_column(String, nullable=True)
    prompt_snippet: Mapped[str | None] = mapped_column(String, nullable=True)
    prompt_length: Mapped[int] = mapped_column(Integer, server_default=sa.text("0"))
    complexity_score: Mapped[float] = mapped_column(Float, server_default=sa.text("0.0"))
    selected_model: Mapped[str] = mapped_column(String, nullable=False)
    decision_reason: Mapped[str | None] = mapped_column(String, nullable=True)
    would_have_cost_rmb_if_v4: Mapped[float] = mapped_column(Float, server_default=sa.text("0.0"))
    actual_estimated_cost_rmb: Mapped[float] = mapped_column(Float, server_default=sa.text("0.0"))
    routed_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
