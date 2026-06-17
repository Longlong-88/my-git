"""计算 Claude Code 会话的完整费用明细。"""

from datetime import datetime

from .pricing_config import calculate_api_cost, calculate_local_cost
from .token_counter import estimate_session_tokens


def compute_session_cost(session_id: str, model: str,
                         transcript_path: str,
                         tool_events_count: int = 0,
                         started_at: str | None = None,
                         ended_at: str | None = None) -> dict:
    """Compute the full cost breakdown for a Claude Code session.

    Args:
        session_id: The session identifier.
        model: Model used (deepseek-v4-pro, deepseek-v4-flash, deepseek-8b-local).
        transcript_path: Path to the session transcript file.
        tool_events_count: Number of tool calls in the session.
        started_at: ISO timestamp when session started.
        ended_at: ISO timestamp when session ended.

    Returns:
        Dict with token counts, cost breakdown, and efficiency metrics.
    """
    token_estimate = estimate_session_tokens(transcript_path, tool_events_count)
    input_tokens = token_estimate["input_tokens"]
    output_tokens = token_estimate["output_tokens"]

    duration_minutes = 0.0
    duration_seconds = 0.0
    if started_at and ended_at:
        try:
            start_dt = datetime.fromisoformat(started_at.replace("Z", "+00:00"))
            end_dt = datetime.fromisoformat(ended_at.replace("Z", "+00:00"))
            duration_seconds = (end_dt - start_dt).total_seconds()
            duration_minutes = duration_seconds / 60.0
        except (ValueError, TypeError):
            pass

    # Apply model-specific cost calculation
    if model == "deepseek-8b-local":
        total_tokens = input_tokens + output_tokens
        cost_data = calculate_local_cost(total_tokens, duration_seconds if duration_seconds > 0 else None)
        api_cost = 0.0
        local_cost = cost_data["total_cost"]
        total_cost = local_cost
    else:
        cost_data = calculate_api_cost(model, input_tokens, output_tokens)
        api_cost = cost_data["total_cost"]
        local_cost = 0.0
        total_cost = api_cost

    # Efficiency: how many tokens per RMB?
    tokens_per_rmb = (input_tokens + output_tokens) / total_cost if total_cost > 0 else 0.0

    return {
        "session_id": session_id,
        "model": model,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "total_tokens": input_tokens + output_tokens,
        "estimated": token_estimate.get("estimated", True),
        "total_cost_rmb": round(total_cost, 6),
        "api_cost_rmb": round(api_cost, 6),
        "local_cost_rmb": round(local_cost, 6),
        "cost_input": round(cost_data.get("input_cost", 0), 6),
        "cost_output": round(cost_data.get("output_cost", 0), 6),
        "duration_minutes": round(duration_minutes, 2),
        "tokens_per_rmb": round(tokens_per_rmb, 0),
        "tool_calls_count": tool_events_count,
        "cache_hit_tokens": 0,
        "is_cached": False,
        "detail": cost_data,
    }


def compare_model_cost(input_tokens: int, output_tokens: int) -> list[dict]:
    """Compare costs across all available models for the same token volume.

    Useful for "what-if" analysis in the dashboard.
    """
    models = ["deepseek-8b-local", "deepseek-v4-flash", "deepseek-v4-pro"]
    comparisons = []

    for model in models:
        if model == "deepseek-8b-local":
            total = input_tokens + output_tokens
            cost_data = calculate_local_cost(total)
            comparisons.append({
                "model": model,
                "cost_rmb": cost_data["total_cost"],
                "detail": cost_data,
            })
        else:
            cost_data = calculate_api_cost(model, input_tokens, output_tokens)
            comparisons.append({
                "model": model,
                "cost_rmb": cost_data["total_cost"],
                "detail": cost_data,
            })

    return comparisons
