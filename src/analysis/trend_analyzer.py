"""成本趋势分析：方向、斜率、月度预测和项目分解。"""

from statistics import mean, stdev

import pandas as pd

from src.core.database import Database


def analyze_cost_trend(db: Database, days: int = 30) -> dict:
    """Analyze cost trend over recent days.

    Returns direction ("increasing"/"decreasing"/"stable"), daily slope (RMB/day),
    and volatility (coefficient of variation).
    """
    rows = db.fetch_all("""
        SELECT date, total_cost_rmb, total_sessions
        FROM daily_aggregates
        ORDER BY date ASC
    """)

    if len(rows) < 3:
        return {"direction": "stable", "daily_slope_rmb": 0.0, "volatility": 0.0,
                "data_points": [], "data_count": len(rows), "insufficient_data": True}

    window_rows = rows[-days:]
    costs = [r["total_cost_rmb"] for r in window_rows]
    n = len(costs)

    # Linear regression slope (ordinary least squares)
    x_mean = (n - 1) / 2
    y_mean = mean(costs)
    numerator = sum((i - x_mean) * (costs[i] - y_mean) for i in range(n))
    denominator = sum((i - x_mean) ** 2 for i in range(n))
    slope = numerator / denominator if denominator != 0 else 0.0

    if slope > 0.001:
        direction = "increasing"
    elif slope < -0.001:
        direction = "decreasing"
    else:
        direction = "stable"

    volatility = stdev(costs) / y_mean if y_mean > 0 else 0.0

    # Build actual daily data points for chart rendering
    data_points = [
        {"date": r["date"], "cost": r["total_cost_rmb"]}
        for r in window_rows
    ]

    return {
        "direction": direction,
        "daily_slope_rmb": round(slope, 6),
        "volatility": round(volatility, 4),
        "data_points": data_points,
        "data_count": n,
        "insufficient_data": False,
        "total_cost_in_window": round(sum(costs), 6),
        "avg_daily_cost": round(y_mean, 6),
    }


def project_monthly_cost(db: Database, days: int = 30) -> dict:
    """Project monthly cost based on recent trend."""
    trend = analyze_cost_trend(db, days)

    rows = db.fetch_all("""
        SELECT total_cost_rmb FROM daily_aggregates ORDER BY date DESC LIMIT ?
    """, (max(days, 7),))

    if not rows:
        return {"projected_monthly_rmb": 0.0, "confidence_low": 0.0, "confidence_high": 0.0,
                "insufficient_data": True}

    avg_daily = mean(r["total_cost_rmb"] for r in rows)
    projected = avg_daily * 30

    if len(rows) >= 7:
        daily_costs = [r["total_cost_rmb"] for r in rows]
        daily_std = stdev(daily_costs) if len(daily_costs) > 1 else 0
        confidence_low = (avg_daily - 1.96 * daily_std) * 30
        confidence_high = (avg_daily + 1.96 * daily_std) * 30
    else:
        confidence_low = projected * 0.7
        confidence_high = projected * 1.3

    return {
        "projected_monthly_rmb": round(projected, 6),
        "confidence_low": round(max(0, confidence_low), 6),
        "confidence_high": round(confidence_high, 6),
        "avg_daily_cost": round(avg_daily, 6),
        "insufficient_data": False,
        "trend_direction": trend["direction"],
    }


def analyze_project_trends(db: Database, days: int = 30) -> pd.DataFrame:
    """Per-project cost and trend analysis."""
    rows = db.fetch_all("""
        SELECT project_name, total_sessions, total_cost_rmb, estimated_cost_saved_rmb
        FROM project_tracking
        ORDER BY total_cost_rmb DESC
    """)
    if not rows:
        return pd.DataFrame()

    projects = []
    total_cost_all = sum(r["total_cost_rmb"] for r in rows)
    for r in rows:
        share = r["total_cost_rmb"] / total_cost_all if total_cost_all > 0 else 0
        projects.append({
            "project": r["project_name"],
            "total_cost": r["total_cost_rmb"],
            "sessions": r["total_sessions"],
            "cost_share": round(share, 4),
            "cost_saved": r["estimated_cost_saved_rmb"] or 0,
        })
    return pd.DataFrame(projects)


def get_cost_savings_summary(db: Database) -> dict:
    """Aggregate potential savings vs actual spend."""
    total_spend = db.fetch_one(
        "SELECT COALESCE(SUM(total_cost_rmb), 0) as total FROM cost_summaries"
    )
    total_potential = db.fetch_one(
        "SELECT COALESCE(SUM(potential_savings_rmb), 0) as total FROM optimization_log"
    )
    total_applied = db.fetch_one(
        "SELECT COALESCE(SUM(potential_savings_rmb), 0) as total "
        "FROM optimization_log WHERE was_applied = 1"
    )

    total = total_spend["total"] if total_spend else 0
    potential = total_potential["total"] if total_potential else 0
    applied = total_applied["total"] if total_applied else 0

    return {
        "total_spend_rmb": round(total, 6),
        "total_potential_savings_rmb": round(potential, 6),
        "total_applied_savings_rmb": round(applied, 6),
        "savings_rate": round(potential / total, 4) if total > 0 else 0.0,
    }
