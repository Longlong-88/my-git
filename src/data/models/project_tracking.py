"""ProjectTracking 模型 — 按项目的费用聚合。"""

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import DateTime, Float, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from src.data.base import Base


class ProjectTrackingModel(Base):
    __tablename__ = "project_tracking"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_name: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    project_path: Mapped[str] = mapped_column(String, nullable=False)
    first_session: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_session: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    total_sessions: Mapped[int] = mapped_column(Integer, server_default=sa.text("0"))
    total_cost_rmb: Mapped[float] = mapped_column(Float, server_default=sa.text("0.0"))
    estimated_cost_saved_rmb: Mapped[float] = mapped_column(Float, server_default=sa.text("0.0"))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
