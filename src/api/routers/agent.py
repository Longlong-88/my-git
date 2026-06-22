"""优化代理端点 — 分析、计划、执行、追踪。"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query

from src.api.dependencies import get_agent_service, get_current_user
from src.core.rate_limiter import rate_limit
from src.schemas import (
    AgentStatsResponse,
    AgentStatusResponse,
    AnalyzeRequest,
    BottleneckReport,
    CreatePlanRequest,
    ExecuteRequest,
    ExecutionHistoryResponse,
    ExecutionResult,
    OptimizationPlan,
    PlanListResponse,
)
from src.services.agent_service import AgentService, AgentServiceError

router = APIRouter()


def _map_service_error(exc: AgentServiceError) -> HTTPException:
    """将服务层中文错误消息映射为 HTTP 状态码。"""
    msg = str(exc)
    if "未找到" in msg:
        return HTTPException(status_code=404, detail=msg)
    if "无法执行" in msg:
        return HTTPException(status_code=409, detail=msg)
    if "无效" in msg:
        return HTTPException(status_code=422, detail=msg)
    return HTTPException(status_code=422, detail=msg)


# ── Analyze ────────────────────────────────────────────────────────────────

@router.post("/agent/analyze", response_model=BottleneckReport, status_code=201)
def analyze_system(
    body: AnalyzeRequest,
    svc: AgentService = Depends(get_agent_service),
    current_user=Depends(get_current_user),
    _rate: None = Depends(rate_limit("analysis_run")),
):
    """Trigger a system bottleneck analysis.

    Collects metrics across database, cache, code structure, model selection,
    and token efficiency. Optionally uses LLM for deeper analysis.
    """
    try:
        return svc.start_analysis(use_llm=body.use_llm, llm_provider=body.llm_provider)
    except AgentServiceError as exc:
        raise _map_service_error(exc) from exc


# ── Status ─────────────────────────────────────────────────────────────────

@router.get("/agent/status", response_model=AgentStatusResponse)
def agent_status(
    svc: AgentService = Depends(get_agent_service),
    current_user=Depends(get_current_user),
    _rate: None = Depends(rate_limit("agent")),
):
    """Return the current agent status."""
    return svc.get_status()


# ── Plans ──────────────────────────────────────────────────────────────────

@router.get("/agent/plans", response_model=PlanListResponse)
def list_plans(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    status: str | None = Query(None),
    svc: AgentService = Depends(get_agent_service),
    current_user=Depends(get_current_user),
    _rate: None = Depends(rate_limit("agent")),
):
    """List optimization plans with pagination."""
    return svc.list_plans(limit=limit, offset=offset, status=status)


@router.post("/agent/plans", response_model=OptimizationPlan, status_code=201)
def create_plan(
    body: CreatePlanRequest,
    svc: AgentService = Depends(get_agent_service),
    current_user=Depends(get_current_user),
    _rate: None = Depends(rate_limit("analysis_run")),
):
    """Generate and persist an optimization plan from a bottleneck report."""
    try:
        return svc.create_plan(report=body.report, mode=body.mode)
    except AgentServiceError as exc:
        raise _map_service_error(exc) from exc


@router.get("/agent/plans/{plan_id}", response_model=OptimizationPlan)
def get_plan(
    plan_id: Annotated[int, Path(ge=1, le=2_147_483_647)],
    svc: AgentService = Depends(get_agent_service),
    current_user=Depends(get_current_user),
    _rate: None = Depends(rate_limit("agent")),
):
    """Get a plan with full details including bottlenecks and actions."""
    try:
        return svc.get_plan(plan_id)
    except AgentServiceError as exc:
        raise _map_service_error(exc) from exc


# ── Execute ────────────────────────────────────────────────────────────────

@router.post("/agent/plans/{plan_id}/execute", response_model=ExecutionResult)
def execute_plan(
    plan_id: Annotated[int, Path(ge=1, le=2_147_483_647)],
    body: ExecuteRequest,
    svc: AgentService = Depends(get_agent_service),
    current_user=Depends(get_current_user),
    _rate: None = Depends(rate_limit("agent_execute")),
):
    """Execute an optimization plan (all actions or a subset).

    - dry_run=True: simulate only, no changes applied.
    - action_ids: specific action indexes to execute (None = all).
    """
    try:
        return svc.execute_plan(
            plan_id, action_ids=body.action_ids, dry_run=body.dry_run,
        )
    except AgentServiceError as exc:
        raise _map_service_error(exc) from exc


# ── History ────────────────────────────────────────────────────────────────

@router.get("/agent/history", response_model=ExecutionHistoryResponse)
def execution_history(
    plan_id: int | None = Query(None, ge=1, le=2_147_483_647),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0, le=2_147_483_647),
    svc: AgentService = Depends(get_agent_service),
    current_user=Depends(get_current_user),
    _rate: None = Depends(rate_limit("agent")),
):
    """Get execution history, optionally filtered by plan_id."""
    return svc.get_execution_history(plan_id=plan_id, limit=limit, offset=offset)


# ── Stats ──────────────────────────────────────────────────────────────────

@router.get("/agent/stats", response_model=AgentStatsResponse)
def agent_stats(
    svc: AgentService = Depends(get_agent_service),
    current_user=Depends(get_current_user),
    _rate: None = Depends(rate_limit("agent")),
):
    """Get aggregate execution statistics."""
    return svc.get_stats()
