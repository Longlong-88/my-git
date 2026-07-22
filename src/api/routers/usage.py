"""用量与账单路由 — 用量查询、账单生成、导出。

端点:
    GET  /api/v1/usage             获取当前周期用量快照
    GET  /api/v1/usage/check       检查是否接近/超过用量限制
    GET  /api/v1/billing           获取月度账单
    GET  /api/v1/billing/history   获取账单历史
    GET  /api/v1/billing/export    导出账单 (csv/json)
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Query
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from src.api.dependencies import get_current_user, get_session
from src.data.models.user import UserModel
from src.services.billing_service import BillingService
from src.services.usage_service import UsageService

router = APIRouter(prefix="")


# ── 用量 ──────────────────────────────────────────────────────────────────────


@router.get("/usage")
async def get_usage(
    current_user: UserModel = Depends(get_current_user),
    db: Session = Depends(get_session),
    days: int = Query(30, ge=1, le=365, description="统计天数"),
) -> dict[str, Any]:
    """获取当前用户用量快照 (Token / Session / API Call 三维度)。"""
    svc = UsageService(db)
    now = datetime.utcnow()
    period_start = datetime(now.year, now.month, 1)  # 月初为默认起始

    snapshot = svc.get_usage_snapshot(
        str(current_user.id),
        period_start=period_start,
        period_end=now,
    )

    return {
        "code": 200,
        "message": "ok",
        "data": {
            "user_id": snapshot.user_id,
            "period_start": snapshot.period_start.isoformat(),
            "period_end": snapshot.period_end.isoformat(),
            "tokens": {
                "prompt": snapshot.tokens.prompt_tokens,
                "completion": snapshot.tokens.completion_tokens,
                "total": snapshot.tokens.total_tokens,
                "by_model": snapshot.tokens.model_breakdown,
            },
            "sessions": {
                "total": snapshot.sessions.total_sessions,
                "active": snapshot.sessions.active_sessions,
                "by_model": snapshot.sessions.model_breakdown,
            },
            "api_calls": {
                "total": snapshot.api_calls.total_calls,
                "by_endpoint": snapshot.api_calls.endpoint_breakdown,
            },
            "total_cost": snapshot.total_cost,
            "currency": "USD",
        },
    }


@router.get("/usage/check")
async def check_usage_limits(
    current_user: UserModel = Depends(get_current_user),
    db: Session = Depends(get_session),
) -> dict[str, Any]:
    """检查当前用户是否接近或超过订阅计划限制。

    用于前端显示升级引导:
        - approaching_limit=true + 显示进度条
        - exceeded=true + 显示升级 CTA
    """
    from src.services.subscription_service import get_effective_plan

    svc = UsageService(db)
    plan = get_effective_plan(db, current_user.id)

    # 从计划中提取限制
    plan_limits: dict[str, int] = {}
    if plan:
        if hasattr(plan, "max_tokens") and plan.max_tokens:
            plan_limits["max_tokens"] = plan.max_tokens
        if hasattr(plan, "max_sessions") and plan.max_sessions:
            plan_limits["max_sessions"] = plan.max_sessions

    # 免费计划默认限制
    if not plan_limits:
        plan_limits = {
            "max_tokens": 100000,
            "max_sessions": 50,
        }

    result = svc.check_usage_threshold(str(current_user.id), plan_limits)

    return {
        "code": 200,
        "message": "ok",
        "data": {
            **result,
            "plan_name": plan.name if plan else "Free",
            "upgrade_recommended": result["approaching_limit"],
            "upgrade_url": "/settings?tab=subscription",
        },
    }


# ── 账单 ─────────────────────────────────────────────────────────────────────


@router.get("/billing")
async def get_bill(
    current_user: UserModel = Depends(get_current_user),
    db: Session = Depends(get_session),
    year: int = Query(..., description="年份 (如 2026)"),
    month: int = Query(..., ge=1, le=12, description="月份 (1-12)"),
) -> dict[str, Any]:
    """获取指定月份的账单。"""
    svc = BillingService(db)
    bill = svc.generate_monthly_bill(str(current_user.id), year, month)

    return {
        "code": 200,
        "message": "ok",
        "data": {
            "billing_period": bill.billing_period,
            "user_id": bill.user_id,
            "plan_name": bill.plan_name,
            "total_cost": bill.total_cost,
            "currency": bill.currency,
            "line_items": [
                {
                    "model": li.model,
                    "prompt_tokens": li.prompt_tokens,
                    "completion_tokens": li.completion_tokens,
                    "total_tokens": li.total_tokens,
                    "session_count": li.session_count,
                    "cost": li.cost,
                }
                for li in bill.line_items
            ],
            "generated_at": bill.generated_at,
        },
    }


@router.get("/billing/history")
async def get_billing_history(
    current_user: UserModel = Depends(get_current_user),
    db: Session = Depends(get_session),
    months: int = Query(12, ge=1, le=36, description="查询月数"),
) -> dict[str, Any]:
    """获取用户月度成本历史。"""
    svc = BillingService(db)
    history = svc.get_billing_history(str(current_user.id), months)

    return {
        "code": 200,
        "message": "ok",
        "data": history,
    }


@router.get("/billing/export")
async def export_bill(
    current_user: UserModel = Depends(get_current_user),
    db: Session = Depends(get_session),
    year: int = Query(..., description="年份"),
    month: int = Query(..., ge=1, le=12, description="月份"),
    format: str = Query("json", description="导出格式: csv 或 json"),
) -> Any:
    """导出账单为 CSV 或 JSON。"""
    svc = BillingService(db)
    bill = svc.generate_monthly_bill(str(current_user.id), year, month)

    if format == "csv":
        csv_content = svc.export_bill_csv(bill)
        return PlainTextResponse(
            content=csv_content,
            media_type="text/csv",
            headers={
                "Content-Disposition": f"attachment; filename=bill_{bill.billing_period}.csv",
            },
        )

    # 默认 JSON
    json_content = svc.export_bill_json(bill)
    return PlainTextResponse(
        content=json_content,
        media_type="application/json",
        headers={
            "Content-Disposition": f"attachment; filename=bill_{bill.billing_period}.json",
        },
    )
