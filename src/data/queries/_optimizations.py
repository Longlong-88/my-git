"""优化规则、日志和节省查询。"""

import pandas as pd

from src.core.database import Database


def get_optimization_rules(db: Database) -> pd.DataFrame:
    """All optimization rules with their current state."""
    rows = db.fetch_all("""
        SELECT id, rule_name, rule_type, threshold, suggestion,
               severity, enabled, last_triggered
        FROM optimization_rules
        ORDER BY severity DESC, rule_name ASC
    """)
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame([{
        "id": r["id"],
        "name": r["rule_name"],
        "type": r["rule_type"],
        "threshold": r["threshold"],
        "suggestion": r["suggestion"],
        "severity": r["severity"],
        "enabled": bool(r["enabled"]),
        "last_triggered": r["last_triggered"],
    } for r in rows])


def get_optimization_log(db: Database, limit: int = 50) -> pd.DataFrame:
    """Recent optimization detection log."""
    rows = db.fetch_all("""
        SELECT ol.id, ol.rule_id, ol.session_id, ol.detected_pattern,
               ol.pattern_key, ol.pattern_params,
               ol.affected_tokens, ol.potential_savings_rmb,
               ol.was_applied, ol.created_at,
               r.rule_name, r.severity
        FROM optimization_log ol
        JOIN optimization_rules r ON r.id = ol.rule_id
        ORDER BY ol.created_at DESC
        LIMIT ?
    """, (limit,))
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame([{
        "id": r["id"],
        "rule_name": r["rule_name"],
        "severity": r["severity"],
        "session_id": r["session_id"],
        "pattern": r["detected_pattern"],
        "pattern_key": r.get("pattern_key"),
        "pattern_params": r.get("pattern_params"),
        "affected_tokens": r["affected_tokens"],
        "savings_rmb": r["potential_savings_rmb"],
        "was_applied": bool(r["was_applied"]),
        "created_at": r["created_at"],
    } for r in rows])


def get_savings_by_rule_type(db: Database) -> pd.DataFrame:
    """Aggregated potential savings grouped by rule type."""
    rows = db.fetch_all("""
        SELECT r.rule_type,
               COUNT(*) as trigger_count,
               COALESCE(SUM(ol.affected_tokens), 0) as total_tokens,
               COALESCE(SUM(ol.potential_savings_rmb), 0) as total_savings
        FROM optimization_log ol
        JOIN optimization_rules r ON r.id = ol.rule_id
        GROUP BY r.rule_type
        ORDER BY total_savings DESC
    """)
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame([{
        "rule_type": r["rule_type"],
        "trigger_count": r["trigger_count"],
        "total_tokens": r["total_tokens"],
        "total_savings": r["total_savings"],
    } for r in rows])


def get_auto_apply_summary(db: Database) -> dict:
    """Get auto-apply summary stats for dashboard display."""
    total = db.fetch_one("SELECT COUNT(*) as cnt FROM optimization_log")
    applied = db.fetch_one(
        "SELECT COUNT(*) as cnt FROM optimization_log WHERE was_applied = 1"
    )
    pending_savings = db.fetch_one(
        "SELECT COALESCE(SUM(potential_savings_rmb), 0) as total "
        "FROM optimization_log WHERE was_applied = 0"
    )
    applied_savings = db.fetch_one(
        "SELECT COALESCE(SUM(potential_savings_rmb), 0) as total "
        "FROM optimization_log WHERE was_applied = 1"
    )

    total_cnt = total["cnt"] if total else 0
    applied_cnt = applied["cnt"] if applied else 0
    return {
        "total": total_cnt,
        "applied": applied_cnt,
        "unapplied": total_cnt - applied_cnt,
        "applied_savings": round(applied_savings["total"] if applied_savings else 0, 6),
        "pending_savings": round(pending_savings["total"] if pending_savings else 0, 6),
        "apply_pct": round(applied_cnt / total_cnt * 100, 1) if total_cnt > 0 else 0.0,
    }


def get_savings_trend(db: Database, days: int = 30) -> pd.DataFrame:
    """Cumulative applied savings over time."""
    rows = db.fetch_all("""
        SELECT DATE(ol.applied_at) as date,
               COALESCE(SUM(ol.potential_savings_rmb), 0) as daily_savings
        FROM optimization_log ol
        WHERE ol.was_applied = 1 AND ol.applied_at IS NOT NULL
        GROUP BY DATE(ol.applied_at)
        ORDER BY date ASC
    """)
    if not rows:
        return pd.DataFrame(columns=["date", "daily_savings", "cumulative_savings"])
    data = [{"date": r["date"], "daily_savings": r["daily_savings"]} for r in rows]
    cumulative = 0.0
    for d in data:
        cumulative += d["daily_savings"]
        d["cumulative_savings"] = round(cumulative, 6)
    return pd.DataFrame(data)


def get_daily_optimization_savings(db: Database, days: int = 30) -> pd.DataFrame:
    """Daily optimization_savings_rmb from daily_aggregates."""
    rows = db.fetch_all("""
        SELECT date, optimization_savings_rmb
        FROM daily_aggregates
        ORDER BY date DESC
        LIMIT ?
    """, (days,))
    if not rows:
        return pd.DataFrame(columns=["date", "optimization_savings_rmb"])
    return pd.DataFrame([{
        "date": r["date"],
        "optimization_savings_rmb": r["optimization_savings_rmb"],
    } for r in rows])
