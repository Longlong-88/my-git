"""组织模型 — 多租户隔离核心表。

Organization 是最高层级的租户容器, 所有项目和数据归属于某个组织。
"""

from __future__ import annotations

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import Boolean, DateTime, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from src.data.base import Base


class OrganizationModel(Base):
    """组织/租户 — 用户和项目的数据隔离容器。

    每个组织拥有独立的成员、项目和计费数据。
    组织由 superuser 或任何认证用户创建 (取决于配置)。
    """

    __tablename__ = "organizations"
    __table_args__ = (
        sa.Index("idx_organizations_name", "name", unique=True),
        sa.Index("idx_organizations_slug", "slug", unique=True),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), unique=True, nullable=False, comment="组织名称")
    slug: Mapped[str] = mapped_column(
        String(100), unique=True, nullable=False,
        comment="URL 友好标识符 (小写字母+数字+连字符)",
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True, comment="组织描述")
    is_active: Mapped[bool] = mapped_column(
        Boolean, server_default=sa.text("1"), comment="是否启用"
    )
    max_members: Mapped[int] = mapped_column(
        Integer, server_default=sa.text("50"), comment="成员数量上限"
    )
    max_projects: Mapped[int] = mapped_column(
        Integer, server_default=sa.text("200"), comment="项目数量上限"
    )
    created_by: Mapped[int] = mapped_column(
        Integer, nullable=False, comment="创建者用户 ID"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
