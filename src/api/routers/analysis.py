"""分析端点：建议、趋势、异常、路由和复杂度评分。"""

from fastapi import APIRouter, Body, Depends, HTTPException, Query

from src.analysis.anomaly_detector import detect_all_anomalies
from src.analysis.model_router import get_routing_stats, recommend_model, score_complexity
from src.analysis.recommendations import generate_recommendations, get_savings_potential
from src.analysis.rule_engine import run_analysis_cycle
from src.analysis.trend_analyzer import (
    analyze_cost_trend,
    analyze_project_trends,
    get_cost_savings_summary,
    project_monthly_cost,
)
from src.api.dependencies import get_current_user, get_db
from src.core.database import Database
from src.core.rate_limiter import rate_limit
from src.core.structured_logging import get_structured_logger
from src.data.queries import get_router_log, get_savings_trend

router = APIRouter()
logger = get_structured_logger("analysis")


@router.get("/analysis/recommendations")
def api_recommendations(db: Database = Depends(get_db), current_user=Depends(get_current_user), _rate: None = Depends(rate_limit("analysis"))):
    return generate_recommendations(db)


@router.get("/analysis/savings-potential")
def api_savings_potential(db: Database = Depends(get_db), current_user=Depends(get_current_user), _rate: None = Depends(rate_limit("analysis"))):
    return get_savings_potential(db)


@router.get("/analysis/cost-trend")
def api_cost_trend(days: int = Query(30, ge=3, le=365), db: Database = Depends(get_db), current_user=Depends(get_current_user), _rate: None = Depends(rate_limit("analysis"))):
    return analyze_cost_trend(db, days=days)


@router.get("/analysis/monthly-projection")
def api_monthly_projection(days: int = Query(30, ge=7, le=365), db: Database = Depends(get_db), current_user=Depends(get_current_user), _rate: None = Depends(rate_limit("analysis"))):
    return project_monthly_cost(db, days=days)


@router.get("/analysis/project-trends")
def api_project_trends(days: int = Query(30, ge=3, le=365), db: Database = Depends(get_db), current_user=Depends(get_current_user), _rate: None = Depends(rate_limit("analysis"))):
    df = analyze_project_trends(db, days=days)
    return df.to_dict("records") if not df.empty else []


@router.get("/analysis/savings-summary")
def api_savings_summary(db: Database = Depends(get_db), current_user=Depends(get_current_user), _rate: None = Depends(rate_limit("analysis"))):
    return get_cost_savings_summary(db)


@router.get("/analysis/savings-trend")
def api_savings_trend(days: int = Query(30, ge=1, le=365), db: Database = Depends(get_db), current_user=Depends(get_current_user), _rate: None = Depends(rate_limit("analysis"))):
    df = get_savings_trend(db, days=days)
    return df.to_dict("records") if not df.empty else []


@router.get(
    "/analysis/routing-stats",
    deprecated=True,
    summary="[Deprecated] Use GET /model-router/stats instead",
)
def api_routing_stats(db: Database = Depends(get_db), current_user=Depends(get_current_user), _rate: None = Depends(rate_limit("analysis"))):
    return get_routing_stats(db)


@router.get(
    "/analysis/router-log",
    deprecated=True,
    summary="[Deprecated] Use GET /model-router/log instead",
)
def api_router_log(limit: int = Query(50, ge=1, le=500), db: Database = Depends(get_db), current_user=Depends(get_current_user), _rate: None = Depends(rate_limit("analysis"))):
    df = get_router_log(db, limit=limit)
    return df.to_dict("records") if not df.empty else []


@router.post("/analysis/run-cycle")
def api_run_analysis_cycle(db: Database = Depends(get_db), current_user=Depends(get_current_user), _rate: None = Depends(rate_limit("analysis_run"))):
    try:
        result = run_analysis_cycle(db)
        logger.info("分析周期完成（异常数=%d）", result.get("anomalies_found", 0))
        return result
    except Exception as exc:
        logger.exception("分析周期失败")
        raise HTTPException(status_code=500, detail=f"分析周期错误：{exc}") from exc


@router.get("/analysis/anomalies")
def api_anomalies(
    threshold: float = Query(2.5, ge=1.0, le=5.0),
    window_days: int = Query(30, ge=5, le=90),
    db: Database = Depends(get_db),
    current_user=Depends(get_current_user),
    _rate: None = Depends(rate_limit("analysis")),
):
    return detect_all_anomalies(db, threshold=threshold, window_days=window_days)


@router.post("/analysis/score-complexity")
def api_score_complexity(
    prompt_text: str = Body(...),
    tool_count: int = Body(0),
    current_user=Depends(get_current_user),
    _rate: None = Depends(rate_limit("analysis")),
):
    return score_complexity(prompt_text, tool_count)


@router.post("/analysis/recommend-model")
def api_recommend_model(
    complexity_score: float = Body(...),
    thresholds: dict | None = Body(None),
    current_user=Depends(get_current_user),
    _rate: None = Depends(rate_limit("analysis")),
):
    return recommend_model(complexity_score, thresholds)
