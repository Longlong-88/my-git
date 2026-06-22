"""模型路由 API 端点 — 复杂度评分、模型推荐、
路由决策、统计信息和日志。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from src.api.dependencies import get_current_user, get_db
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


def _get_service(db=Depends(get_db)):
    from src.services.model_router_service import ModelRouterService

    return ModelRouterService(db)


@router.post("/model-router/score", response_model=ComplexityScoreResponse)
def api_score_complexity(
    body: ComplexityScoreRequest,
    svc=Depends(_get_service),
    current_user=Depends(get_current_user),
    _rate: None = Depends(rate_limit("model_router")),
):
    return svc.score(body.prompt_text, body.tool_count)


@router.post("/model-router/recommend", response_model=RecommendModelResponse)
def api_recommend_model(
    body: RecommendModelRequest,
    svc=Depends(_get_service),
    current_user=Depends(get_current_user),
    _rate: None = Depends(rate_limit("model_router")),
):
    return svc.recommend(body.complexity_score, body.thresholds)


@router.post("/model-router/route", response_model=RouteResponse, status_code=201)
def api_route(
    body: RouteRequest,
    svc=Depends(_get_service),
    current_user=Depends(get_current_user),
    _rate: None = Depends(rate_limit("model_router_write")),
):
    try:
        return svc.route(body.session_id, body.prompt_text, body.tool_count, body.thresholds)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/model-router/stats", response_model=RoutingStatsResponse)
def api_routing_stats(svc=Depends(_get_service), _rate: None = Depends(rate_limit("model_router"))):
    return svc.get_stats()


@router.get("/model-router/log", response_model=list[RouterLogEntry])
def api_router_log(
    limit: int = Query(50, ge=1, le=500),
    session_id: str | None = Query(None),
    svc=Depends(_get_service),
    current_user=Depends(get_current_user),
    _rate: None = Depends(rate_limit("model_router")),
):
    return svc.get_log(limit=limit, session_id=session_id)
