"""订阅计划模型 — SaaS 商业化核心表。

定义四个定价层级: Free / Pro / Team / Enterprise。
每个层级限制不同的项目数、模型数、数据保留期和功能集合。
"""

from __future__ import annotations

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import Boolean, DateTime, Float, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from src.data.base import Base


class SubscriptionPlanModel(Base):
    """订阅计划定义 — 系统预置四个层级，按 plan_id 区分。

    内置计划 (seed):
        free — 个人开发者免费版 (1 项目 / 3 模型 / 7 天保留)
        pro — 专业版 ¥99/月 (10 项目 / 无限模型 / 90 天保留)
        team — 团队版 ¥499/月 (50 项目 + RBAC + 预算审批)
        enterprise — 企业版 ¥2999/月 (无限 + SSO + 私有部署)
    """

    __tablename__ = "subscription_plans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    plan_id: Mapped[str] = mapped_column(
        String(50), unique=True, nullable=False, index=True,
        comment="计划标识符 (free / pro / team / enterprise)",
    )
    name: Mapped[str] = mapped_column(
        String(100), nullable=False, comment="计划名称 (中文)",
    )
    name_en: Mapped[str] = mapped_column(
        String(100), nullable=False, comment="计划名称 (英文)",
    )
    description: Mapped[str | None] = mapped_column(Text, comment="计划描述")

    # ── 定价 ──────────────────────────────────────────────────────────────────
    monthly_price_rmb: Mapped[float] = mapped_column(
        Float, nullable=False, server_default=sa.text("0"),
        comment="月付价格 (人民币)",
    )
    annual_price_rmb: Mapped[float | None] = mapped_column(
        Float, nullable=True, comment="年付价格 (人民币, 默认 8 折)",
    )
    currency: Mapped[str] = mapped_column(
        String(10), nullable=False, server_default=sa.text("'CNY'"),
        comment="货币代码 (CNY / USD)",
    )

    # ── 使用限制 (Free/Pro/Team 层级约束) ─────────────────────────────────────
    max_projects: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=sa.text("1"),
        comment="最大项目数 (-1 = 无限制)",
    )
    max_models: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=sa.text("3"),
        comment="最大可追踪模型数 (-1 = 无限制)",
    )
    data_retention_days: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=sa.text("7"),
        comment="数据保留天数 (-1 = 永久保留)",
    )
    max_members: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=sa.text("1"),
        comment="最大组织成员数 (-1 = 无限制)",
    )

    # ── 功能开关 ──────────────────────────────────────────────────────────────
    has_rbac: Mapped[bool] = mapped_column(
        Boolean, server_default=sa.text("0"), comment="是否启用 RBAC 权限",
    )
    has_budget_approval: Mapped[bool] = mapped_column(
        Boolean, server_default=sa.text("0"), comment="是否启用预算审批流",
    )
    has_sso: Mapped[bool] = mapped_column(
        Boolean, server_default=sa.text("0"), comment="是否支持 SSO 登录",
    )
    has_private_deploy: Mapped[bool] = mapped_column(
        Boolean, server_default=sa.text("0"), comment="是否支持私有化部署",
    )
    has_sla: Mapped[bool] = mapped_column(
        Boolean, server_default=sa.text("0"), comment="是否有 SLA 保障",
    )
    has_priority_support: Mapped[bool] = mapped_column(
        Boolean, server_default=sa.text("0"), comment="优先客户支持",
    )
    has_advanced_reports: Mapped[bool] = mapped_column(
        Boolean, server_default=sa.text("0"), comment="高级报告模板",
    )

    # ── 元数据 ────────────────────────────────────────────────────────────────
    is_active: Mapped[bool] = mapped_column(
        Boolean, server_default=sa.text("1"), comment="是否开放购买",
    )
    sort_order: Mapped[int] = mapped_column(
        Integer, server_default=sa.text("0"), comment="展示排序",
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
