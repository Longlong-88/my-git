"""模型路由 API 端点 — 复杂度评分、模型推荐、
路由决策、统计信息和日志。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from src.analysis.model_router import (
    get_routing_stats,
    log_routing_decision,
    recommend_model,
    score_complexity,
)
from src.api.dependencies import get_current_user, get_db
from src.core.database import Database
from src.core.rate_limiter import rate_limit
from src.schemas.model_router import (
    ComplexityScoreRequest,
    ComplexityScoreResponse,
    RecommendModelRequest,
    RecommendModelResponse,
    RouteRequest,
    RouteResponse,
    RouterLogEntry,
    RoutingStatsResponse,
)

router = APIRouter()


@router.post("/model-router/score", response_model=ComplexityScoreResponse)
def api_score_complexity(
    body: ComplexityScoreRequest,
    current_user=Depends(get_current_user),
    _rate: None = Depends(rate_limit("model_router")),
):
    return score_complexity(body.prompt_text, body.tool_count)


@router.post("/model-router/recommend", response_model=RecommendModelResponse)
def api_recommend_model(
    body: RecommendModelRequest,
    current_user=Depends(get_current_user),
    _rate: None = Depends(rate_limit("model_router")),
):
    return recommend_model(body.complexity_score, body.thresholds)


@router.post("/model-router/route", response_model=RouteResponse, status_code=201)
def api_route(
    body: RouteRequest,
    db: Database = Depends(get_db),
    current_user=Depends(get_current_user),
    _rate: None = Depends(rate_limit("model_router_write")),
):
    if not body.session_id.strip():
        raise HTTPException(status_code=422, detail="session_id is required")
    try:
        scoring = score_complexity(body.prompt_text, body.tool_count)
        recommendation = recommend_model(scoring["complexity_score"], body.thresholds)
        log_routing_decision(
            db, body.session_id, body.prompt_text,
            recommendation["model"], scoring["complexity_score"],
        )
        return {
            "model": recommendation["model"],
            "complexity_score": scoring["complexity_score"],
            "reason": recommendation["reason"],
            "logged": True,
        }
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/model-router/stats", response_model=RoutingStatsResponse)
def api_routing_stats(
    db: Database = Depends(get_db),
    _rate: None = Depends(rate_limit("model_router")),
):
    """模型路由统计 — 公开端点（无需认证）。"""
    return get_routing_stats(db)


@router.get("/model-router/log", response_model=list[RouterLogEntry])
def api_router_log(
    limit: int = Query(50, ge=1, le=500),
    session_id: str | None = Query(None),
    db: Database = Depends(get_db),
    current_user=Depends(get_current_user),
    _rate: None = Depends(rate_limit("model_router")),
):
    """路由决策日志 — 需认证。"""
    return db.get_router_log(limit=limit, session_id=session_id)
