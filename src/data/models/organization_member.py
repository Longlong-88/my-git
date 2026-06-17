"""组织成员模型 — 用户与组织的角色映射表。

每个用户可在多个组织中拥有不同角色 (admin / manager / viewer)。
"""

from __future__ import annotations

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from src.data.base import Base


class OrganizationMemberModel(Base):
    """组织成员 — 用户在某组织中的角色与权限。

    唯一约束 (user_id, org_id) 确保一个用户在一个组织中只有一条成员记录。
    """

    __tablename__ = "organization_members"
    __table_args__ = (
        sa.Index("idx_org_members_user_org", "user_id", "org_id", unique=True),
        sa.Index("idx_org_members_org", "org_id"),
        sa.Index("idx_org_members_user", "user_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False,
        comment="用户 ID",
    )
    org_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False,
        comment="组织 ID",
    )
    role: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=sa.text("'viewer'"),
        comment="组织内角色: admin | manager | viewer",
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, server_default=sa.text("1"), comment="成员资格是否有效"
    )
    joined_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    invited_by: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id"), nullable=True,
        comment="邀请人用户 ID (通过邀请加入时记录)",
    )
