"""用户订阅模型 — 关联用户与订阅计划，追踪计费周期和用量。"""

from __future__ import annotations

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from src.data.base import Base


class UserSubscriptionModel(Base):
    """用户订阅 — 每个活跃订阅关联一个用户和一个计划。

    用户可以有多个历史订阅记录 (如升级/降级)，但只有一个状态为 active。
    通过 external_id 关联支付网关的订阅 ID (如 Lemon Squeezy Subscription ID)。
    """

    __tablename__ = "user_subscriptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False, index=True, comment="用户 ID",
    )
    plan_id: Mapped[str] = mapped_column(
        String(50), ForeignKey("subscription_plans.plan_id", ondelete="RESTRICT"),
        nullable=False, comment="计划标识符",
    )

    # ── 订阅状态 ──────────────────────────────────────────────────────────────
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=sa.text("'active'"),
        comment="active / past_due / canceled / expired / trialing",
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(), comment="订阅开始时间",
    )
    current_period_start: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(),
        comment="当前计费周期起始",
    )
    current_period_end: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, comment="当前计费周期结束",
    )
    canceled_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True, comment="取消时间",
    )
    trial_end: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True, comment="试用期结束时间",
    )

    # ── 支付信息 ──────────────────────────────────────────────────────────────
    payment_provider: Mapped[str | None] = mapped_column(
        String(50), nullable=True, comment="lemonsqueezy / stripe / wechat / manual",
    )
    external_subscription_id: Mapped[str | None] = mapped_column(
        String(255), nullable=True, comment="支付网关订阅 ID",
    )
    external_customer_id: Mapped[str | None] = mapped_column(
        String(255), nullable=True, comment="支付网关客户 ID",
    )

    # ── 用量统计 (当前周期) ───────────────────────────────────────────────────
    project_count: Mapped[int] = mapped_column(
        Integer, server_default=sa.text("0"), comment="当前周期项目使用数",
    )
    model_count: Mapped[int] = mapped_column(
        Integer, server_default=sa.text("0"), comment="当前周期模型使用数",
    )

    # ── 自动续费 ──────────────────────────────────────────────────────────────
    auto_renew: Mapped[bool] = mapped_column(
        Boolean, server_default=sa.text("1"), comment="是否自动续费",
    )

    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    # ── 关联 ──────────────────────────────────────────────────────────────────
    # plan = relationship("SubscriptionPlanModel", foreign_keys=[plan_id], lazy="joined")
    # user = relationship("UserModel", foreign_keys=[user_id], lazy="joined")
