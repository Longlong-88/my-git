"""订阅计划路由 — 公开的计划列表 + 用户订阅状态查询。

端点:
    - GET  /api/v1/plans          获取所有可用订阅计划 (公开)
    - GET  /api/v1/subscription   获取当前用户订阅状态 (需认证)
    - POST /api/v1/subscription/cancel  取消订阅 (需认证)
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from src.api.dependencies import get_current_user, get_session
from src.data.models.user import UserModel
from src.schemas.subscription import PlanResponse, SubscriptionResponse
from src.services.subscription_service import (
    cancel_subscription,
    get_all_plans,
    get_effective_plan,
    get_active_subscription,
)

router = APIRouter(prefix="")


@router.get("/plans", response_model=list[PlanResponse])
async def list_plans(db: Session = Depends(get_session)):
    """获取所有可用订阅计划 — 公开接口，用于定价页面展示。"""
    plans = get_all_plans(db)
    return [PlanResponse.model_validate(p) for p in plans]


@router.get("/subscription", response_model=SubscriptionResponse)
async def get_subscription(
    current_user: UserModel = Depends(get_current_user),
    db: Session = Depends(get_session),
):
    """获取当前用户的订阅状态和用量信息。"""
    plan = get_effective_plan(db, current_user.id)
    sub = get_active_subscription(db, current_user.id)

    response = SubscriptionResponse(
        id=sub.id if sub else 0,
        plan_id=plan.plan_id,
        plan_name=plan.name,
        status=sub.status if sub else "active",
        started_at=sub.started_at if sub else plan.created_at,
        current_period_start=sub.current_period_start if sub else plan.created_at,
        current_period_end=sub.current_period_end if sub else plan.updated_at,
        trial_end=sub.trial_end if sub else None,
        canceled_at=sub.canceled_at if sub else None,
        auto_renew=sub.auto_renew if sub else False,
        payment_provider=sub.payment_provider if sub else None,
        project_count=sub.project_count if sub else 0,
        model_count=sub.model_count if sub else 0,
        max_projects=plan.max_projects,
        max_models=plan.max_models,
        data_retention_days=plan.data_retention_days,
    )
    return response


@router.post("/subscription/cancel")
async def cancel_my_subscription(
    current_user: UserModel = Depends(get_current_user),
    db: Session = Depends(get_session),
):
    """取消当前订阅 — 当前周期结束后自动降级为免费版。"""
    ok = cancel_subscription(db, current_user.id)
    return {"success": ok, "message": "订阅已取消" if ok else "无活跃订阅"}
