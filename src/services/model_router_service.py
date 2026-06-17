"""模型路由服务 — 复杂度评分、模型推荐、
路由决策和统计信息的业务编排。"""

from __future__ import annotations

from src.analysis.model_router import (
    get_routing_stats,
    log_routing_decision,
    recommend_model,
    score_complexity,
)
from src.core.database import Database


class ModelRouterServiceError(Exception):
    """Raised when a model-router operation fails."""


class ModelRouterService:
    """Wraps core model_router analysis functions with validation and persistence."""

    def __init__(self, db: Database) -> None:
        self._db = db

    def score(self, prompt_text: str, tool_count: int = 0) -> dict:
        return score_complexity(prompt_text, tool_count)

    def recommend(self, complexity_score: float, thresholds: dict | None = None) -> dict:
        return recommend_model(complexity_score, thresholds)

    def route(
        self,
        session_id: str,
        prompt_text: str,
        tool_count: int = 0,
        thresholds: dict | None = None,
    ) -> dict:
        if not session_id.strip():
            raise ModelRouterServiceError("session_id is required")
        scoring = score_complexity(prompt_text, tool_count)
        recommendation = recommend_model(scoring["complexity_score"], thresholds)
        log_routing_decision(
            self._db, session_id, prompt_text,
            recommendation["model"], scoring["complexity_score"],
        )
        return {
            "model": recommendation["model"],
            "complexity_score": scoring["complexity_score"],
            "reason": recommendation["reason"],
            "logged": True,
        }

    def get_stats(self) -> dict:
        return get_routing_stats(self._db)

    def get_log(self, limit: int = 50, session_id: str | None = None) -> list[dict]:
        return self._db.get_router_log(limit=limit, session_id=session_id)
