"""监控查询 — SLO 指标、慢会话、延迟统计。

所有 SQL 查询集中在此，被 monitoring 路由调用。
"""

from __future__ import annotations

from typing import Any

from src.core.database import Database


def get_slo_session_counts(
    db: Database, window_days: int,
) -> dict[str, int]:
    """返回评估窗口内的总会话数和错误会话数。"""
    total = db.fetch_one(
        "SELECT COUNT(*) AS cnt FROM sessions "
        "WHERE started_at >= datetime('now', ?)",
        (f"-{window_days} days",),
    )
    errors = db.fetch_one(
        "SELECT COUNT(*) AS cnt FROM sessions "
        "WHERE status = 'error' AND started_at >= datetime('now', ?)",
        (f"-{window_days} days",),
    )
    return {
        "total": total["cnt"] if total else 0,
        "errors": errors["cnt"] if errors else 0,
    }


def get_slo_latency_durations(
    db: Database, window_days: int,
) -> list[float]:
    """返回评估窗口内所有会话的 duration_minutes 列表（已排序）。"""
    rows = db.fetch_all(
        "SELECT duration_minutes FROM cost_summaries "
        "WHERE created_at >= datetime('now', ?) AND duration_minutes > 0 "
        "ORDER BY duration_minutes",
        (f"-{window_days} days",),
    )
    return [r["duration_minutes"] for r in rows] if rows else []


def get_slo_freshness(
    db: Database, window_days: int,
) -> dict[str, int]:
    """返回 24 小时内更新过成本数据的活跃会话数和总会话数。"""
    fresh = db.fetch_one(
        "SELECT COUNT(DISTINCT s.id) AS cnt FROM sessions s "
        "JOIN cost_summaries cs ON cs.session_id = s.id "
        "WHERE cs.created_at >= datetime('now', '-1 day')",
    )
    total_active = db.fetch_one(
        "SELECT COUNT(*) AS cnt FROM sessions "
        "WHERE started_at >= datetime('now', ?)",
        (f"-{window_days} days",),
    )
    return {
        "fresh": fresh["cnt"] if fresh else 0,
        "total_active": total_active["cnt"] if total_active else 0,
    }


def get_slow_sessions(
    db: Database, min_duration_minutes: float = 5.0, limit: int = 20,
) -> list[dict[str, Any]]:
    """返回超过指定时长的慢会话列表。"""
    rows = db.fetch_all(
        "SELECT s.id, s.project_name, s.model_used, s.status, "
        "s.started_at, cs.duration_minutes, cs.total_cost_rmb, cs.tool_calls_count "
        "FROM sessions s "
        "JOIN cost_summaries cs ON cs.session_id = s.id "
        "WHERE cs.duration_minutes >= ? "
        "ORDER BY cs.duration_minutes DESC LIMIT ?",
        (min_duration_minutes, limit),
    )
    return [dict(r) for r in rows]


def get_latency_stats_by_model(
    db: Database, days: int,
) -> list[dict[str, Any]]:
    """返回按模型分组的延迟统计（含 p95）。"""
    rows = db.fetch_all(
        "SELECT s.model_used, "
        "COUNT(*) AS session_count, "
        "ROUND(AVG(cs.duration_minutes), 2) AS avg_duration_min, "
        "ROUND(MAX(cs.duration_minutes), 2) AS max_duration_min, "
        "ROUND(AVG(cs.total_cost_rmb), 4) AS avg_cost_rmb "
        "FROM sessions s "
        "JOIN cost_summaries cs ON cs.session_id = s.id "
        "WHERE s.started_at >= datetime('now', ?) AND cs.duration_minutes > 0 "
        "GROUP BY s.model_used "
        "ORDER BY avg_duration_min DESC",
        (f"-{days} days",),
    )

    model_stats = []
    for r in rows:
        d = dict(r)
        p95_rows = db.fetch_all(
            "SELECT cs.duration_minutes FROM cost_summaries cs "
            "JOIN sessions s ON s.id = cs.session_id "
            "WHERE s.model_used = ? AND s.started_at >= datetime('now', ?) "
            "AND cs.duration_minutes > 0 "
            "ORDER BY cs.duration_minutes",
            (d["model_used"], f"-{days} days"),
        )
        if p95_rows:
            durations = [rr["duration_minutes"] for rr in p95_rows]
            idx = int(len(durations) * 0.95)
            d["p95_duration_min"] = round(durations[min(idx, len(durations) - 1)], 2)
        else:
            d["p95_duration_min"] = 0
        model_stats.append(d)

    return model_stats
