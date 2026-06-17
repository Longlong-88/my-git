"""项目模型 — 归属组织的项目实体。

Project 是组织内的二级容器, 关联会话、成本等业务数据。
"""

from __future__ import annotations

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from src.data.base import Base


class ProjectModel(Base):
    """项目 — 隶属于某个组织, 承载会话和成本数据。

    与 project_tracking 聚合表不同, 本表是项目的源头实体。
    (name, org_id) 和 (slug, org_id) 联合唯一。
    """

    __tablename__ = "projects"
    __table_args__ = (
        sa.Index("idx_projects_org", "org_id"),
        sa.Index("idx_projects_name_org", "name", "org_id", unique=True),
        sa.Index("idx_projects_slug_org", "slug", "org_id", unique=True),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    org_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False,
        comment="所属组织 ID",
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False, comment="项目名称")
    slug: Mapped[str] = mapped_column(
        String(100), nullable=False, comment="URL 友好标识符"
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True, comment="项目描述")
    path: Mapped[str | None] = mapped_column(
        String(500), nullable=True, comment="项目文件系统路径"
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, server_default=sa.text("1"), comment="是否启用"
    )
    total_sessions: Mapped[int] = mapped_column(
        Integer, server_default=sa.text("0"), comment="会话总数"
    )
    total_cost_rmb: Mapped[float] = mapped_column(
        Float, server_default=sa.text("0.0"), comment="累计成本 (人民币)"
    )
    created_by: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id"), nullable=False, comment="创建者用户 ID"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
