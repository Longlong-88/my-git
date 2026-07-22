"""优化端点：规则 CRUD、检测日志、规则测试、自动应用、操作执行和节省统计。

所有业务逻辑（验证、种子保护、模板管理）委托给
``OptimizationService``，使路由处理函数保持精简。
"""

from typing import Annotated

from fastapi import APIRouter, Body, Depends, HTTPException, Path, Query

from src.analysis.action_executor import (
    _load_log_entry,
    batch_execute,
    execute_finding,
    get_action_by_log,
    get_action_history,
    revert_action,
)
from src.analysis.auto_apply import auto_apply_recommendations, get_auto_apply_candidates
from src.api.dependencies import get_current_user, get_db, get_optimization_service
from src.core.database import Database
from src.core.permissions import require_role
from src.core.rate_limiter import rate_limit
from src.data.queries import get_auto_apply_summary, get_savings_by_rule_type
from src.schemas import (
    BatchExecuteRequest,
    BatchExecuteResult,
    ExecuteResult,
    MessageResponse,
    OptimizationActionItem,
    OptimizationLogItem,
    RevertResult,
    RuleCreate,
    RuleItem,
    RuleTemplate,
    RuleTestResult,
    RuleUpdate,
)
from src.services.optimization_service import (
    RULE_TEMPLATES,
    OptimizationService,
    OptimizationServiceError,
)

router = APIRouter()


def _map_service_error(exc: OptimizationServiceError) -> HTTPException:
    """将服务层中文错误消息映射为 HTTP 状态码。"""
    msg = str(exc)
    if "已存在" in msg or "已被占用" in msg:
        return HTTPException(status_code=409, detail=msg)
    if "种子规则" in msg:
        return HTTPException(status_code=403, detail=msg)
    if "未找到" in msg:
        return HTTPException(status_code=404, detail=msg)
    if "严重程度" in msg:
        return HTTPException(status_code=422, detail=msg)
    return HTTPException(status_code=422, detail=msg)


# ── Read ─────────────────────────────────────────────────────────────────────

@router.get("/optimization/rules", response_model=list[RuleItem])
def api_rules(svc: OptimizationService = Depends(get_optimization_service), _rate: None = Depends(rate_limit("optimization"))):
    records = svc.list_rules()
    return [RuleItem(**r) for r in records]


@router.get("/optimization/rules/templates", response_model=list[RuleTemplate])
def api_rule_templates(_rate: None = Depends(rate_limit("optimization"))):
    return [RuleTemplate(**t) for t in RULE_TEMPLATES]


@router.get("/optimization/rules/custom")
def api_custom_rules(db: Database = Depends(get_db), _rate: None = Depends(rate_limit("optimization"))):
    from src.data.repositories.optimization_rule_repo import OptimizationRuleRepository

    max_seed_id = max(OptimizationRuleRepository.SEED_RULE_IDS)
    rows = db.fetch_all(
        "SELECT * FROM optimization_rules WHERE id > ? ORDER BY created_at DESC",
        (max_seed_id,),
    )
    return [dict(r) for r in rows]


@router.get("/optimization/rules/check-name")
def api_rule_check_name(name: str = Query(...), db: Database = Depends(get_db), _rate: None = Depends(rate_limit("optimization"))):
    row = db.get_rule_by_name(name)
    return {"exists": row is not None}


@router.get("/optimization/log", response_model=list[OptimizationLogItem])
def api_optimization_log(
    limit: int = Query(50, ge=1, le=500),
    svc: OptimizationService = Depends(get_optimization_service),
    _rate: None = Depends(rate_limit("optimization")),
):
    records = svc.get_log(limit=limit)
    return [OptimizationLogItem(**r) for r in records]


# ── Create ──────────────────────────────────────────────────────────────────

