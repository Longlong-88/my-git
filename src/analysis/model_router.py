"""模型选择智能 — 基于复杂度的模型路由。

对提示词进行启发式复杂度评分 — 根据提示词特征推荐合适的模型层级。
将决策写入 model_router_log。
"""

from src.analysis.settings_loader import get_model_router_config
from src.core.cost_calculator import compare_model_cost
from src.core.database import Database

MAX_CONTEXT_TOKENS = 100000
MAX_TOOL_CALLS = 50


def score_complexity(prompt_text: str, tool_count: int = 0) -> dict:
    """Score prompt complexity from 0.0 to 1.0 based on heuristics.

    Factors:
      - Prompt length (characters, proxy for tokens) normalized against 100K context
      - Tool call count normalized against 50 calls
      - Combined weighted score
    """
    char_count = len(prompt_text) if prompt_text else 0
    est_tokens = char_count // 4

    length_factor = min(est_tokens / MAX_CONTEXT_TOKENS, 1.0)
    tool_factor = min(tool_count / MAX_TOOL_CALLS, 1.0)
    combined = length_factor * 0.6 + tool_factor * 0.4

    return {
        "complexity_score": round(combined, 4),
        "length_factor": round(length_factor, 4),
        "tool_factor": round(tool_factor, 4),
        "estimated_tokens": est_tokens,
        "tool_count": tool_count,
    }


def recommend_model(complexity_score: float, thresholds: dict | None = None) -> dict:
    """Recommend a model tier based on complexity score and thresholds.

    Thresholds from settings.yaml: local ≤0.30, flash ≤0.70, pro >0.70
    When conservative_mode is True, bias toward cheaper models (+0.1 shift).
    """
    t = thresholds or get_model_router_config()
    local_threshold = t.get("local_threshold", 0.30)
    flash_threshold = t.get("flash_threshold", 0.70)
    conservative = t.get("conservative_mode", False)

    if conservative:
        local_threshold += 0.1
        flash_threshold += 0.1

    if complexity_score <= local_threshold:
        model = "deepseek-8b-local"
        reason = f"Complexity {complexity_score:.2f} ≤ {local_threshold} — suitable for local model"
    elif complexity_score <= flash_threshold:
        model = "deepseek-v4-flash"
        reason = f"Complexity {complexity_score:.2f} ≤ {flash_threshold} — Flash sufficient"
    else:
        model = "deepseek-v4-pro"
        reason = f"Complexity {complexity_score:.2f} > {flash_threshold} — Pro recommended"

    if conservative:
        reason += " (conservative)"

    return {"model": model, "reason": reason, "complexity_score": complexity_score}


def log_routing_decision(db: Database, session_id: str, prompt_text: str,
                         selected_model: str, complexity_score: float | None = None):
    """Write a routing decision to the model_router_log table."""
    if complexity_score is None:
        scoring = score_complexity(prompt_text)
        complexity_score = scoring["complexity_score"]

    recommended = recommend_model(complexity_score)
    comparisons = compare_model_cost(len(prompt_text) // 4, 0)
    pro_cost = next(
        (c["cost_rmb"] for c in comparisons if c["model"] == "deepseek-v4-pro"), 0
    )
    actual = next(
        (c["cost_rmb"] for c in comparisons if c["model"] == selected_model), 0
    )

    db.execute("""
        INSERT INTO model_router_log
        (session_id, prompt_snippet, prompt_length, complexity_score,
         selected_model, decision_reason, would_have_cost_rmb_if_v4,
         actual_estimated_cost_rmb)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        session_id,
        prompt_text[:200],
        len(prompt_text),
        complexity_score,
        selected_model,
        recommended["reason"],
        pro_cost,
        actual,
    ))


def get_routing_stats(db: Database) -> dict:
    """Summarize model router activity and potential savings."""
    rows = db.fetch_all("""
        SELECT selected_model, COUNT(*) as cnt,
               SUM(actual_estimated_cost_rmb) as actual_cost,
               SUM(would_have_cost_rmb_if_v4) as would_be_pro_cost
        FROM model_router_log
        GROUP BY selected_model
    """)

    if not rows:
        return {"total_routing_decisions": 0, "by_model": [],
                "potential_savings_rmb": 0.0}

    by_model = []
    total_savings = 0.0
    for r in rows:
        savings = r["would_be_pro_cost"] - r["actual_cost"]
        total_savings += savings
        by_model.append({
            "model": r["selected_model"],
            "count": r["cnt"],
            "actual_cost": round(r["actual_cost"] or 0, 6),
            "saved_vs_pro": round(savings, 6) if savings > 0 else 0,
        })

    return {
        "total_routing_decisions": sum(m["count"] for m in by_model),
        "by_model": by_model,
        "potential_savings_rmb": round(total_savings, 6),
    }
