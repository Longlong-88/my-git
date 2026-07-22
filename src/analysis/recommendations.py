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
            "title_key": f["rule_name"],
            "description": description,
            "pattern_key": f.get("pattern_key", ""),
            "pattern_params": f.get("pattern_params", {}),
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
            "title": "异常费用峰值",
            "title_key": "anomaly_cost_spike",
            "description": f"会话 {a['session_id'][:12]}... 费用 {a['value']:.6f} 元 "
                           f"（{a['score']:.1f}σ，均值 {a['mean']:.6f} 元）",
            "pattern_key": "anomaly_cost_spike_desc",
            "pattern_params": {
                "session_id": a["session_id"][:12],
                "value": round(a["value"], 6),
                "score": round(a["score"], 1),
                "mean": round(a["mean"], 6),
            },
            "potential_savings": round(a["value"] - a["mean"], 6),
            "actionable": True,
            "session_id": a["session_id"],
        })

    for a in anomalies.get("token_anomalies", []):
        recs.append({
            "priority": "medium",
            "category": "prompt_optimization",
            "title": "异常 Token 用量",
            "title_key": "anomaly_token_spike",
            "description": f"会话 {a['session_id'][:12]}... 使用了 {a['value']:,} tokens "
                           f"（{a['score']:.1f}σ，均值 {a['mean']:,.0f}）",
            "pattern_key": "anomaly_token_spike_desc",
            "pattern_params": {
                "session_id": a["session_id"][:12],
                "value": a["value"],
                "score": round(a["score"], 1),
                "mean": a["mean"],
            },
            "potential_savings": round(a.get("cost_rmb", 0) * 0.3, 6),
            "actionable": True,
            "session_id": a["session_id"],
        })

    # Trend-based recommendations
    trend = analyze_cost_trend(db)
    if trend.get("direction") == "increasing" and trend.get("daily_slope_rmb", 0) > 0.005:
        daily_slope = trend["daily_slope_rmb"]
        recs.append({
            "priority": "medium",
            "category": "cost_spike",
            "title": "费用呈上升趋势",
            "title_key": "trend_increasing",
            "description": f"每日费用以 {daily_slope:.6f} 元/天的速度增长。"
                           f"预计每月增加 {daily_slope * 30:.4f} 元。",
            "pattern_key": "trend_increasing_desc",
            "pattern_params": {
                "daily_slope": round(daily_slope, 6),
                "monthly_increase": round(daily_slope * 30, 4),
            },
            "potential_savings": round(daily_slope * 30 * 0.5, 6),
            "actionable": True,
            "session_id": None,
        })

    savings = get_cost_savings_summary(db)
    if savings.get("savings_rate", 0) > 0.1:
        recs.append({
            "priority": "medium",
            "category": "cache_optimization",
            "title": "存在显著优化空间",
            "title_key": "savings_potential",
            "description": f"当前 {savings['savings_rate']:.1%} 的支出可被节省 "
                           f"（共 {savings['total_potential_savings_rmb']:.4f} 元），"
                           f"目前仅应用了 {savings['total_applied_savings_rmb']:.4f} 元。",
            "pattern_key": "savings_potential_desc",
            "pattern_params": {
                "savings_rate": round(savings["savings_rate"], 3),
                "savings_rate_pct": f"{savings['savings_rate']:.1%}",
                "total_potential": round(savings["total_potential_savings_rmb"], 4),
                "total_applied": round(savings["total_applied_savings_rmb"], 4),
            },
            "potential_savings": savings["total_potential_savings_rmb"],
            "actionable": savings["total_potential_savings_rmb"] > 0,
            "session_id": None,
        })

    recs.sort(key=lambda r: (SEVERITY_ORDER.get(r["priority"], 99),
                              -r["potential_savings"]))
    return recs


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
    """Return a fallback title from rule name. Frontend should use title_key for i18n."""
    return rule_name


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