@router.post("/optimization/rules", response_model=RuleItem, status_code=201)
def api_rule_create(
    body: RuleCreate,
    svc: OptimizationService = Depends(get_optimization_service),
    _rate: None = Depends(rate_limit("optimization_write")),
):
    try:
        result = svc.create_rule(
            rule_name=body.rule_name,
            rule_type=body.rule_type,
            condition_sql=body.condition_sql,
            threshold=body.threshold,
            suggestion=body.suggestion,
            severity=body.severity,
        )
        return RuleItem(**result)
    except OptimizationServiceError as exc:
        raise _map_service_error(exc) from exc


# ── Update ──────────────────────────────────────────────────────────────────

@router.put("/optimization/rules/{rule_id}", response_model=RuleItem)
def api_rule_update(
    rule_id: Annotated[int, Path(ge=1, le=2_147_483_647)],
    body: RuleUpdate,
    svc: OptimizationService = Depends(get_optimization_service),
    _rate: None = Depends(rate_limit("optimization_write")),
):
    try:
        update_kwargs = body.model_dump(exclude_none=True)
        result = svc.update_rule(rule_id, **update_kwargs)
        return RuleItem(**result)
    except OptimizationServiceError as exc:
        raise _map_service_error(exc) from exc


# ── Delete ──────────────────────────────────────────────────────────────────

@router.delete("/optimization/rules/{rule_id}", response_model=MessageResponse)
def api_rule_delete(
    rule_id: int = Path(..., ge=1, le=2_147_483_647),
    svc: OptimizationService = Depends(get_optimization_service),
    _rate: None = Depends(rate_limit("optimization_write")),
):
    try:
        svc.delete_rule(rule_id)
        return MessageResponse(detail=f"Rule {rule_id} deleted")
    except OptimizationServiceError as exc:
        raise _map_service_error(exc) from exc


# ── Toggle ──────────────────────────────────────────────────────────────────

@router.put("/optimization/rules/{rule_id}/toggle", response_model=RuleItem)
def api_rule_toggle(
    rule_id: int = Path(..., ge=1, le=2_147_483_647),
    enabled: bool = Query(...),
    svc: OptimizationService = Depends(get_optimization_service),
    _rate: None = Depends(rate_limit("optimization_write")),
):
    try:
        result = svc.toggle_rule(rule_id, enabled)
        return RuleItem(**result)
    except OptimizationServiceError as exc:
        raise _map_service_error(exc) from exc


# ── Test ────────────────────────────────────────────────────────────────────

@router.post("/optimization/rules/test", response_model=RuleTestResult)
def api_rule_test(
    body: RuleCreate,
    svc: OptimizationService = Depends(get_optimization_service),
    _rate: None = Depends(rate_limit("optimization")),
):
    result = svc.test_rule({
        "condition_sql": body.condition_sql,
        "threshold": body.threshold,
        "suggestion": body.suggestion,
        "rule_name": body.rule_name,
        "severity": body.severity,
    })
    return RuleTestResult(**result)


# ── Savings & Auto-Apply ──────────────────────────────────────────────────


@router.get("/optimization/savings-by-type")
def api_savings_by_rule_type(db: Database = Depends(get_db), _rate: None = Depends(rate_limit("optimization"))):
    df = get_savings_by_rule_type(db)
    return df.to_dict("records") if not df.empty else []


@router.get("/optimization/auto-apply-summary")
def api_auto_apply_summary(db: Database = Depends(get_db), _rate: None = Depends(rate_limit("optimization"))):
    return get_auto_apply_summary(db)


@router.get("/optimization/auto-apply-candidates")
def api_auto_apply_candidates(
    threshold: float | None = Query(None),
    db: Database = Depends(get_db),
    _rate: None = Depends(rate_limit("optimization")),
):
    return get_auto_apply_candidates(db, threshold=threshold)


@router.post("/optimization/auto-apply")
def api_auto_apply(
    threshold: float | None = Body(None),
    dry_run: bool = Body(False),
    db: Database = Depends(get_db),
    _rate: None = Depends(rate_limit("auto_apply")),
):
    return auto_apply_recommendations(db, threshold=threshold, dry_run=dry_run)


