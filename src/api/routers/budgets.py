"""预算端点：完整 CRUD + 消耗率 + 总览 + 每日支出。"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query

from src.api.dependencies import get_current_user, get_db
from src.core.database import Database
from src.core.permissions import require_role
from src.core.rate_limiter import rate_limit
from src.core.structured_logging import get_structured_logger
from src.data.queries import get_budget_overview, get_daily_spend_current_month
from src.monitoring.budget_manager import (
    delete_budget,
    ensure_global_budget,
    get_all_budgets,
    get_budget,
    get_budget_burn_rate,
    toggle_budget_enabled,
    upsert_budget,
)
from src.schemas import BudgetCreate, BudgetDetail, BudgetItem, BudgetToggle, MessageResponse

router = APIRouter()
logger = get_structured_logger("budgets")


# ── Overview + daily spend (must be before /budgets/{budget_id}) ──────────

@router.get("/budgets/overview")
def api_budget_overview(db: Database = Depends(get_db), _user=Depends(get_current_user), _rate: None = Depends(rate_limit("budgets"))):
    df = get_budget_overview(db)
    return df.to_dict("records") if not df.empty else []


@router.get("/budgets/daily-spend")
def api_daily_spend_current_month(
    project_name: str | None = Query(None),
    db: Database = Depends(get_db),
    _user=Depends(get_current_user),
    _rate: None = Depends(rate_limit("budgets")),
):
    df = get_daily_spend_current_month(db, project_name=project_name)
    return df.to_dict("records") if not df.empty else []


@router.post("/budgets/ensure-global")
def api_ensure_global_budget(db: Database = Depends(get_db), _perm: None = Depends(require_role("manager")), _rate: None = Depends(rate_limit("budgets"))):
    bid = ensure_global_budget(db)
    return {"budget_id": bid}


# ── CRUD ───────────────────────────────────────────────────────────────────

@router.get("/budgets", response_model=list[BudgetItem])
def api_budgets(db: Database = Depends(get_db), _user=Depends(get_current_user), _rate: None = Depends(rate_limit("budgets"))):
    return [BudgetItem(**b) for b in get_all_budgets(db)]


@router.post("/budgets", response_model=BudgetItem, status_code=201)
def api_budget_upsert(body: BudgetCreate, db: Database = Depends(get_db), _perm: None = Depends(require_role("manager")), _rate: None = Depends(rate_limit("budgets"))):
    bid = upsert_budget(
        db,
        name=body.name,
        project_name=body.project_name,
        monthly_limit=body.monthly_limit,
        warning_pct=body.warning_pct,
        critical_pct=body.critical_pct,
        enabled=body.enabled,
        notification_channels=body.notification_channels,
    )
    budget = get_budget(db, bid)
    if budget is None:
        logger.error("预算查找失败（upsert 后，id=%d）", bid)
        raise HTTPException(status_code=500, detail="预算创建失败 -- 数据不一致")
    logger.info("预算已创建/更新（id=%d, name=%s, monthly_limit=%.2f）", bid, body.name, body.monthly_limit)
    return BudgetItem(**budget)


@router.get("/budgets/{budget_id}", response_model=BudgetDetail)
def api_budget_detail(budget_id: Annotated[int, Path(ge=1, le=2_147_483_647)], db: Database = Depends(get_db), _user=Depends(get_current_user), _rate: None = Depends(rate_limit("budgets"))):
    try:
        budget = get_budget(db, budget_id)
    except Exception as exc:
        logger.exception("获取预算失败（id=%d）", budget_id)
        raise HTTPException(status_code=500, detail="数据库错误") from exc
    if budget is None:
        raise HTTPException(status_code=404, detail=f"预算 {budget_id} 未找到")
    burn = get_budget_burn_rate(db, budget_id)
    return BudgetDetail(**{**budget, **burn})


@router.delete("/budgets/{budget_id}", response_model=MessageResponse)
def api_budget_delete(budget_id: Annotated[int, Path(ge=1, le=2_147_483_647)], db: Database = Depends(get_db), _perm: None = Depends(require_role("manager")), _rate: None = Depends(rate_limit("budgets"))):
    if not delete_budget(db, budget_id):
        raise HTTPException(status_code=404, detail=f"预算 {budget_id} 未找到")
    logger.info("预算已删除（id=%d）", budget_id)
    return MessageResponse(detail=f"Budget {budget_id} deleted")


@router.put("/budgets/{budget_id}/toggle", response_model=BudgetItem)
def api_budget_toggle(budget_id: Annotated[int, Path(ge=1, le=2_147_483_647)], body: BudgetToggle, db: Database = Depends(get_db), _perm: None = Depends(require_role("manager")), _rate: None = Depends(rate_limit("budgets"))):
    if not toggle_budget_enabled(db, budget_id, body.enabled):
        raise HTTPException(status_code=404, detail=f"预算 {budget_id} 未找到")
    budget = get_budget(db, budget_id)
    if budget is None:
        logger.error("预算查找失败（toggle 后，id=%d）", budget_id)
        raise HTTPException(status_code=500, detail="预算切换失败 -- 数据不一致")
    logger.info("预算已切换（id=%d, enabled=%s）", budget_id, body.enabled)
    return BudgetItem(**budget)
