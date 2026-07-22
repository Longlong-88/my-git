"""组织路由 — 组织的 CRUD 与切换操作。

端点:
  - POST   /api/v1/organizations                    创建组织
  - GET    /api/v1/organizations                    列出用户的组织
  - GET    /api/v1/organizations/{org_id}           获取组织详情
  - PATCH  /api/v1/organizations/{org_id}           更新组织
  - DELETE /api/v1/organizations/{org_id}           删除组织
  - GET    /api/v1/organizations/{org_id}/budget-summary  组织预算汇总
  - GET    /api/v1/organizations/{org_id}/cost-trend    组织成本趋势
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.api.dependencies import get_current_user, get_session
from src.core.rate_limiter import rate_limit
from src.data.models.budget import BudgetModel
from src.data.models.cost_summary import CostSummaryModel
from src.data.models.daily_aggregate import DailyAggregateModel
from src.data.models.user import UserModel
from src.schemas.organizations import (
    OrganizationCreate,
    OrganizationResponse,
    OrganizationUpdate,
    OrgBudgetSummary,
    OrgCostTrend,
    OrgDailySpendItem,
)

router = APIRouter(prefix="/organizations")


@router.post(
    "",
    response_model=OrganizationResponse,
    status_code=201,
    summary="创建组织",
)
async def api_create_organization(
    body: OrganizationCreate,
    current_user: UserModel = Depends(get_current_user),
    session: Session = Depends(get_session),
    _rate: None = Depends(rate_limit("organizations")),
) -> dict[str, Any]:
    from src.services.organization_service import get_organization_service

    org_svc = get_organization_service()
    org = org_svc.create_organization(
        session, current_user,
        name=body.name, slug=body.slug, description=body.description,
    )
    return org_svc._build_org_response(session, org, current_user)


@router.get(
    "",
    summary="列出我的组织",
)
async def api_list_organizations(
    current_user: UserModel = Depends(get_current_user),
    session: Session = Depends(get_session),
    _rate: None = Depends(rate_limit("organizations")),
) -> list[dict[str, Any]]:
    from src.services.organization_service import get_organization_service

    org_svc = get_organization_service()
    return org_svc.list_organizations(session, current_user)


@router.get(
    "/{org_id}",
    response_model=OrganizationResponse,
    summary="获取组织详情",
)
async def api_get_organization(
    org_id: Annotated[int, Path(ge=1, le=2_147_483_647)],
    current_user: UserModel = Depends(get_current_user),
    session: Session = Depends(get_session),
    _rate: None = Depends(rate_limit("organizations")),
) -> dict[str, Any]:
    from src.services.organization_service import get_organization_service

    org_svc = get_organization_service()
    org = org_svc.get_organization(session, current_user, org_id)
    return org_svc._build_org_response(session, org, current_user)


@router.patch(
    "/{org_id}",
    response_model=OrganizationResponse,
    summary="更新组织",
)
async def api_update_organization(
    org_id: Annotated[int, Path(ge=1, le=2_147_483_647)],
    body: OrganizationUpdate,
    current_user: UserModel = Depends(get_current_user),
    session: Session = Depends(get_session),
    _rate: None = Depends(rate_limit("organizations")),
) -> dict[str, Any]:
    from src.services.organization_service import get_organization_service

    org_svc = get_organization_service()
    org = org_svc.update_organization(
        session, current_user, org_id,
        name=body.name,
        description=body.description,
        is_active=body.is_active,
    )
    return org_svc._build_org_response(session, org, current_user)


@router.delete(
    "/{org_id}",
    status_code=204,
    summary="删除组织",
)
async def api_delete_organization(
    org_id: Annotated[int, Path(ge=1, le=2_147_483_647)],
    current_user: UserModel = Depends(get_current_user),
    session: Session = Depends(get_session),
    _rate: None = Depends(rate_limit("organizations")),
) -> None:
    from src.services.organization_service import get_organization_service

    org_svc = get_organization_service()
    org_svc.delete_organization(session, current_user, org_id)


# ── 组织级预算与成本汇总 ──────────────────────────────────────────────────────


@router.get(
    "/{org_id}/budget-summary",
    response_model=OrgBudgetSummary,
    summary="组织预算汇总",
)
async def api_org_budget_summary(
    org_id: Annotated[int, Path(ge=1, le=2_147_483_647)],
    current_user: UserModel = Depends(get_current_user),
    session: Session = Depends(get_session),
    _rate: None = Depends(rate_limit("organizations")),
) -> OrgBudgetSummary:
    """获取组织的预算汇总信息，包括总限额、总支出、状态等。"""
    # 验证用户有权限访问该组织
    from src.services.organization_service import get_organization_service
    org_svc = get_organization_service()
    org_svc.get_organization(session, current_user, org_id)

    # 查询该组织的所有预算
    budgets = session.execute(
        select(BudgetModel).where(BudgetModel.org_id == org_id)
    ).scalars().all()

    # 计算汇总数据
    total_limit = 0.0
    total_spend = 0.0
    active_count = 0
    highest_status = "ok"
    budget_list = []

    for b in budgets:
        total_limit += b.monthly_limit_rmb
        total_spend += b.current_spend_rmb
        if b.enabled:
            active_count += 1
        # 计算状态
        spend_pct = (b.current_spend_rmb / b.monthly_limit_rmb * 100) if b.monthly_limit_rmb > 0 else 0
        status = "ok"
        if spend_pct >= b.critical_pct:
            status = "critical"
        elif spend_pct >= b.warning_pct:
            status = "warning"
        # 更新最高状态
        if status == "critical":
            highest_status = "critical"
        elif status == "warning" and highest_status != "critical":
            highest_status = "warning"

        budget_list.append({
            "id": b.id,
            "name": b.name,
            "project_name": b.project_name,
            "monthly_limit_rmb": b.monthly_limit_rmb,
            "current_spend_rmb": b.current_spend_rmb,
            "spend_pct": spend_pct,
            "status": status,
            "enabled": b.enabled,
        })

    total_spend_pct = (total_spend / total_limit * 100) if total_limit > 0 else 0

    return OrgBudgetSummary(
        org_id=org_id,
        total_monthly_limit=total_limit,
        total_current_spend=total_spend,
        total_spend_pct=total_spend_pct,
        active_budget_count=active_count,
        highest_budget_status=highest_status,
        budgets=budget_list,
    )


@router.get(
    "/{org_id}/cost-trend",
    response_model=OrgCostTrend,
    summary="组织成本趋势",
)
async def api_org_cost_trend(
    org_id: Annotated[int, Path(ge=1, le=2_147_483_647)],
    days: int = Query(30, ge=7, le=90, description="趋势天数"),
    current_user: UserModel = Depends(get_current_user),
    session: Session = Depends(get_session),
    _rate: None = Depends(rate_limit("organizations")),
) -> OrgCostTrend:
    """获取组织的成本趋势数据。"""
    # 验证用户有权限访问该组织
    from src.services.organization_service import get_organization_service
    org_svc = get_organization_service()
    org_svc.get_organization(session, current_user, org_id)

    # 查询该组织的每日聚合数据
    from datetime import date, timedelta
    end_date = date.today()
    start_date = end_date - timedelta(days=days - 1)

    # 查询 daily_aggregates 表（date + org_id 复合主键）
    daily_rows = session.execute(
        select(DailyAggregateModel)
        .where(DailyAggregateModel.org_id == org_id)
        .where(DailyAggregateModel.date >= start_date)
        .where(DailyAggregateModel.date <= end_date)
        .order_by(DailyAggregateModel.date)
    ).scalars().all()

    # 也从 cost_summaries 补充查询，获取更完整的数据
    from sqlalchemy import Date as SA_Date
    from sqlalchemy import cast
    summary_daily = session.execute(
        select(
            cast(CostSummaryModel.created_at, SA_Date).label("date"),
            func.sum(CostSummaryModel.total_cost_rmb).label("total_cost"),
            func.sum(CostSummaryModel.api_cost_rmb).label("api_cost"),
            func.sum(CostSummaryModel.local_cost_rmb).label("local_cost"),
            func.count(CostSummaryModel.id).label("session_count"),
            func.sum(CostSummaryModel.total_input_tokens + CostSummaryModel.total_output_tokens).label("token_count"),
        )
        .where(CostSummaryModel.org_id == org_id)
        .where(cast(CostSummaryModel.created_at, SA_Date) >= start_date)
        .where(cast(CostSummaryModel.created_at, SA_Date) <= end_date)
        .group_by(cast(CostSummaryModel.created_at, SA_Date))
        .order_by(cast(CostSummaryModel.created_at, SA_Date))
    ).all()

    # 合并数据，优先使用 daily_aggregates，空缺时用 cost_summaries
    date_map = {row.date: row for row in daily_rows}
    for s_row in summary_daily:
        d = s_row.date
        if d not in date_map:
            date_map[d] = s_row

    # 构建响应数据
    daily_data = []
    total_cost = 0.0
    sorted_dates = sorted(date_map.keys())

    for d in sorted_dates:
        row = date_map[d]
        # 兼容两种来源的数据结构
        cost = getattr(row, "total_cost_rmb", getattr(row, "total_cost", 0.0))
        api_cost = getattr(row, "api_cost_rmb", getattr(row, "api_cost", 0.0))
        local_cost = getattr(row, "local_cost_rmb", getattr(row, "local_cost", 0.0))
        sessions = getattr(row, "total_sessions", getattr(row, "session_count", 0))
        tokens = getattr(row, "total_input_tokens", 0) + getattr(row, "total_output_tokens", 0)

        daily_data.append(OrgDailySpendItem(
            date=d,
            total_cost_rmb=cost,
            api_cost_rmb=api_cost,
            local_cost_rmb=local_cost,
            session_count=sessions,
            token_count=tokens,
        ))
        total_cost += cost

    # 计算平均每日成本和趋势
    avg_daily = total_cost / len(daily_data) if daily_data else 0.0
    # 简单趋势：比较前半段和后半段
    trend_pct = 0.0
    if len(daily_data) >= 4:
        mid = len(daily_data) // 2
        first_half = sum(d.total_cost_rmb for d in daily_data[:mid]) / mid
        second_half = sum(d.total_cost_rmb for d in daily_data[mid:]) / (len(daily_data) - mid)
        if first_half > 0:
            trend_pct = ((second_half - first_half) / first_half) * 100

    return OrgCostTrend(
        org_id=org_id,
        days=days,
        total_cost=total_cost,
        avg_daily_cost=avg_daily,
        trend_pct=trend_pct,
        daily_data=daily_data,
    )
