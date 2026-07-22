"""Tests for Model Router — service, schema validation, and proxy."""

import pytest

from src.analysis.model_router import (
    get_routing_stats,
    recommend_model,
    score_complexity,
)
from src.schemas.model_router import (
    ComplexityScoreRequest,
    RecommendModelRequest,
    RouteRequest,
)


class TestComplexityScoring:
    def test_empty_prompt_low_score(self):
        result = score_complexity("", 0)
        assert result["complexity_score"] == 0.0
        assert result["estimated_tokens"] == 0

    def test_short_prompt(self):
        result = score_complexity("Hello", 0)
        assert 0.0 <= result["complexity_score"] <= 0.01

    def test_long_prompt_high_score(self):
        long_text = "x" * 400000
        result = score_complexity(long_text, 0)
        assert result["complexity_score"] > 0.4

    def test_tool_count_increases_score(self):
        no_tools = score_complexity("test", 0)
        with_tools = score_complexity("test", 25)
        assert with_tools["complexity_score"] > no_tools["complexity_score"]


class TestModelRecommendation:
    def test_low_complexity_local(self):
        result = recommend_model(0.1)
        assert result["model"] == "deepseek-8b-local"

    def test_mid_complexity_flash(self):
        result = recommend_model(0.5)
        assert result["model"] == "deepseek-v4-flash"

    def test_high_complexity_pro(self):
        result = recommend_model(0.9)
        assert result["model"] == "deepseek-v4-pro"

    def test_custom_thresholds(self):
        result = recommend_model(0.4, thresholds={
            "local_threshold": 0.5,
            "flash_threshold": 0.8,
            "conservative_mode": False,
        })
        assert result["model"] == "deepseek-8b-local"


class TestSchemaValidation:
    def test_score_request_valid(self):
        req = ComplexityScoreRequest(prompt_text="hello", tool_count=5)
        assert req.tool_count == 5

    def test_score_request_empty_prompt_fails(self):
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            ComplexityScoreRequest(prompt_text="", tool_count=0)

    def test_route_request_valid(self):
        req = RouteRequest(session_id="s1", prompt_text="hello", tool_count=1)
        assert req.session_id == "s1"

    def test_recommend_request_valid(self):
        req = RecommendModelRequest(complexity_score=0.5)
        assert req.complexity_score == 0.5


class TestRoutingStats:
    def test_empty_stats(self, db):
        stats = get_routing_stats(db)
        assert stats["total_routing_decisions"] == 0
        assert stats["by_model"] == []
        assert stats["potential_savings_rmb"] == 0.0


@pytest.fixture
def db():
    import os
    import tempfile

    from src.core.database import reset_db

    old = os.environ.get("COST_CONTROL_DB_PATH")
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        path = f.name
    try:
        os.environ["COST_CONTROL_DB_PATH"] = path
        reset_db()
        from src.core.database import get_db as _get
        database = _get()
        yield database
    finally:
        reset_db()
        if old:
            os.environ["COST_CONTROL_DB_PATH"] = old
        os.unlink(path)
