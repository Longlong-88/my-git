"""周期对比分析：日环比、周环比、月环比。"""

from datetime import date, timedelta

from src.core.database import Database

METRIC_COLUMNS = {
    "cost": "total_cost_rmb",
    "tokens": "total_input_tokens + total_output_tokens",
    "sessions": "1",
}


def _fetch_period_summary(db: Database, start_date: str, end_date: str,
                          metric: str, group_by: str) -> dict:
    """Fetch aggregated metric for a date range, grouped by group_by."""
    metric_col = METRIC_COLUMNS.get(metric, METRIC_COLUMNS["cost"])

    if group_by == "model":
        group_col = "cs.model"
    elif group_by == "project":
        group_col = "cs.project_name"
    else:  # overall
        group_col = "'overall'"

    key_col = group_col.replace("cs.", "COALESCE(cs.", 1) + ", '(none)')" if group_by == "project" else group_col

    rows = db.fetch_all(f"""
        SELECT {key_col} as group_key,
               COALESCE(SUM({metric_col}), 0) as metric_value,
               COUNT(DISTINCT cs.session_id) as session_count
        FROM cost_summaries cs
        LEFT JOIN sessions s ON s.id = cs.session_id
        WHERE DATE(s.started_at) BETWEEN ? AND ?
        GROUP BY {group_col}
        ORDER BY metric_value DESC
    """, (start_date, end_date))

    return {r["group_key"] or "(none)" if group_by != "overall" else "overall":
            {"metric_value": r["metric_value"], "session_count": r["session_count"]}
            for r in rows}


def _build_comparison(current: dict, previous: dict) -> list[dict]:
    """Merge current and previous period data into comparison list."""
    all_keys = sorted(set(current.keys()) | set(previous.keys()))
    results = []
    for key in all_keys:
        cur_val = current.get(key, {}).get("metric_value", 0)
        prev_val = previous.get(key, {}).get("metric_value", 0)
        abs_change = round(cur_val - prev_val, 6)

        if prev_val == 0 and cur_val == 0:
            pct_change = None
            direction = "no_data"
        elif prev_val == 0:
            pct_change = None
            direction = "new"
        elif abs(abs_change) < 0.000001:
            pct_change = 0.0
            direction = "stable"
        else:
            pct_change = round(abs_change / prev_val * 100, 2)
            direction = "up" if abs_change > 0 else "down"

        results.append({
            "group_key": key,
            "current_period_value": round(cur_val, 6),
            "previous_period_value": round(prev_val, 6),
            "absolute_change": abs_change,
            "percentage_change": pct_change,
            "direction": direction,
        })
    results.sort(key=lambda r: -abs(r["absolute_change"]))
    return results


def compare_day_over_day(db: Database, metric: str = "cost") -> list[dict]:
    """Compare yesterday vs day before yesterday."""
    today = date.today()
    yesterday = today - timedelta(days=1)
    day_before = today - timedelta(days=2)
    current = _fetch_period_summary(db, str(yesterday), str(yesterday), metric, "model")
    previous = _fetch_period_summary(db, str(day_before), str(day_before), metric, "model")
    return _build_comparison(current, previous)


def compare_week_over_week(db: Database, metric: str = "cost") -> list[dict]:
    """Compare this week (Mon-Sun) vs last week."""
    today = date.today()
    this_monday = today - timedelta(days=today.weekday())
    this_sunday = this_monday + timedelta(days=6)
    last_monday = this_monday - timedelta(days=7)
    last_sunday = this_sunday - timedelta(days=7)
    current = _fetch_period_summary(db, str(this_monday), str(this_sunday), metric, "model")
    previous = _fetch_period_summary(db, str(last_monday), str(last_sunday), metric, "model")
    return _build_comparison(current, previous)


def compare_month_over_month(db: Database, metric: str = "cost") -> list[dict]:
    """Compare this month (1st-today) vs the equivalent days of last month."""
    today = date.today()
    this_month_start = today.replace(day=1)
    days_in = today.day
    if today.month == 1:
        last_month_start = date(today.year - 1, 12, 1)
        last_month_end = date(today.year - 1, 12, days_in)
    else:
        last_month_start = date(today.year, today.month - 1, 1)
        last_month_end = date(today.year, today.month - 1, min(days_in, 28))
    current = _fetch_period_summary(db, str(this_month_start), str(today), metric, "model")
    previous = _fetch_period_summary(db, str(last_month_start), str(last_month_end), metric, "model")
    return _build_comparison(current, previous)


def compare_custom_periods(db: Database, current_start: str, current_end: str,
                           previous_start: str, previous_end: str,
                           group_by: str = "model") -> list[dict]:
    """Flexible period comparison with custom date ranges."""
    current = _fetch_period_summary(db, current_start, current_end, "cost", group_by)
    previous = _fetch_period_summary(db, previous_start, previous_end, "cost", group_by)
    return _build_comparison(current, previous)


def compare_periods(db: Database, period: str = "week", metric: str = "cost",
                    group_by: str = "model") -> list[dict]:
    """Convenience dispatcher for period comparison."""
    if period == "day":
        return compare_day_over_day(db, metric)
    elif period == "week":
        return compare_week_over_week(db, metric)
    elif period == "month":
        return compare_month_over_month(db, metric)
    return []
