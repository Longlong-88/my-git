"""聚合建议生成器。

将规则引擎发现、异常检测结果和成本趋势合并为单个按优先级排序的可操作建议列表。
"""

from src.analysis.anomaly_detector import detect_all_anomalies
from src.analysis.rule_engine import evaluate_all_rules
from src.analysis.trend_analyzer import analyze_cost_trend, get_cost_savings_summary
from src.core.database import Database

SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2}


def generate_recommendations(db: Database) -> list[dict]:
    """Generate prioritized, actionable recommendations from all analysis modules.

    Returns list sorted by priority (high → medium → low), then by estimated savings DESC.
    Each entry: {priority, category, title, description, estimated_savings_rmb,
                 actionable, session_id}
    """
    recs = []

    # Rule violations → recommendations
    findings = evaluate_all_rules(db)
    seen_titles = set()
    for f in findings:
        severity = _finding_severity(db, f["rule_id"])
        title = _rule_title(f["rule_name"])
        description = f["detected_pattern"]
        savings = f["potential_savings_rmb"]

        # Deduplicate by title+session
        key = f"{title}:{f['session_id']}"
        if key in seen_titles:
            continue
        seen_titles.add(key)

        recs.append({
            "priority": severity,
            "category": _rule_category(f["rule_name"]),
            "title": title,
            "description": description,
            "potential_savings": savings,
            "actionable": savings > 0,
            "session_id": f["session_id"],
        })

    # Anomaly-based recommendations
    anomalies = detect_all_anomalies(db)
    for a in anomalies.get("cost_anomalies", []):
        recs.append({
            "priority": "high",
            "category": "cost_spike",
            "title": "Unusual Cost Spike",
            "description": f"Session {a['session_id'][:12]}... cost {a['value']:.6f} RMB "
                           f"({a['score']:.1f}σ above mean of {a['mean']:.6f})",
            "potential_savings": round(a["value"] - a["mean"], 6),
            "actionable": True,
            "session_id": a["session_id"],
        })

    for a in anomalies.get("token_anomalies", []):
        recs.append({
            "priority": "medium",
            "category": "prompt_optimization",
            "title": "Unusual Token Volume",
            "description": f"Session {a['session_id'][:12]}... used {a['value']:,} tokens "
                           f"({a['score']:.1f}σ above mean of {a['mean']:,.0f})",
            "potential_savings": round(a.get("cost_rmb", 0) * 0.3, 6),
            "actionable": True,
            "session_id": a["session_id"],
        })

    # Trend-based recommendations
    trend = analyze_cost_trend(db)
    if trend.get("direction") == "increasing" and trend.get("daily_slope_rmb", 0) > 0.005:
        recs.append({
            "priority": "medium",
            "category": "cost_spike",
            "title": "Costs Trending Upward",
            "description": f"Daily cost increasing at {trend['daily_slope_rmb']:.6f} RMB/day. "
                           f"Projected {trend['daily_slope_rmb'] * 30:.4f} RMB/month increase.",
            "potential_savings": round(trend["daily_slope_rmb"] * 30 * 0.5, 6),
            "actionable": True,
            "session_id": None,
        })

    savings = get_cost_savings_summary(db)
    if savings.get("savings_rate", 0) > 0.1:
        recs.append({
            "priority": "medium",
            "category": "cache_optimization",
            "title": "Significant Optimization Potential",
            "description": f"{savings['savings_rate']:.1%} of spend could be saved "
                           f"({savings['total_potential_savings_rmb']:.4f} RMB). "
                           f"Currently only {savings['total_applied_savings_rmb']:.4f} RMB applied.",
            "potential_savings": savings["total_potential_savings_rmb"],
            "actionable": savings["total_potential_savings_rmb"] > 0,
            "session_id": None,
        })

    recs.sort(key=lambda r: (SEVERITY_ORDER.get(r["priority"], 99),
                              -r["potential_savings"]))
    return recs


def get_top_recommendations(db: Database, n: int = 5) -> list[dict]:
    """Return the top N recommendations by priority + savings."""
    return generate_recommendations(db)[:n]


def get_savings_potential(db: Database) -> dict:
    """Calculate total addressable savings across all categories."""
    recs = generate_recommendations(db)

    by_category = {}
    for r in recs:
        cat = r["category"]
        if cat not in by_category:
            by_category[cat] = 0.0
        by_category[cat] += r["potential_savings"]

    return {
        "total_addressable_savings_rmb": round(sum(by_category.values()), 6),
        "recommendation_count": len(recs),
        "by_category": {k: round(v, 6) for k, v in
                        sorted(by_category.items(), key=lambda x: -x[1])},
    }


def _finding_severity(db, rule_id):
    row = db.fetch_one("SELECT severity FROM optimization_rules WHERE id = ?", (rule_id,))
    return row["severity"] if row else "medium"


def _rule_title(rule_name):
    titles = {
        "R1_OverlongPrompts": "Split Long Prompts",
        "R2_ProModelForSimpleTasks": "Use Cheaper Model for Simple Tasks",
        "R3_CacheMissPattern": "Improve Cache Hit Rate",
        "R4_ToolOveruse": "Reduce Tool Overuse",
        "R5_ReadOnlySessionWaste": "Use Local Model for Read-Only Sessions",
        "R6_RepetitionDetection": "Script Repeated Operations",
        "R7_LargeContextRetention": "Compact Context Window",
        "R8_OffPeakUsage": "Schedule During Business Hours",
    }
    return titles.get(rule_name, rule_name)


def _rule_category(rule_name):
    mapping = {
        "R1_OverlongPrompts": "prompt_optimization",
        "R2_ProModelForSimpleTasks": "model_selection",
        "R3_CacheMissPattern": "cache_optimization",
        "R4_ToolOveruse": "tool_optimization",
        "R5_ReadOnlySessionWaste": "model_selection",
        "R6_RepetitionDetection": "tool_optimization",
        "R7_LargeContextRetention": "prompt_optimization",
        "R8_OffPeakUsage": "usage_pattern",
    }
    return mapping.get(rule_name, "other")
