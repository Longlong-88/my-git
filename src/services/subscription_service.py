"""订阅服务 — 计划查询、用量限额检查和用户订阅管理。

提供:
    - 获取用户当前订阅计划 (含默认免费版)
    - 检查项目/模型/成员数是否超出限额
    - 检查功能开关 (RBAC/SSO/高级报告等)
    - 试用期管理
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import TYPE_CHECKING

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.data.models.subscription_plan import SubscriptionPlanModel
from src.data.models.user_subscription import UserSubscriptionModel

if TYPE_CHECKING:
    pass


# ── 常量 ──────────────────────────────────────────────────────────────────────

DEFAULT_PLAN_ID = "free"
TRIAL_DAYS = 14  # 试用期天数


class LimitViolation(Exception):
    """用量超限异常 — 包含具体超限字段和当前/限额值。"""

    def __init__(self, field: str, current: int, limit: int, plan_name: str):
        self.field = field
        self.current = current
        self.limit = limit
        self.plan_name = plan_name
        super().__init__(
            f"用量超限: {field} ({current}/{limit}), 当前计划: {plan_name}。"
            f"请升级计划以解除限制。"
        )


class FeatureNotAvailable(Exception):
    """功能不可用异常 — 当前计划不支持某功能。"""

    def __init__(self, feature: str, plan_name: str):
        self.feature = feature
        self.plan_name = plan_name
        super().__init__(
            f"功能 '{feature}' 在当前计划 '{plan_name}' 中不可用。"
            f"请升级到更高层级。"
        )


# ── 计划查询 ──────────────────────────────────────────────────────────────────


def get_active_subscription(
    db: Session, user_id: int
) -> UserSubscriptionModel | None:
    """获取用户当前活跃订阅 (含试用中)。"""
    return db.scalar(
        select(UserSubscriptionModel)
        .where(
            UserSubscriptionModel.user_id == user_id,
            UserSubscriptionModel.status.in_(["active", "trialing"]),
        )
        .order_by(UserSubscriptionModel.created_at.desc())
        .limit(1)
    )


def get_effective_plan(db: Session, user_id: int) -> SubscriptionPlanModel:
    """获取用户的有效计划 — 优先订阅，无订阅则返回免费版。

    如果用户有订阅但已过期，自动降级为免费版。
    """
    sub = get_active_subscription(db, user_id)

    if sub:
        # 检查订阅是否已过期
        if sub.status == "active" and sub.current_period_end.replace(tzinfo=timezone.utc) < datetime.now(timezone.utc):
            sub.status = "expired"
            db.commit()

        if sub.status in ("active", "trialing"):
            plan = db.scalar(
                select(SubscriptionPlanModel).where(
                    SubscriptionPlanModel.plan_id == sub.plan_id
                )
            )
            if plan:
                return plan

    # 回退到免费版
    return db.scalar(
        select(SubscriptionPlanModel).where(
            SubscriptionPlanModel.plan_id == DEFAULT_PLAN_ID
        )
    ) or SubscriptionPlanModel(plan_id=DEFAULT_PLAN_ID)


def get_all_plans(db: Session) -> list[SubscriptionPlanModel]:
    """获取所有活跃计划, 按 sort_order 排序。"""
    return list(
        db.scalars(
            select(SubscriptionPlanModel)
            .where(SubscriptionPlanModel.is_active == True)
            .order_by(SubscriptionPlanModel.sort_order)
        ).all()
    )


# ── 用量限额检查 ──────────────────────────────────────────────────────────────


def check_project_limit(db: Session, user_id: int, current_count: int) -> None:
    """检查项目数是否超出限额。

    Raises:
        LimitViolation: 超出限额时抛出
    """
    plan = get_effective_plan(db, user_id)
    limit = plan.max_projects
    if limit == -1:  # 无限制
        return
    if current_count >= limit:
        raise LimitViolation("项目数", current_count, limit, plan.name)


def check_model_limit(db: Session, user_id: int, current_count: int) -> None:
    """检查模型数是否超出限额。"""
    plan = get_effective_plan(db, user_id)
    limit = plan.max_models
    if limit == -1:
        return
    if current_count >= limit:
        raise LimitViolation("模型数", current_count, limit, plan.name)


def check_member_limit(db: Session, user_id: int, current_count: int) -> None:
    """检查组织成员数是否超出限额。"""
    plan = get_effective_plan(db, user_id)
    limit = plan.max_members
    if limit == -1:
        return
    if current_count >= limit:
        raise LimitViolation("成员数", current_count, limit, plan.name)


# ── 功能开关检查 ──────────────────────────────────────────────────────────────


def check_feature(db: Session, user_id: int, feature: str) -> None:
    """检查当前计划是否支持某功能。

    支持的功能名:
        rbac, budget_approval, sso, private_deploy,
        sla, priority_support, advanced_reports

    Raises:
        FeatureNotAvailable: 功能不可用时抛出
    """
    plan = get_effective_plan(db, user_id)

    feature_map = {
        "rbac": plan.has_rbac,
        "budget_approval": plan.has_budget_approval,
        "sso": plan.has_sso,
        "private_deploy": plan.has_private_deploy,
        "sla": plan.has_sla,
        "priority_support": plan.has_priority_support,
        "advanced_reports": plan.has_advanced_reports,
    }

    if feature not in feature_map:
        raise ValueError(f"未知功能: {feature}")

    if not feature_map[feature]:
        raise FeatureNotAvailable(feature, plan.name)


# ── 订阅管理 ──────────────────────────────────────────────────────────────────


def create_trial_subscription(db: Session, user_id: int) -> UserSubscriptionModel:
    """为新注册用户创建 14 天免费试用订阅 (Pro 计划)。

    如果用户已有过期试用, 不再创建新的。
    """
    existing = db.scalar(
        select(UserSubscriptionModel)
        .where(
            UserSubscriptionModel.user_id == user_id,
            UserSubscriptionModel.status == "trialing",
        )
        .limit(1)
    )
    if existing:
        return existing

    now = datetime.now(timezone.utc)
    sub = UserSubscriptionModel(
        user_id=user_id,
        plan_id="pro",  # 试用 Pro 计划
        status="trialing",
        started_at=now,
        current_period_start=now,
        current_period_end=now + timedelta(days=TRIAL_DAYS),
        trial_end=now + timedelta(days=TRIAL_DAYS),
        payment_provider="manual",
    )
    db.add(sub)
    db.commit()
    db.refresh(sub)
    return sub


def assign_free_plan(db: Session, user_id: int) -> UserSubscriptionModel:
    """为用户分配免费计划。"""
    now = datetime.now(timezone.utc)
    sub = UserSubscriptionModel(
        user_id=user_id,
        plan_id="free",
        status="active",
        started_at=now,
        current_period_start=now,
        current_period_end=now + timedelta(days=365 * 10),  # 几乎永不过期
        payment_provider="manual",
    )
    db.add(sub)
    db.commit()
    db.refresh(sub)
    return sub


def cancel_subscription(db: Session, user_id: int) -> bool:
    """取消用户订阅 — 当前周期结束时自动降级为免费版。"""
    sub = get_active_subscription(db, user_id)
    if not sub:
        return False
    sub.status = "canceled"
    sub.canceled_at = datetime.now(timezone.utc)
    sub.auto_renew = False
    db.commit()
    return True
