"""告警端点：历史查询和阈值/突增检查。"""

from fastapi import APIRouter, Depends, HTTPException, Query

from src.api.dependencies import get_db
from src.core.database import Database
from src.core.rate_limiter import rate_limit
from src.core.structured_logging import get_structured_logger
from src.monitoring.alerting import check_daily_spike
from src.monitoring.budget_manager import check_all_budgets
from src.schemas import (
    AlertCheckResult,
    AlertItem,
    BudgetThresholdResult,
    SpikeResult,
)

router = APIRouter()
logger = get_structured_logger("alerts")


@router.get("/alerts", response_model=list[AlertItem])
def api_alerts(
    budget_id: int | None = Query(None, ge=1, le=2_147_483_647),
    alert_level: str | None = Query(None),
    limit: int = Query(50, ge=1, le=500),
    db: Database = Depends(get_db),
    _rate: None = Depends(rate_limit("alerts")),
):
    rows = db.get_alert_log(budget_id=budget_id, alert_level=alert_level, limit=limit)
    return [AlertItem(**dict(r)) for r in rows]


@router.post("/alerts/check", response_model=AlertCheckResult)
def api_alerts_check(db: Database = Depends(get_db), _rate: None = Depends(rate_limit("alerts_check"))):
    try:
        budget_results = check_all_budgets(db)
        spike_results = check_daily_spike(db)
    except Exception as exc:
        logger.exception("告警检查失败")
        raise HTTPException(status_code=500, detail="告警检查错误") from exc
    logger.info(
        "告警检查完成（budget_alerts=%d, spike_alerts=%d）",
        len(budget_results), len(spike_results),
    )
    return AlertCheckResult(
        budgets=[BudgetThresholdResult(**b) for b in budget_results],
        spikes=[SpikeResult(**s) for s in spike_results],
    )
