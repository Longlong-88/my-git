"""API v2 — Overview 端点。

提供实时 KPI 概览数据。
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request

from src.api.v2.response import V2Response

router = APIRouter()


@router.get("")
async def get_overview(request: Request) -> dict[str, Any]:
    """v2 KPI 概览 — 返回关键指标快照。

    GET /api/v2/overview
    """
    from src.core.database import get_db

    db = get_db()

    # 总会话数
    session_row = db.execute("SELECT COUNT(*) FROM sessions").fetchone()
    total_sessions = int(session_row[0]) if session_row else 0

    # 总成本
    total_cost_row = db.execute("SELECT COALESCE(SUM(total_cost), 0) FROM sessions").fetchone()
    total_cost = float(total_cost_row[0]) if total_cost_row else 0.0

    # 活跃预算数
    budget_row = db.execute(
        "SELECT COUNT(*) FROM budgets WHERE status = 'active'"
    ).fetchone()
    active_budgets = int(budget_row[0]) if budget_row else 0

    # 本月成本
    monthly_cost_row = db.execute(
        "SELECT COALESCE(SUM(total_cost), 0) FROM sessions "
        "WHERE strftime('%Y-%m', created_at) = strftime('%Y-%m', 'now')"
    ).fetchone()
    monthly_cost = float(monthly_cost_row[0]) if monthly_cost_row else 0.0

    # 告警数
    alert_row = db.execute(
        "SELECT COUNT(*) FROM alert_log WHERE acknowledged = 0"
    ).fetchone()
    active_alerts = int(alert_row[0]) if alert_row else 0

    data = {
        "total_sessions": total_sessions,
        "total_cost": round(total_cost, 4),
        "monthly_cost": round(monthly_cost, 4),
        "active_budgets": active_budgets,
        "active_alerts": active_alerts,
        "currency": "USD",
    }

    return V2Response.ok(
        data=data,
        links={
            "self": {"href": str(request.url)},
            "sessions": {"href": "/api/v2/sessions"},
            "budgets": {"href": "/api/v2/budgets"},
            "alerts": {"href": "/api/v2/alerts"},
        },
    )
