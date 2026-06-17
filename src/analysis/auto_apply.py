"""高置信度优化建议的自动应用引擎。

为未应用的发现计算置信度分数，并自动将高置信度项标记为已应用。
实现从检测到行动的闭环。
"""

from src.analysis.settings_loader import get_optimization_config
from src.core.database import Database


def compute_confidence(finding: dict, total_spend: float, detection_count: int) -> float:
    """Score a finding 0.0-1.0 for auto-apply eligibility.

    Factors:
      - Severity weight: high=0.9, medium=0.6, low=0.3
      - Savings ratio: savings / max(total_spend, 0.001), capped at 1.0
      - Repetition bonus: min(detection_count / 5, 1.0) * 0.2
      - Weighted: severity*0.5 + savings_ratio*0.35 + repetition*0.15
    """
    severity_map = {"high": 0.9, "medium": 0.6, "low": 0.3}
    severity_weight = severity_map.get(finding.get("severity", "low"), 0.3)

    savings = finding.get("potential_savings_rmb", 0)
    savings_ratio = min(savings / max(total_spend, 0.001), 1.0)

    repetition = min(detection_count / 5, 1.0) * 0.2

    score: float = round(severity_weight * 0.5 + savings_ratio * 0.35 + repetition, 4)
    return score


def get_auto_apply_candidates(db: Database, threshold: float | None = None) -> list[dict]:
    """Find unapplied optimization_log entries with confidence >= threshold."""
    if threshold is None:
        config = get_optimization_config()
        threshold = config.get("auto_apply_threshold", 0.8)

    total_spend_row = db.fetch_one(
        "SELECT COALESCE(SUM(total_cost_rmb), 0) as total FROM cost_summaries"
    )
    total_spend = total_spend_row["total"] if total_spend_row else 0
    if total_spend <= 0:
        return []

    rows = db.fetch_all("""
        SELECT ol.id as log_id, ol.rule_id, ol.session_id, ol.detected_pattern,
               ol.potential_savings_rmb, ol.was_applied,
               r.rule_name, r.severity
        FROM optimization_log ol
        JOIN optimization_rules r ON r.id = ol.rule_id
        WHERE ol.was_applied = 0
        ORDER BY r.severity DESC, ol.potential_savings_rmb DESC
    """)

    candidates = []
    for row in rows:
        detection_count_row = db.fetch_one(
            "SELECT COUNT(*) as cnt FROM optimization_log "
            "WHERE session_id = ? AND rule_id = ? AND was_applied = 0",
            (row["session_id"], row["rule_id"])
        )
        detection_count = detection_count_row["cnt"] if detection_count_row else 1

        confidence = compute_confidence(dict(row), total_spend, detection_count)
        if confidence >= threshold:
            candidates.append({
                "log_id": row["log_id"],
                "rule_name": row["rule_name"],
                "severity": row["severity"],
                "session_id": row["session_id"],
                "detected_pattern": row["detected_pattern"],
                "potential_savings_rmb": row["potential_savings_rmb"],
                "confidence": confidence,
            })

    return candidates


def auto_apply_recommendations(db: Database, threshold: float | None = None,
                               dry_run: bool = False) -> dict:
    """Auto-apply high-confidence recommendations. dry_run=True only scores, no writes."""
    candidates = get_auto_apply_candidates(db, threshold)

    total_savings = sum(c["potential_savings_rmb"] for c in candidates)

    if not dry_run:
        applied_ids = []
        for c in candidates:
            if db.mark_optimization_applied(c["log_id"]):
                applied_ids.append(c["log_id"])

        return {
            "applied_count": len(applied_ids),
            "total_savings_applied": round(total_savings, 6),
            "applied_ids": applied_ids,
            "candidates_count": len(candidates),
        }

    return {
        "candidates_count": len(candidates),
        "potential_savings_rmb": round(total_savings, 6),
        "candidates": candidates,
        "dry_run": True,
    }


def get_apply_stats(db: Database) -> dict:
    """Return current auto-apply statistics for dashboard display."""
    total_row = db.fetch_one("SELECT COUNT(*) as cnt FROM optimization_log")
    applied_row = db.fetch_one(
        "SELECT COUNT(*) as cnt FROM optimization_log WHERE was_applied = 1"
    )
    savings_row = db.fetch_one(
        "SELECT COALESCE(SUM(potential_savings_rmb), 0) as total "
        "FROM optimization_log WHERE was_applied = 1"
    )
    pending_row = db.fetch_one(
        "SELECT COALESCE(SUM(potential_savings_rmb), 0) as total "
        "FROM optimization_log WHERE was_applied = 0"
    )

    total = total_row["cnt"] if total_row else 0
    applied = applied_row["cnt"] if applied_row else 0
    return {
        "total_logs": total,
        "applied_count": applied,
        "unapplied_count": total - applied,
        "total_applied_savings": round(savings_row["total"] if savings_row else 0, 6),
        "total_pending_savings": round(pending_row["total"] if pending_row else 0, 6),
        "apply_rate": round(applied / total, 4) if total > 0 else 0.0,
    }
