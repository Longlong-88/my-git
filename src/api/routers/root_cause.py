"""根因分析 API 端点。"""

from fastapi import APIRouter, Depends, HTTPException, Query

from src.api.dependencies import get_root_cause_service
from src.core.rate_limiter import rate_limit
from src.schemas.root_cause import (
    RCAFeedbackRequest,
    RCAResult,
    RCATriggerRequest,
)
from src.services.root_cause_service import RootCauseService, RootCauseServiceError

router = APIRouter()


def _map_service_error(exc: RootCauseServiceError) -> HTTPException:
    return HTTPException(status_code=422, detail=str(exc))


@router.post("/root-cause/trigger", response_model=RCAResult, status_code=201)
def trigger_rca(
    req: RCATriggerRequest,
    svc: RootCauseService = Depends(get_root_cause_service),
    _rate: None = Depends(rate_limit("rca_trigger")),
):
    """触发根因分析 — 对指定会话执行数据收集、规则模式匹配和可选的 LLM 深度分析。"""
    try:
        return svc.trigger_analysis(
            session_ids=req.session_ids,
            anomaly_data=req.anomaly_data,
            use_llm=req.use_llm,
            llm_provider=req.llm_provider,
        )
    except RootCauseServiceError as exc:
        raise _map_service_error(exc) from exc


@router.get("/root-cause/history")
def list_rca_history(
    limit: int = Query(20, ge=1, le=100, description="每页条数"),
    offset: int = Query(0, ge=0, description="偏移量"),
    severity: str | None = Query(None, description="按严重程度筛选"),
    trigger_type: str | None = Query(None, description="按触发类型筛选"),
    svc: RootCauseService = Depends(get_root_cause_service),
    _rate: None = Depends(rate_limit("rca")),
):
    """列出根因分析历史记录，支持分页和筛选。"""
    try:
        return svc.list_analyses(
            limit=limit, offset=offset, severity=severity, trigger_type=trigger_type,
        )
    except RootCauseServiceError as exc:
        raise _map_service_error(exc) from exc


@router.get("/root-cause/{analysis_id}", response_model=RCAResult)
def get_rca_detail(
    analysis_id: int,
    svc: RootCauseService = Depends(get_root_cause_service),
    _rate: None = Depends(rate_limit("rca")),
):
    """获取指定根因分析的完整详情，包含所有证据和模式匹配结果。"""
    try:
        return svc.get_analysis(analysis_id)
    except RootCauseServiceError as exc:
        raise _map_service_error(exc) from exc


@router.post("/root-cause/{analysis_id}/feedback", response_model=RCAResult)
def submit_rca_feedback(
    analysis_id: int,
    req: RCAFeedbackRequest,
    svc: RootCauseService = Depends(get_root_cause_service),
    _rate: None = Depends(rate_limit("rca")),
):
    """提交根因分析的反馈 (有帮助 / 无帮助)。"""
    try:
        return svc.submit_feedback(analysis_id, req.feedback, req.note)
    except RootCauseServiceError as exc:
        raise _map_service_error(exc) from exc
