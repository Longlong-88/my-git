"""邀请模型 — 邮件邀请加入组织。

基于安全随机令牌的邀请机制, 支持过期和撤销。
"""

from __future__ import annotations

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from src.data.base import Base


class InvitationModel(Base):
    """组织邀请 — 通过邮件地址邀请外部用户加入组织。

    令牌为 secrets.token_urlsafe(48) 生成, 384 位熵, 单次使用。
    状态流转: pending → accepted | expired | revoked
    """

    __tablename__ = "invitations"
    __table_args__ = (
        sa.Index("idx_invitations_email_org", "email", "org_id"),
        sa.Index("idx_invitations_token", "token", unique=True),
        sa.Index("idx_invitations_status", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    org_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False,
        comment="目标组织 ID",
    )
    email: Mapped[str] = mapped_column(
        String(255), nullable=False, comment="被邀请人邮箱"
    )
    role: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=sa.text("'viewer'"),
        comment="邀请的角色: admin | manager | viewer",
    )
    token: Mapped[str] = mapped_column(
        String(128), unique=True, nullable=False, comment="邀请令牌 (随机生成)"
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=sa.text("'pending'"),
        comment="状态: pending | accepted | expired | revoked",
    )
    invited_by: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id"), nullable=False, comment="邀请人用户 ID"
    )
    accepted_by: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id"), nullable=True, comment="接受人用户 ID"
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, comment="过期时间"
    )
    accepted_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True, comment="接受时间"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
