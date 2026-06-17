"""多维度成本归因：模型×项目交叉表、工具类型、时段、星期、会话时长分桶、周聚合。"""

from datetime import datetime, time

import pandas as pd

from src.core.database import Database

DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

TIME_BUCKETS = [
    ("morning", time(6, 0), time(12, 0)),
    ("afternoon", time(12, 0), time(18, 0)),
    ("evening", time(18, 0), time(23, 59, 59)),
    ("night", time(0, 0), time(6, 0)),
]

DURATION_BUCKETS = [
    ("short", 0, 10),
    ("medium", 10, 60),
    ("long", 60, float("inf")),
]


def attribute_cost_by_model_project(db: Database) -> pd.DataFrame:
    """Cross-tabulation: cost by model x project."""
    rows = db.fetch_all("""
        SELECT model, project_name, COUNT(*) as session_count,
               COALESCE(SUM(total_cost_rmb), 0) as total_cost_rmb
        FROM cost_summaries
        GROUP BY model, project_name
        ORDER BY total_cost_rmb DESC
    """)
    if not rows:
        return pd.DataFrame(columns=["model", "project", "session_count", "total_cost_rmb", "pct_of_total"])

    total = sum(r["total_cost_rmb"] for r in rows)
    return pd.DataFrame([{
        "model": r["model"],
        "project": r["project_name"] or "(none)",
        "session_count": r["session_count"],
        "total_cost_rmb": round(r["total_cost_rmb"], 6),
        "pct_of_total": round(r["total_cost_rmb"] / total * 100, 2) if total > 0 else 0.0,
    } for r in rows])


def attribute_cost_by_tool_type(db: Database) -> list[dict]:
    """Aggregate cost estimates by tool type from tool_events."""
    rows = db.fetch_all("""
        SELECT tool_name, COUNT(*) as call_count,
               SUM(estimated_input_tokens) as total_in_tokens,
               SUM(estimated_result_tokens) as total_out_tokens
        FROM tool_events
        GROUP BY tool_name
        ORDER BY call_count DESC
    """)
    if not rows:
        return []

    total_tokens = sum(r["total_in_tokens"] + r["total_out_tokens"] for r in rows)
    results = []
    for r in rows:
        tok = r["total_in_tokens"] + r["total_out_tokens"]
        est_cost = round(tok * 0.002 / 1000, 6)
        results.append({
            "tool_name": r["tool_name"],
            "call_count": r["call_count"],
            "est_tokens": tok,
            "est_cost_rmb": est_cost,
            "pct": round(tok / total_tokens * 100, 2) if total_tokens > 0 else 0.0,
        })
    results.sort(key=lambda x: -x["est_cost_rmb"])
    return results


def attribute_cost_by_time_of_day(db: Database) -> list[dict]:
    """Bucket costs by time-of-day: morning, afternoon, evening, night."""
    rows = db.fetch_all("""
        SELECT s.id, s.started_at, cs.total_cost_rmb
        FROM sessions s
        LEFT JOIN cost_summaries cs ON cs.session_id = s.id
        WHERE s.started_at IS NOT NULL
    """)
    if not rows:
        return []

    buckets = {b[0]: {"session_count": 0, "total_cost_rmb": 0.0} for b in TIME_BUCKETS}
    skipped = 0
    total_cost = 0.0

    for r in rows:
        try:
            dt = datetime.fromisoformat(r["started_at"].replace("Z", "+00:00"))
        except (ValueError, AttributeError):
            skipped += 1
            continue
        t = dt.time()
        cost = r["total_cost_rmb"] or 0.0
        total_cost += cost
        for bucket_name, start, end in TIME_BUCKETS:
            if start <= t <= end or (bucket_name == "night" and (t >= time(0, 0) and t < time(6, 0))):
                buckets[bucket_name]["session_count"] += 1
                buckets[bucket_name]["total_cost_rmb"] += cost
                break

    return [
        {
            "bucket": name,
            "session_count": data["session_count"],
            "total_cost_rmb": round(data["total_cost_rmb"], 6),
            "pct": round(data["total_cost_rmb"] / total_cost * 100, 2) if total_cost > 0 else 0.0,
        }
        for name, data in buckets.items()
    ]


