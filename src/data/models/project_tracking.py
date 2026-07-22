"""ProjectTracking 模型 — 按项目的费用聚合。

多租户: ProjectTracking 使用 (org_id + project_name) 复合唯一约束，
确保每个组织内的项目名唯一。
"""

from __future__ import annotations

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from src.data.base import Base


class ProjectTrackingModel(Base):
    __tablename__ = "project_tracking"
    __table_args__ = (
        sa.UniqueConstraint("org_id", "project_name", name="ux_project_tracking_org_name"),
        sa.Index("idx_project_tracking_org", "org_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    org_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True,
        comment="所属组织 ID"
    )
    project_name: Mapped[str] = mapped_column(String, nullable=False)
    project_path: Mapped[str] = mapped_column(String, nullable=False)
    first_session: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_session: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    total_sessions: Mapped[int] = mapped_column(Integer, server_default=sa.text("0"))
    total_cost_rmb: Mapped[float] = mapped_column(Float, server_default=sa.text("0.0"))
    estimated_cost_saved_rmb: Mapped[float] = mapped_column(Float, server_default=sa.text("0.0"))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
