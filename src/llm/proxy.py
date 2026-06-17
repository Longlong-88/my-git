"""运行时 LLM 代理 — 拦截 LLM 调用并通过 model_router 自动路由。

在每次 LLM API 调用前，代理对复杂度评分并返回推荐的 provider/model，
调用方可据此定向请求。
"""

from __future__ import annotations

from src.analysis.model_router import log_routing_decision, recommend_model, score_complexity
from src.core.database import Database

# Maps model tiers to actual provider names used in settings.yaml / env vars
_PROVIDER_MAP: dict[str, str] = {
    "deepseek-8b-local": "ollama",
    "deepseek-v4-flash": "deepseek_api",
    "deepseek-v4-pro": "deepseek_api",
}
_DEFAULT_PROVIDER = "deepseek_api"


def route_llm_call(
    db: Database,
    session_id: str,
    prompt_text: str,
    tool_count: int = 0,
) -> dict:
    """Score complexity, recommend model tier, and log the routing decision.

    Returns a dict with ``provider``, ``model``, ``complexity_score``, and
    ``reason``.  Callers should read ``provider`` to decide which LLM endpoint
    to invoke.
    """
    scoring = score_complexity(prompt_text, tool_count)
    recommendation = recommend_model(scoring["complexity_score"])
    provider = _PROVIDER_MAP.get(recommendation["model"], _DEFAULT_PROVIDER)

    log_routing_decision(
        db, session_id, prompt_text,
        recommendation["model"], scoring["complexity_score"],
    )

    return {
        "provider": provider,
        "model": recommendation["model"],
        "complexity_score": scoring["complexity_score"],
        "reason": recommendation["reason"],
    }
