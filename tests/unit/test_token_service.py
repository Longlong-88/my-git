"""Unit tests for src.services.token_service — data models and core logic."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from src.services.token_service import (
    CostBreakdown,
    EncodingNotAvailableError,
    PricingNotFoundError,
    TokenEstimate,
    TokenService,
    TokenServiceError,
    get_token_service,
)


class TestTokenEstimate:
    def test_default_values(self):
        est = TokenEstimate()
        assert est.input_tokens == 0
        assert est.output_tokens == 0
        assert est.estimated is True
        assert est.source == ""
        assert est.tool_events_count == 0
        assert est.estimated_tool_overhead == 0

    def test_custom_values(self):
        est = TokenEstimate(
            input_tokens=100, output_tokens=50, estimated=False, source="test"
        )
        assert est.input_tokens == 100
        assert est.output_tokens == 50
        assert est.estimated is False
        assert est.source == "test"


class TestCostBreakdown:
    def test_default_values(self):
        cb = CostBreakdown(session_id="sess-1", model="gpt-4")
        assert cb.session_id == "sess-1"
        assert cb.model == "gpt-4"
        assert cb.total_tokens == 0
        assert cb.total_cost_rmb == 0.0
        assert cb.is_cached is False
        assert cb.estimated is True

    def test_custom_values(self):
        cb = CostBreakdown(
            session_id="sess-x", model="deepseek-v4-pro",
            input_tokens=1000, output_tokens=500, total_tokens=1500,
            total_cost_rmb=0.05, is_cached=True, estimated=False,
        )
        assert cb.total_tokens == 1500
        assert cb.total_cost_rmb == 0.05
        assert cb.is_cached is True
        assert cb.estimated is False


class TestTokenServiceErrors:
    def test_token_service_error_base(self):
        err = TokenServiceError("test error")
        assert str(err) == "test error"
        assert isinstance(err, Exception)

    def test_pricing_not_found_error(self):
        err = PricingNotFoundError("model xyz not found")
        assert isinstance(err, TokenServiceError)
        assert "xyz" in str(err)

    def test_encoding_not_available_error(self):
        err = EncodingNotAvailableError("encoding failed")
        assert isinstance(err, TokenServiceError)
        assert "encoding failed" in str(err)


class TestTokenServiceInitialization:
    def test_init_creates_service(self):
        svc = TokenService()
        assert svc._encoder is None
        assert svc.ENCODING_NAME == "cl100k_base"

    def test_count_tokens_empty_text(self):
        svc = TokenService()
        assert svc.count_tokens("") == 0

    def test_count_tokens_json_empty_obj(self):
        svc = TokenService()
        # Empty dict serializes to "{}" which has tokens
        result = svc.count_tokens_json({})
        assert result > 0  # "{}" is 2 chars but can be 1+ tokens

    def test_estimate_tool_tokens_basic(self):
        svc = TokenService()
        result = svc.estimate_tool_tokens({"name": "test_tool", "args": {}})
        assert "tool_input_size" in result
        assert "estimated_input_tokens" in result
        assert result["estimated_input_tokens"] > 0

    def test_estimate_tool_tokens_with_result(self):
        svc = TokenService()
        result = svc.estimate_tool_tokens(
            {"name": "read"}, {"content": "hello world"}
        )
        assert result["tool_result_size"] > 0
        assert result["estimated_result_tokens"] > 0


class TestTokenServicePricing:
    def test_get_model_pricing_unknown_model(self):
        svc = TokenService()
        with pytest.raises(PricingNotFoundError):
            svc.get_model_pricing("nonexistent-model-xyz-12345")

    def test_get_model_pricing_known_model(self):
        svc = TokenService()
        result = svc.get_model_pricing("deepseek-v4-pro")
        assert isinstance(result, dict)
        assert "input_price_per_1k" in result

    def test_get_effective_price_basic(self):
        svc = TokenService()
        price = svc.get_effective_price("deepseek-v4-pro", "input")
        assert isinstance(price, float)
        assert price >= 0.0

    def test_calculate_api_cost_basic(self):
        svc = TokenService()
        result = svc.calculate_api_cost("deepseek-v4-pro", 1000, 500)
        assert "total_cost" in result
        assert "input_cost" in result
        assert "output_cost" in result
        assert result["model"] == "deepseek-v4-pro"
        assert result["total_cost"] >= 0.0

    def test_calculate_local_cost_basic(self):
        svc = TokenService()
        result = svc.calculate_local_cost(10000)
        assert "total_cost" in result
        assert "gpu_seconds" in result
        assert "kwh" in result
        assert result["total_cost"] >= 0.0

    def test_calculate_local_cost_with_duration(self):
        svc = TokenService()
        result = svc.calculate_local_cost(10000, duration_seconds=60.0)
        assert result["gpu_seconds"] > 0


class TestCompareModelCost:
    def test_compare_returns_list(self):
        svc = TokenService()
        result = svc.compare_model_cost(1000, 500)
        assert isinstance(result, list)
        assert len(result) == 3
        models = [r["model"] for r in result]
        assert "deepseek-8b-local" in models
        assert "deepseek-v4-flash" in models
        assert "deepseek-v4-pro" in models


class TestSingleton:
    def test_get_token_service_returns_singleton(self):
        svc1 = get_token_service()
        svc2 = get_token_service()
        assert svc1 is svc2

    @patch("src.services.token_service._service", None)
    def test_get_token_service_creates_new(self):
        # Reset singleton for clean test
        import src.services.token_service as ts
        ts._service = None
        svc = get_token_service()
        assert isinstance(svc, TokenService)
        ts._service = None  # Clean up
