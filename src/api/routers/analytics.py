"""高级分析 API 端点：归因、周期对比、预测、异常检测。

所有验证和调度逻辑委托给 ``AnalyticsService``，
使路由处理函数保持精简。
"""

from fastapi import APIRouter, Depends, HTTPException, Query

from src.api.dependencies import get_analytics_service
from src.core.rate_limiter import rate_limit
from src.schemas import (
    AnomalyResult,
    AttributionItem,
    AttributionSubItem,
    ForecastPoint,
    ForecastResponse,
    PeriodComparison,
)
from src.services.analytics_service import AnalyticsService, AnalyticsServiceError

router = APIRouter()


def _map_service_error(exc: AnalyticsServiceError) -> HTTPException:
    return HTTPException(status_code=422, detail=str(exc))


# ── Attribution ─────────────────────────────────────────────────────────────

@router.get("/attribution", response_model=list[AttributionItem])
def api_attribution(
    dimension: str = Query("model_project"),
    svc: AnalyticsService = Depends(get_analytics_service),
    _rate: None = Depends(rate_limit("analysis")),
):
    try:
        data = svc.get_attribution(dimension)
    except AnalyticsServiceError as exc:
        raise _map_service_error(exc) from exc
    return [
        AttributionItem(
            dimension_key=d["dimension_key"],
            dimension_type=d["dimension_type"],
            session_count=d["session_count"],
            total_cost_rmb=d["total_cost_rmb"],
            pct_of_total=d["pct_of_total"],
            sub_items=[AttributionSubItem(**si) for si in d.get("sub_items", [])],
        )
        for d in data
    ]


# ── Period Comparison ───────────────────────────────────────────────────────

@router.get("/period-comparison", response_model=list[PeriodComparison])
def api_period_comparison(
    period: str = Query("week"),
    metric: str = Query("cost"),
    group_by: str = Query("model"),
    svc: AnalyticsService = Depends(get_analytics_service),
    _rate: None = Depends(rate_limit("analysis")),
):
    try:
        results = svc.get_period_comparison(period, metric, group_by)
    except AnalyticsServiceError as exc:
        raise _map_service_error(exc) from exc
    return [PeriodComparison(**r) for r in results]


# ── Forecast ────────────────────────────────────────────────────────────────

@router.get("/forecast", response_model=ForecastResponse)
def api_forecast(
    days: int = Query(7, ge=1, le=90),
    method: str = Query("ensemble"),
    svc: AnalyticsService = Depends(get_analytics_service),
    _rate: None = Depends(rate_limit("analysis")),
):
    try:
        result = svc.get_forecast(days, method)
    except AnalyticsServiceError as exc:
        raise _map_service_error(exc) from exc
    return ForecastResponse(
        method=result["method"],
        forecast_days=result["forecast_days"],
        data_points_used=result["data_points_used"],
        last_historical_date=result["last_historical_date"],
        predictions=[ForecastPoint(**p) for p in result["predictions"]],
    )


@router.get("/forecast/backtest")
def api_backtest(
    method: str = Query("sma"),
    holdout_days: int = Query(7, ge=1, le=30),
    svc: AnalyticsService = Depends(get_analytics_service),
    _rate: None = Depends(rate_limit("analysis")),
):
    try:
        return svc.get_backtest(method, holdout_days)
    except AnalyticsServiceError as exc:
        raise _map_service_error(exc) from exc


# ── Anomalies ───────────────────────────────────────────────────────────────

@router.get("/anomalies", response_model=list[AnomalyResult])
def api_anomalies(
    method: str = Query("combined"),
    threshold: float = Query(2.5, ge=0.5, le=10.0),
    window_days: int = Query(30, ge=5, le=365),
    svc: AnalyticsService = Depends(get_analytics_service),
    _rate: None = Depends(rate_limit("analysis")),
):
    try:
        anomalies = svc.get_anomalies(method, threshold, window_days)
    except AnalyticsServiceError as exc:
        raise _map_service_error(exc) from exc
    return [AnomalyResult(**a) for a in anomalies]


@router.get("/anomalies/summary")
def api_anomalies_summary(
    method: str = Query("combined"),
    threshold: float = Query(2.5, ge=0.5, le=10.0),
    window_days: int = Query(30, ge=5, le=365),
    svc: AnalyticsService = Depends(get_analytics_service),
    _rate: None = Depends(rate_limit("analysis")),
):
    try:
        return svc.get_anomalies_summary(method, threshold, window_days)
    except AnalyticsServiceError as exc:
        raise _map_service_error(exc) from exc


# ── Daily Anomalies (NEW) ─────────────────────────────────────────────────────

@router.get("/anomalies/daily")
def api_daily_anomalies(
    window_days: int = Query(30, ge=7, le=365),
    svc: AnalyticsService = Depends(get_analytics_service),
    _rate: None = Depends(rate_limit("analysis")),
):
    """获取每日费用异常及根因贡献者。"""
    try:
        return svc.get_daily_anomalies(window_days=window_days)
    except AnalyticsServiceError as exc:
        raise _map_service_error(exc) from exc


@router.get("/anomalies/spike-pattern")
def api_spike_pattern(
    lookback_days: int = Query(14, ge=7, le=90),
    svc: AnalyticsService = Depends(get_analytics_service),
    _rate: None = Depends(rate_limit("analysis")),
):
    """检查是否存在突增突降模式。"""
    try:
        return svc.get_spike_pattern(lookback_days=lookback_days)
    except AnalyticsServiceError as exc:
        raise _map_service_error(exc) from exc


@router.get("/anomalies/dashboard-summary")
def api_anomalies_dashboard_summary(
    window_days: int = Query(30, ge=7, le=365),
    svc: AnalyticsService = Depends(get_analytics_service),
    _rate: None = Depends(rate_limit("analysis")),
):
    """Dashboard 异常摘要。"""
    try:
        return svc.get_anomaly_summary_for_dashboard(window_days=window_days)
    except AnalyticsServiceError as exc:
        raise _map_service_error(exc) from exc
