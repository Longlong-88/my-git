"""总览端点：KPI 和每日趋势。"""

from fastapi import APIRouter, Depends, Query

from src.api.dependencies import get_current_user, get_db
from src.core.database import Database
from src.core.rate_limiter import rate_limit
from src.core.structured_logging import get_structured_logger
from src.data.queries import (
    get_cache_hit_rate,
    get_daily_trends_date_filtered,
    get_overview_metrics,
)
from src.schemas import DailyTrendItem, OverviewResponse

router = APIRouter()
logger = get_structured_logger("overview")


@router.get("/overview", response_model=OverviewResponse)
def api_overview(db: Database = Depends(get_db), current_user=Depends(get_current_user), _rate: None = Depends(rate_limit("overview"))):
    from src.core.cache import get_cache_manager

    def _compute():
        metrics = get_overview_metrics(db)
        cache_rate = get_cache_hit_rate(db)
        return OverviewResponse(
            total_cost_rmb=round(metrics["total_cost_rmb"], 4),
            total_sessions=metrics["total_sessions"],
            total_tokens=metrics["total_tokens"],
            avg_tokens_per_rmb=round(metrics["avg_tokens_per_rmb"], 2),
            cache_hit_rate=round(cache_rate, 4),
        )

    return get_cache_manager().get_or_set("overview:metrics", _compute, ttl=60)


@router.get("/trends/daily", response_model=list[DailyTrendItem])
def api_daily_trends(
    start_date: str | None = Query(None),
    end_date: str | None = Query(None),
    db: Database = Depends(get_db),
    current_user=Depends(get_current_user),
    _rate: None = Depends(rate_limit("overview")),
):
    df = get_daily_trends_date_filtered(db, start_date=start_date, end_date=end_date)
    if df.empty:
        return []
    return [DailyTrendItem(**row) for row in df.to_dict("records")]