@router.post("/optimization/log/{log_id}/mark-applied")
def api_mark_optimization_applied(log_id: int = Path(..., ge=1, le=2_147_483_647), db: Database = Depends(get_db), _rate: None = Depends(rate_limit("optimization_write"))):
    ok = db.mark_optimization_applied(log_id)
    if not ok:
        raise HTTPException(status_code=404, detail=f"日志条目 {log_id} 未找到或已应用")
    return {"id": log_id, "applied": True}


# ── 操作执行 (Action Executor) ─────────────────────────────────────────────


@router.post("/optimization/execute/{log_id}", response_model=ExecuteResult)
def api_execute_finding(
    log_id: Annotated[int, Path(ge=1, le=2_147_483_647)],
    dry_run: bool = Query(False),
    db: Database = Depends(get_db),
    _perm: None = Depends(require_role("manager")),
    _rate: None = Depends(rate_limit("optimization_write")),
):
    """执行单条检测日志对应的优化操作（真实系统变更）。"""
    entry = _load_log_entry(db, log_id)
    if entry is None:
        raise HTTPException(status_code=404, detail=f"日志条目 {log_id} 未找到")
    if entry.get("was_applied") and not dry_run:
        raise HTTPException(status_code=409, detail="该建议已执行")

    result = execute_finding(db, entry, dry_run=dry_run)
    result["log_id"] = log_id
    result["rule_name"] = entry.get("rule_name", "")
    return ExecuteResult(**result)


@router.post("/optimization/execute/{log_id}/preview", response_model=ExecuteResult)
def api_preview_execution(
    log_id: Annotated[int, Path(ge=1, le=2_147_483_647)],
    db: Database = Depends(get_db),
    _user=Depends(get_current_user),
    _rate: None = Depends(rate_limit("optimization")),
):
    """预览单条建议的执行效果（dry-run）。"""
    entry = _load_log_entry(db, log_id)
    if entry is None:
        raise HTTPException(status_code=404, detail=f"日志条目 {log_id} 未找到")

    result = execute_finding(db, entry, dry_run=True)
    result["log_id"] = log_id
    result["rule_name"] = entry.get("rule_name", "")
    return ExecuteResult(**result)


@router.post("/optimization/batch-execute", response_model=BatchExecuteResult)
def api_batch_execute(
    body: BatchExecuteRequest,
    db: Database = Depends(get_db),
    _perm: None = Depends(require_role("manager")),
    _rate: None = Depends(rate_limit("optimization_write")),
):
    """批量执行多条检测日志的优化操作。"""
    return batch_execute(db, body.log_ids, dry_run=body.dry_run)


@router.get("/optimization/actions", response_model=list[OptimizationActionItem])
def api_action_history(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Database = Depends(get_db),
    _user=Depends(get_current_user),
    _rate: None = Depends(rate_limit("optimization")),
):
    """获取优化操作历史列表。"""
    return get_action_history(db, limit=limit, offset=offset)


@router.get(
    "/optimization/actions/by-log/{log_id}",
    response_model=list[OptimizationActionItem],
)
def api_actions_by_log(
    log_id: Annotated[int, Path(ge=1, le=2_147_483_647)],
    db: Database = Depends(get_db),
    _user=Depends(get_current_user),
    _rate: None = Depends(rate_limit("optimization")),
):
    """查询某条检测日志关联的所有操作。"""
    return get_action_by_log(log_id, db)


@router.post("/optimization/actions/{action_id}/revert", response_model=RevertResult)
def api_revert_action(
    action_id: Annotated[int, Path(ge=1, le=2_147_483_647)],
    db: Database = Depends(get_db),
    _perm: None = Depends(require_role("manager")),
    _rate: None = Depends(rate_limit("optimization_write")),
):
    """回滚一条已执行的优化操作。"""
    result = revert_action(db, action_id)
    if result["status"] == "not_found":
        raise HTTPException(status_code=404, detail=f"操作 {action_id} 未找到")
    return result
