"""许可证密钥模型 — 私有化部署 License Key 管理。

License Key 用于私有化部署场景 (方案 B):
    - 一次性 ¥29,999: 源码交付 + 部署支持 + 1 年维护
    - 年度 ¥9,999: 续费维护 + 升级

密钥格式: JWT (RS256 签名), 包含客户信息、功能限制和过期时间。
支持绑定域名/IP 范围，防止未授权使用。
"""

from __future__ import annotations

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import Boolean, DateTime, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from src.data.base import Base


class LicenseKeyModel(Base):
    """许可证密钥 — 颁发给私有化部署客户的授权凭证。"""

    __tablename__ = "license_keys"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    license_key: Mapped[str] = mapped_column(
        String(1024), unique=True, nullable=False, index=True,
        comment="JWT 格式的许可证密钥",
    )
    customer_name: Mapped[str] = mapped_column(
        String(200), nullable=False, comment="客户名称",
    )
    customer_email: Mapped[str] = mapped_column(
        String(255), nullable=False, comment="客户联系邮箱",
    )
    customer_company: Mapped[str | None] = mapped_column(
        String(200), nullable=True, comment="客户公司名称",
    )

    # ── 有效期 ────────────────────────────────────────────────────────────────
    issued_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(), comment="颁发时间",
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, comment="过期时间",
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, server_default=sa.text("1"), comment="是否有效",
    )
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True, comment="吊销时间",
    )
    revoke_reason: Mapped[str | None] = mapped_column(
        String(500), nullable=True, comment="吊销原因",
    )

    # ── 使用限制 ──────────────────────────────────────────────────────────────
    max_projects: Mapped[int] = mapped_column(
        Integer, server_default=sa.text("-1"), comment="最大项目数 (-1=无限制)",
    )
    max_models: Mapped[int] = mapped_column(
        Integer, server_default=sa.text("-1"), comment="最大模型数",
    )
    max_users: Mapped[int] = mapped_column(
        Integer, server_default=sa.text("-1"), comment="最大用户数",
    )

    # ── 绑定约束 ──────────────────────────────────────────────────────────────
    bound_domains: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="允许绑定的域名 (JSON 数组)",
    )
    bound_ips: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="允许绑定的 IP 范围 (JSON 数组, CIDR 格式)",
    )
    max_installations: Mapped[int] = mapped_column(
        Integer, server_default=sa.text("1"), comment="最大安装实例数",
    )

    # ── 功能开关 ──────────────────────────────────────────────────────────────
    has_advanced_analytics: Mapped[bool] = mapped_column(
        Boolean, server_default=sa.text("1"), comment="高级分析功能",
    )
    has_auto_optimization: Mapped[bool] = mapped_column(
        Boolean, server_default=sa.text("1"), comment="自动优化引擎",
    )
    has_rbac: Mapped[bool] = mapped_column(
        Boolean, server_default=sa.text("1"), comment="RBAC 权限",
    )
    has_sso: Mapped[bool] = mapped_column(
        Boolean, server_default=sa.text("0"), comment="SSO 单点登录",
    )
    has_api_access: Mapped[bool] = mapped_column(
        Boolean, server_default=sa.text("1"), comment="REST API 访问",
    )

    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
