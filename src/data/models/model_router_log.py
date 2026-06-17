"""ModelRouterLog 模型 — LLM 路由决策记录。"""

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import DateTime, Float, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from src.data.base import Base


class ModelRouterLogModel(Base):
    __tablename__ = "model_router_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str | None] = mapped_column(String, nullable=True)
    prompt_snippet: Mapped[str | None] = mapped_column(String, nullable=True)
    prompt_length: Mapped[int] = mapped_column(Integer, server_default=sa.text("0"))
    complexity_score: Mapped[float] = mapped_column(Float, server_default=sa.text("0.0"))
    selected_model: Mapped[str] = mapped_column(String, nullable=False)
    decision_reason: Mapped[str | None] = mapped_column(String, nullable=True)
    would_have_cost_rmb_if_v4: Mapped[float] = mapped_column(Float, server_default=sa.text("0.0"))
    actual_estimated_cost_rmb: Mapped[float] = mapped_column(Float, server_default=sa.text("0.0"))
    routed_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