def attribute_cost_by_day_of_week(db: Database) -> list[dict]:
    """Bucket costs by day of week (Monday=0 .. Sunday=6)."""
    rows = db.fetch_all("""
        SELECT s.started_at, cs.total_cost_rmb
        FROM sessions s
        LEFT JOIN cost_summaries cs ON cs.session_id = s.id
        WHERE s.started_at IS NOT NULL
    """)
    if not rows:
        return []

    dow = {i: {"session_count": 0, "total_cost_rmb": 0.0} for i in range(7)}
    total_cost = 0.0

    for r in rows:
        try:
            dt = datetime.fromisoformat(r["started_at"].replace("Z", "+00:00"))
        except (ValueError, AttributeError):
            continue
        cost = r["total_cost_rmb"] or 0.0
        total_cost += cost
        d = dt.weekday()
        dow[d]["session_count"] += 1
        dow[d]["total_cost_rmb"] += cost

    return [
        {
            "day_name": DAY_NAMES[i],
            "day_index": i,
            "session_count": data["session_count"],
            "total_cost_rmb": round(data["total_cost_rmb"], 6),
            "pct": round(data["total_cost_rmb"] / total_cost * 100, 2) if total_cost > 0 else 0.0,
        }
        for i, data in dow.items()
    ]


def attribute_cost_by_duration_bucket(db: Database) -> list[dict]:
    """Bucket costs by session duration: short (<10min), medium (10-60min), long (>60min)."""
    rows = db.fetch_all("""
        SELECT duration_minutes, total_cost_rmb
        FROM cost_summaries
    """)
    if not rows:
        return []

    buckets = {
        b[0]: {"session_count": 0, "total_cost_rmb": 0.0, "total_duration": 0.0}
        for b in DURATION_BUCKETS
    }
    total_cost = 0.0

    for r in rows:
        dur = r["duration_minutes"] or 0
        cost = r["total_cost_rmb"] or 0.0
        total_cost += cost
        for bucket_name, lo, hi in DURATION_BUCKETS:
            if lo <= dur < hi:
                buckets[bucket_name]["session_count"] += 1
                buckets[bucket_name]["total_cost_rmb"] += cost
                buckets[bucket_name]["total_duration"] += dur
                break

    return [
        {
            "bucket": name,
            "session_count": data["session_count"],
            "total_cost_rmb": round(data["total_cost_rmb"], 6),
            "pct": round(data["total_cost_rmb"] / total_cost * 100, 2) if total_cost > 0 else 0.0,
            "avg_duration_min": round(data["total_duration"] / data["session_count"], 1)
            if data["session_count"] > 0 else 0.0,
        }
        for name, data in buckets.items()
    ]


def get_weekly_cost_breakdown(db: Database) -> list[dict]:
    """Weekly aggregated cost breakdown from daily_aggregates."""
    rows = db.fetch_all("""
        SELECT date, total_cost_rmb, total_sessions
        FROM daily_aggregates
        ORDER BY date ASC
    """)
    if not rows:
        return []

    weeks = {}
    for r in rows:
        try:
            d = datetime.strptime(r["date"], "%Y-%m-%d")
        except (ValueError, AttributeError):
            continue
        iso_year, iso_week, _ = d.isocalendar()
        key = f"{iso_year}-W{iso_week:02d}"
        if key not in weeks:
            weeks[key] = {"week_start": d.strftime("%Y-%m-%d"), "total_cost_rmb": 0.0, "sessions": 0, "days": 0}
        weeks[key]["total_cost_rmb"] += float(r["total_cost_rmb"] or 0)  # type: ignore[operator]
        weeks[key]["sessions"] += int(r["total_sessions"] or 0)  # type: ignore[operator]
        weeks[key]["days"] += 1  # type: ignore[operator]
    return [
        {
            "week_start": data["week_start"],
            "week_label": week_key,
            "total_cost_rmb": round(float(data["total_cost_rmb"]), 6),  # type: ignore[arg-type]
            "sessions": data["sessions"],
            "avg_daily_cost": round(float(data["total_cost_rmb"]) / int(data["days"]), 6) if int(data["days"]) > 0 else 0.0,  # type: ignore[arg-type,call-overload]
        }
        for week_key, data in sorted(weeks.items())
    ]
