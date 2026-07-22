"""优化计划生成器 — 合并瓶颈分析和规则发现。

生成结构化的 OptimizationPlan，包含可自动执行或需用户批准（semi_auto）的优先级操作。
"""

from __future__ import annotations

from typing import Any

from src.analysis.auto_apply import compute_confidence
from src.analysis.rule_engine import rule_to_category
from src.analysis.settings_loader import get_agent_config
from src.core.database import Database

SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2}

# Categories that can be auto-applied without user confirmation
AUTO_APPLICABLE_CATEGORIES = frozenset({
    "model_selection", "token_efficiency", "cost_spike", "prompt_optimization",
    "tool_optimization", "usage_pattern",
})

# Categories that need user review (involve config/code changes)
REVIEW_CATEGORIES = frozenset({"database", "cache", "code_structure", "config"})


def _action_from_bottleneck(b: dict, index: int) -> dict:
    """Convert a bottleneck item to an optimization action."""
    auto = b["category"] not in REVIEW_CATEGORIES
    risk = "low" if auto else ("high" if b["category"] == "database" else "medium")
    return {
        "action_index": index,
        "category": b["category"],
        "priority": b.get("severity", "medium"),
        "title": b.get("title", ""),
        "description": b.get("description", ""),
        "estimated_savings_rmb": round(b.get("estimated_monthly_impact_rmb", 0), 6),
        "risk": risk,
        "auto_applicable": auto,
        "evidence": b.get("evidence", ""),
        "suggestion": b.get("suggestion", ""),
        "verification_query": _verification_query(b["category"]),
    }


def _action_from_finding(f: dict, index: int, total_spend: float) -> dict:
    """Convert a rule engine finding to an optimization action."""
    confidence = compute_confidence(f, total_spend, 1)
    auto = confidence >= 0.7
    return {
        "action_index": index,
        "category": rule_to_category(f.get("rule_name", "")),
        "priority": f.get("severity", "medium"),
        "title": f.get("rule_name", f"Finding #{index}"),
        "description": f.get("detected_pattern", "")[:300],
        "estimated_savings_rmb": round(f.get("potential_savings_rmb", 0), 6),
        "risk": "low",
        "auto_applicable": auto,
        "evidence": f"Rule engine: {f.get('rule_name', '')}",
        "suggestion": f.get("suggestion", ""),
        "session_id": f.get("session_id", ""),
        "verification_query": (
            "SELECT session_id, total_cost_rmb FROM cost_summaries "
            "WHERE session_id = ?"
        ),
        "verification_params": (f.get("session_id", ""),),
    }


def _verification_query(category: str) -> str:
    queries = {
        "database": "SELECT COUNT(*) as cnt, name FROM sqlite_master WHERE type='index'",
        "cache": "SELECT AVG(total_cache_hit_tokens*1.0/MAX(total_input_tokens,1)) FROM cost_summaries",
        "model_selection": "SELECT COALESCE(cs.model,s.model_used) as model, COUNT(*) FROM sessions s LEFT JOIN cost_summaries cs ON cs.session_id=s.id GROUP BY model",
        "token_efficiency": "SELECT AVG(tokens_per_rmb) FROM cost_summaries WHERE tokens_per_rmb > 0",
        "code_structure": "SELECT tool_name, COUNT(*) FROM tool_events GROUP BY tool_name ORDER BY COUNT(*) DESC",
        "cost_spike": "SELECT DATE(created_at), SUM(total_cost_rmb) FROM cost_summaries GROUP BY DATE(created_at) ORDER BY DATE(created_at) DESC LIMIT 7",
    }
    return queries.get(category, "SELECT COUNT(*) as total_sessions FROM sessions")


def create_plan(bottleneck_report: dict, db: Database | None = None,
                mode: str = "semi_auto") -> dict[str, Any]:
    """Generate an optimization plan from a bottleneck analysis report.

    Args:
        bottleneck_report: Output from analyze_bottlenecks()
        db: Database for supplementary data (total spend, etc.)
        mode: "auto" (only auto_applicable actions) or "semi_auto" (all actions)

    Returns:
        Structured plan dict ready for persistence.
    """
    agent_config = get_agent_config()
    max_actions = agent_config.get("max_actions_per_plan", 10)

    actions: list[dict] = []
    seen_titles: set[str] = set()

    # 1. Bottlenecks → actions
    for i, b in enumerate(bottleneck_report.get("bottlenecks", [])):
        action = _action_from_bottleneck(b, i)
        if action["title"] not in seen_titles:
            seen_titles.add(action["title"])
            actions.append(action)

    # 2. Rule findings → actions (if db provided)
    if db:
        total_spend_row = db.fetch_one(
            "SELECT COALESCE(SUM(total_cost_rmb), 0) as total FROM cost_summaries"
        )
        total_spend = total_spend_row["total"] if total_spend_row else 0

        from src.analysis.rule_engine import evaluate_all_rules
        findings = evaluate_all_rules(db)
        start_idx = len(actions)
        for i, f in enumerate(findings):
            action = _action_from_finding(f, start_idx + i, total_spend)
            if action["title"] not in seen_titles:
                seen_titles.add(action["title"])
                actions.append(action)

    # Sort by priority then savings
    actions.sort(key=lambda a: (
        SEVERITY_ORDER.get(a["priority"], 99),
        -a["estimated_savings_rmb"],
    ))

    # Apply mode filter
    if mode == "auto":
        actions = [a for a in actions if a["auto_applicable"]]
    actions = actions[:max_actions]

    # Re-index after filtering
    for i, a in enumerate(actions):
        a["action_index"] = i

    total_savings = sum(a["estimated_savings_rmb"] for a in actions)

    return {
        "status": "draft",
        "mode": mode,
        "bottlenecks": bottleneck_report.get("bottlenecks", []),
        "actions": actions,
        "total_estimated_savings_rmb": round(total_savings, 6),
        "actions_total": len(actions),
        "actions_executed": 0,
        "llm_used": bottleneck_report.get("llm_used", False),
        "llm_provider": bottleneck_report.get("llm_provider"),
        "metrics_summary": bottleneck_report.get("metrics_summary", {}),
    }
