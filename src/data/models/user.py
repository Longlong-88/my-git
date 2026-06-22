"""用户模型 — 认证与授权核心表。"""

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from src.data.base import Base


class UserModel(Base):
    """系统用户 — 支持邮箱/用户名登录, bcrypt 密码哈希, 账户锁定策略。"""

    __tablename__ = "users"
    __table_args__ = (
        sa.Index("idx_users_email", "email", unique=True),
        sa.Index("idx_users_username", "username", unique=True),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    username: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=sa.text("1"))
    email_verified: Mapped[bool] = mapped_column(Boolean, server_default=sa.text("0"), comment="邮箱是否已验证")
    is_superuser: Mapped[bool] = mapped_column(Boolean, server_default=sa.text("0"))
    last_login: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    failed_login_attempts: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=sa.text("0")
    )
    locked_until: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_active_org_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("organizations.id", ondelete="SET NULL"),
        nullable=True,
        comment="用户上次活跃的组织 ID (用于登录时自动恢复组织上下文)",
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
