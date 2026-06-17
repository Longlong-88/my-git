"""预算相关查询：总览、详情、告警历史、消耗曲线。"""

import pandas as pd

from src.core.database import Database


def get_budget_overview(db: Database) -> pd.DataFrame:
    """All budgets with computed spend percentage and status."""
    rows = db.fetch_all("""
        SELECT b.*,
               CASE WHEN b.monthly_limit_rmb > 0
                    THEN ROUND(b.current_spend_rmb / b.monthly_limit_rmb * 100, 1)
                    ELSE 0 END as spend_pct,
               CASE WHEN b.enabled = 0 THEN 'disabled'
                    WHEN b.current_spend_rmb >= b.monthly_limit_rmb * b.critical_pct / 100.0
                         AND b.monthly_limit_rmb > 0 THEN 'critical'
                    WHEN b.current_spend_rmb >= b.monthly_limit_rmb * b.warning_pct / 100.0
                         AND b.monthly_limit_rmb > 0 THEN 'warning'
                    ELSE 'ok' END as status
        FROM budgets b
        ORDER BY b.project_name IS NULL DESC, b.project_name, b.name
    """)
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame([dict(r) for r in rows])
    return df.astype(object).where(df.notna(), None)


def get_budget_detail(db: Database, budget_id: int) -> dict | None:
    """Full budget detail including burn rate computations."""
    from src.monitoring.budget_manager import get_budget_burn_rate
    budget = db.get_budget(budget_id)
    if not budget:
        return None
    burn = get_budget_burn_rate(db, budget_id)
    return {**dict(budget), **burn}


def get_budget_alert_history(db: Database, budget_id: int | None = None,
                              alert_level: str | None = None,
                              limit: int = 50) -> pd.DataFrame:
    """Recent alert log entries with optional filters."""
    rows = db.get_alert_log(budget_id=budget_id, alert_level=alert_level, limit=limit)
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame([dict(r) for r in rows])


def get_daily_spend_current_month(db: Database,
                                   project_name: str | None = None) -> pd.DataFrame:
    """Daily spend for the current month with cumulative column for burn-down chart."""
    from datetime import date
    month_start = date.today().replace(day=1).isoformat()
    conditions = ["DATE(cs.created_at) >= ?"]
    params = [month_start]
    if project_name:
        conditions.append("s.project_name = ?")
        params.append(project_name)
    where = "WHERE " + " AND ".join(conditions)

    rows = db.fetch_all(f"""
        SELECT DATE(cs.created_at) as date,
               COALESCE(SUM(cs.total_cost_rmb), 0) as daily_cost,
               COUNT(*) as session_count
        FROM cost_summaries cs
        LEFT JOIN sessions s ON s.id = cs.session_id
        {where}
        GROUP BY DATE(cs.created_at)
        ORDER BY date ASC
    """, params)
    if not rows:
        return pd.DataFrame(columns=["date", "daily_cost", "cumulative_cost", "session_count"])
    data = [{"date": r["date"], "daily_cost": round(r["daily_cost"], 6),
             "session_count": r["session_count"]} for r in rows]
    cumulative = 0.0
    for d in data:
        cumulative += d["daily_cost"]
        d["cumulative_cost"] = round(cumulative, 6)
    return pd.DataFrame(data)
