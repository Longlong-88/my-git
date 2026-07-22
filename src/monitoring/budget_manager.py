"""预算 CRUD、支出追踪、阈值检查和消耗率计算。"""

from datetime import datetime

from src.analysis.settings_loader import get_budgets_config
from src.core.database import Database


def upsert_budget(db: Database, name: str, project_name: str | None = None,
                  monthly_limit: float = 100.0, warning_pct: float = 80.0,
                  critical_pct: float = 100.0, enabled: bool = True,
                  notification_channels: str = "console") -> int:
    db.upsert_budget(
        name=name, project_name=project_name, monthly_limit=monthly_limit,
        warning_pct=warning_pct, critical_pct=critical_pct, enabled=enabled,
        notification_channels=notification_channels,
    )
    # lastrowid is 0 for UPDATE (ON CONFLICT); resolve by name
    row = db.get_budget_by_name(name)
    return row["id"] if row else 0


def get_all_budgets(db: Database) -> list[dict]:
    """获取所有预算，包含最新支出数据。

    使用单次批量 UPDATE 替代逐条 update_budget_spend 调用，消除 N+1 查询。
    """
    db.batch_update_all_budget_spends()
    rows = db.get_all_budgets()
    results: list[dict] = []
    for r in rows:
        d = dict(r)
        limit = d["monthly_limit_rmb"]
        spend = d["current_spend_rmb"]
        d["spend_pct"] = round((spend / limit * 100) if limit > 0 else 0, 1)
        d["status"] = _compute_status(
            spend, limit, d["warning_pct"], d["critical_pct"], d["enabled"]
        )
        results.append(d)
    return results


def get_budget(db: Database, budget_id: int) -> dict | None:
    row = db.get_budget(budget_id)
    if not row:
        return None
    d = dict(row)
    limit = d["monthly_limit_rmb"]
    spend = d["current_spend_rmb"]
    d["spend_pct"] = round((spend / limit * 100) if limit > 0 else 0, 1)
    d["status"] = _compute_status(
        spend, limit, d["warning_pct"], d["critical_pct"], d["enabled"]
    )
    return d


def delete_budget(db: Database, budget_id: int) -> bool:
    return db.delete_budget(budget_id)


def update_budget_spend(db: Database, budget_name: str) -> dict:
    db.update_budget_spend(budget_name)
    row = db.get_budget_by_name(budget_name)
    d = dict(row) if row else {}
    limit = d.get("monthly_limit_rmb", 0)
    spend = d.get("current_spend_rmb", 0)
    d["spend_pct"] = round((spend / limit * 100) if limit > 0 else 0, 1)
    d["status"] = _compute_status(
        spend, limit, d.get("warning_pct", 80), d.get("critical_pct", 100),
        d.get("enabled", True),
    )
    return d


def check_budget_thresholds(db: Database, budget_name: str) -> dict:
    budget = update_budget_spend(db, budget_name)
    return {
        "budget_name": budget.get("name", budget_name),
        "status": budget.get("status", "ok"),
        "spend_pct": budget.get("spend_pct", 0),
        "current_spend": budget.get("current_spend_rmb", 0),
        "monthly_limit": budget.get("monthly_limit_rmb", 0),
    }


def check_all_budgets(db: Database) -> list[dict]:
    """检查所有启用的预算阈值 — 批量更新支出后统一查询，消除 N+1。"""
    db.batch_update_all_budget_spends()
    rows = db.get_all_budgets()
    results: list[dict] = []
    for r in rows:
        if not r["enabled"]:
            continue
        limit = r["monthly_limit_rmb"]
        spend = r["current_spend_rmb"]
        spend_pct = (spend / limit * 100) if limit > 0 else 0
        status = _compute_status(
            spend, limit, r["warning_pct"], r["critical_pct"], True
        )
        results.append({
            "budget_name": r["name"],
            "status": status,
            "spend_pct": round(spend_pct, 1),
            "current_spend": spend,
            "monthly_limit": limit,
        })
    return results


def ensure_global_budget(db: Database) -> int | None:
    config = get_budgets_config()
    if not config.get("auto_create_global_budget", True):
        return None
    existing = db.get_budget_by_name("global")
    if existing:
        budget_id: int | None = existing["id"]
        return budget_id
    return db.upsert_budget(
        name="global",
        project_name=None,
        monthly_limit=config.get("default_monthly_limit_rmb", 100.0),
        warning_pct=config.get("default_warning_pct", 80.0),
        critical_pct=config.get("default_critical_pct", 100.0),
        enabled=True,
        notification_channels="console",
    )


def get_budget_burn_rate(db: Database, budget_id: int) -> dict:
    budget = get_budget(db, budget_id)
    if not budget:
        return {}
    period_start = budget.get("period_start", "")
    period_end = budget.get("period_end", "")
    limit = budget.get("monthly_limit_rmb", 0)

    today = datetime.now().strftime("%Y-%m-%d")
    today_dt = datetime.strptime(today, "%Y-%m-%d")
    ps_dt = datetime.strptime(period_start, "%Y-%m-%d") if period_start else today_dt
    pe_dt = datetime.strptime(period_end, "%Y-%m-%d") if period_end else today_dt

    days_in_period = max((pe_dt - ps_dt).days + 1, 1)
    days_elapsed = max((today_dt - ps_dt).days + 1, 1)
    days_remaining = max(days_in_period - days_elapsed, 0)

    current_spend = budget.get("current_spend_rmb", 0)
    daily_burn = current_spend / days_elapsed if days_elapsed > 0 else 0
    projected_monthly = daily_burn * days_in_period
    ideal_daily_burn = limit / days_in_period if days_in_period > 0 else 0

    if limit > 0:
        if projected_monthly <= limit:
            burn_status = "on_track"
        elif projected_monthly <= limit * 1.2:
            burn_status = "slightly_over"
        else:
            burn_status = "significantly_over"
    else:
        burn_status = "unlimited"

    return {
        "daily_burn": round(daily_burn, 4),
        "projected_monthly": round(projected_monthly, 4),
        "days_elapsed": days_elapsed,
        "days_remaining": days_remaining,
        "ideal_daily_burn": round(ideal_daily_burn, 4),
        "burn_status": burn_status,
    }


def toggle_budget_enabled(db: Database, budget_id: int, enabled: bool) -> bool:
    return db.toggle_budget_enabled(budget_id, enabled)


def _compute_status(spend: float, limit: float, warning_pct: float,
                    critical_pct: float, enabled: bool) -> str:
    if not enabled:
        return "disabled"
    if limit <= 0:
        return "ok"
    pct = spend / limit * 100
    if pct >= critical_pct:
        return "critical"
    if pct >= warning_pct:
        return "warning"
    return "ok"
