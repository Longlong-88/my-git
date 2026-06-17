"""每日趋势和聚合查询。"""

import pandas as pd

from src.core.database import Database


def get_daily_trends(db: Database, days: int = 30) -> pd.DataFrame:
    """Daily cost and token trends for the overview chart."""
    rows = db.fetch_all("""
        SELECT date, total_sessions, total_input_tokens, total_output_tokens,
               total_cost_rmb, api_cost_rmb, local_cost_rmb, dominant_model
        FROM daily_aggregates
        ORDER BY date DESC
        LIMIT ?
    """, (days,))
    if not rows:
        return pd.DataFrame(columns=[
            "date", "sessions", "input_tokens", "output_tokens",
            "total_cost", "api_cost", "local_cost", "model"
        ])
    return pd.DataFrame([{
        "date": r["date"],
        "sessions": r["total_sessions"],
        "input_tokens": r["total_input_tokens"],
        "output_tokens": r["total_output_tokens"],
        "total_cost": r["total_cost_rmb"],
        "api_cost": r["api_cost_rmb"],
        "local_cost": r["local_cost_rmb"],
        "model": r["dominant_model"],
    } for r in rows])


def get_daily_trends_date_filtered(db: Database, start_date: str | None = None,
                                    end_date: str | None = None) -> pd.DataFrame:
    """Daily cost and token trends with optional date range filter."""
    conditions = []
    params = []
    if start_date:
        conditions.append("date >= ?")
        params.append(start_date)
    if end_date:
        conditions.append("date <= ?")
        params.append(end_date)

    where = ""
    if conditions:
        where = "WHERE " + " AND ".join(conditions)

    rows = db.fetch_all(f"""
        SELECT date, total_sessions, total_input_tokens, total_output_tokens,
               total_cost_rmb, api_cost_rmb, local_cost_rmb, dominant_model,
               optimization_savings_rmb, avg_tokens_per_session
        FROM daily_aggregates
        {where}
        ORDER BY date DESC
    """, params)
    if not rows:
        return pd.DataFrame(columns=[
            "date", "sessions", "input_tokens", "output_tokens",
            "total_cost", "api_cost", "local_cost", "model",
            "optimization_savings", "avg_tokens_per_session",
        ])
    return pd.DataFrame([{
        "date": r["date"],
        "sessions": r["total_sessions"],
        "input_tokens": r["total_input_tokens"],
        "output_tokens": r["total_output_tokens"],
        "total_cost": r["total_cost_rmb"],
        "api_cost": r["api_cost_rmb"],
        "local_cost": r["local_cost_rmb"],
        "model": r["dominant_model"],
        "optimization_savings": r["optimization_savings_rmb"],
        "avg_tokens_per_session": r["avg_tokens_per_session"],
    } for r in rows])
