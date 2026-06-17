"""Token 服务 — LLM Token 操作的统一入口。

将 Token 计数、定价和成本计算整合在单一外观后，
并提供防御性错误处理。所有公共方法捕获底层异常
并将其转换为业务领域异常类型，确保调用方永远不会
收到原始的 tiktoken 错误、YAML 解析失败或意外堆栈跟踪。
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Any

import tiktoken

from src.core.pricing_config import load_pricing

_logger = logging.getLogger("cost_control.services.token")


# ── Business exceptions ──────────────────────────────────────────────────────

class TokenServiceError(Exception):
    """Base exception for all token-service errors."""


class PricingNotFoundError(TokenServiceError):
    """Raised when pricing data is missing for a requested model."""


class EncodingNotAvailableError(TokenServiceError):
    """Raised when the tiktoken encoding cannot be loaded."""


# ── Service ──────────────────────────────────────────────────────────────────

@dataclass
class TokenEstimate:
    input_tokens: int = 0
    output_tokens: int = 0
    estimated: bool = True
    source: str = ""
    tool_events_count: int = 0
    estimated_tool_overhead: int = 0


@dataclass
class CostBreakdown:
    session_id: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0
    total_cost_rmb: float = 0.0
    api_cost_rmb: float = 0.0
    local_cost_rmb: float = 0.0
    cost_input: float = 0.0
    cost_output: float = 0.0
    duration_minutes: float = 0.0
    tokens_per_rmb: float = 0.0
    tool_calls_count: int = 0
    cache_hit_tokens: int = 0
    is_cached: bool = False
    estimated: bool = True


class TokenService:
    """Unified service for LLM token counting, pricing, and cost calculation.

    Wraps the low-level token_counter, pricing_config, and cost_calculator
    modules with defensive error handling.  Instantiate once (or use the
    module-level singleton via ``get_token_service()``).
    """

    ENCODING_NAME = "cl100k_base"

    def __init__(self) -> None:
        self._encoder: tiktoken.Encoding | None = None

    # ── Encoder ──────────────────────────────────────────────────────────

    def _get_encoder(self) -> tiktoken.Encoding:
        if self._encoder is None:
            try:
                self._encoder = tiktoken.get_encoding(self.ENCODING_NAME)
            except Exception as exc:
                raise EncodingNotAvailableError(
                    f"无法加载 tiktoken 编码 '{self.ENCODING_NAME}'：{exc}"
                ) from exc
        return self._encoder

    # ── Token counting ───────────────────────────────────────────────────

    def count_tokens(self, text: str) -> int:
        """Count tokens in a text string.  Returns 0 for empty input."""
        if not text:
            return 0
        try:
            return len(self._get_encoder().encode(text))
        except Exception as exc:
            _logger.warning("Token 计数失败（文本长度=%d）：%s", len(text), exc)
            raise TokenServiceError(f"Token 计数失败：{exc}") from exc

    def count_tokens_json(self, obj: Any) -> int:
        """Count tokens in a JSON-serialisable object."""
        try:
            return self.count_tokens(json.dumps(obj, ensure_ascii=False))
        except TokenServiceError:
            raise
        except Exception as exc:
            _logger.warning("JSON Token 计数失败：%s", exc)
            raise TokenServiceError(f"JSON Token 计数失败：{exc}") from exc

    def estimate_tool_tokens(
        self, tool_input: dict, tool_result: dict | None = None
    ) -> dict:
        """Estimate token usage for a tool (function) call."""
        try:
            input_json = json.dumps(tool_input, ensure_ascii=False)
            estimated_input = self.count_tokens(input_json)

            result: dict = {
                "tool_input_size": len(input_json),
                "estimated_input_tokens": estimated_input,
                "tool_result_size": 0,
                "estimated_result_tokens": 0,
            }

            if tool_result is not None:
                result_str = json.dumps(tool_result, ensure_ascii=False)
                result["tool_result_size"] = len(result_str)
                result["estimated_result_tokens"] = self.count_tokens(result_str)

            return result
        except TokenServiceError:
            raise
        except Exception as exc:
            _logger.warning("工具 Token 估算失败：%s", exc)
            raise TokenServiceError(f"工具 Token 估算失败：{exc}") from exc

    # ── Pricing ──────────────────────────────────────────────────────────

    def get_model_pricing(self, model: str) -> dict:
        """Return pricing metadata for *model*.

        Raises:
            PricingNotFoundError: if the model is not in pricing.yaml.
        """
        try:
            pricing = load_pricing()
            models = pricing.get("models", {})
            if model not in models:
                available = list(models.keys())
                raise PricingNotFoundError(
                    f"未知模型 '{model}'。可用：{available}"
                )
            result: dict[str, Any] = models[model]
            return result
        except PricingNotFoundError:
            raise
        except Exception as exc:
            _logger.warning("加载模型 '%s' 的定价失败：%s", model, exc)
            raise TokenServiceError(f"定价查询失败：{exc}") from exc

    def get_effective_price(
        self, model: str, token_type: str = "input"
    ) -> float:
        """Return effective price per 1K tokens after applying active discounts."""
        p = self.get_model_pricing(model)
        base_price: float = p.get(f"{token_type}_price_per_1k", 0.0)
        discount = p.get("discount", {})
        if discount.get("active"):
            expires = discount.get("expires")
            if expires:
                try:
                    expiry_date = datetime.strptime(expires, "%Y-%m-%d")
                    if expiry_date < datetime.now():
                        return base_price
                except ValueError:
                    pass
            return base_price * discount.get("rate", 1.0)  # type: ignore[no-any-return]
        return base_price

    def calculate_api_cost(
        self,
        model: str,
        input_tokens: int,
        output_tokens: int,
        cache_hit: int = 0,
        cache_write: int = 0,
    ) -> dict:
        """Calculate DeepSeek API cost in RMB, including discount logic."""
        try:
            p = self.get_model_pricing(model)
            discount = self._resolve_discount(p)

            input_price = p.get("input_price_per_1k", 0.0) * discount
            output_price = p.get("output_price_per_1k", 0.0) * discount
            cache_hit_price = p.get("cache_hit_price_per_1k", 0.0) * discount
            cache_write_price = (
                p.get("cache_write_price_per_1k", input_price / discount) * discount
            )

            cost_input = (input_tokens / 1000) * input_price
            cost_output = (output_tokens / 1000) * output_price
            cost_cache_hit = (cache_hit / 1000) * cache_hit_price
            cost_cache_write = (cache_write / 1000) * cache_write_price

            return {
                "input_cost": round(cost_input, 6),
                "output_cost": round(cost_output, 6),
                "cache_hit_cost": round(cost_cache_hit, 6),
                "cache_write_cost": round(cost_cache_write, 6),
                "total_cost": round(
                    cost_input + cost_output + cost_cache_hit + cost_cache_write, 6
                ),
                "model": model,
                "discount_applied": discount,
            }
        except (PricingNotFoundError, TokenServiceError):
            raise
        except Exception as exc:
            _logger.warning("API 费用计算失败（'%s'）：%s", model, exc)
            raise TokenServiceError(f"API 费用计算失败：{exc}") from exc

    def calculate_local_cost(
        self,
        total_tokens: int,
        duration_seconds: float | None = None,
    ) -> dict:
        """Calculate local (Ollama) cost based on GPU electricity consumption."""
        try:
            p = self.get_model_pricing("deepseek-8b-local")
            tokens_per_second = p.get("tokens_per_second_avg", 50)
            gpu_watts = p.get("gpu_power_watts", 450)
            electricity_price = p.get("electricity_price_rmb_per_kwh", 0.6)

            if duration_seconds is not None and duration_seconds > 0:
                gpu_seconds = min(duration_seconds, total_tokens / tokens_per_second)
            else:
                gpu_seconds = total_tokens / tokens_per_second

            kwh = (gpu_watts / 1000) * (gpu_seconds / 3600)
            cost = kwh * electricity_price

            return {
                "gpu_seconds": round(gpu_seconds, 2),
                "kwh": round(kwh, 6),
                "electricity_cost": round(cost, 6),
                "total_cost": round(cost, 6),
            }
        except (PricingNotFoundError, TokenServiceError):
            raise
        except Exception as exc:
            _logger.warning("本地费用计算失败：%s", exc)
            raise TokenServiceError(f"本地费用计算失败：{exc}") from exc

    @staticmethod
    def _resolve_discount(pricing: dict) -> float:
        """Determine the discount multiplier to apply (1.0 = no discount)."""
        disc = pricing.get("discount", {})
        if not disc.get("active"):
            return 1.0
        expires = disc.get("expires")
        if expires:
            try:
                if datetime.strptime(expires, "%Y-%m-%d") >= datetime.now():
                    rate: float = disc.get("rate", 1.0)
                    return rate
            except ValueError:
                pass
            return 1.0
        result: float = disc.get("rate", 1.0)
        return result

    def compare_model_cost(
        self, input_tokens: int, output_tokens: int
    ) -> list[dict]:
        """Compare costs across all available models for the same token volume."""
        models = ["deepseek-8b-local", "deepseek-v4-flash", "deepseek-v4-pro"]
        comparisons: list[dict] = []

        for model in models:
            try:
                if model == "deepseek-8b-local":
                    cost_data = self.calculate_local_cost(
                        input_tokens + output_tokens
                    )
                    comparisons.append({
                        "model": model,
                        "cost_rmb": cost_data["total_cost"],
                        "detail": cost_data,
                    })
                else:
                    cost_data = self.calculate_api_cost(
                        model, input_tokens, output_tokens
                    )
                    comparisons.append({
                        "model": model,
                        "cost_rmb": cost_data["total_cost"],
                        "detail": cost_data,
                    })
            except TokenServiceError as exc:
                _logger.warning(
                    "模型比较已跳过（'%s'）：%s", model, exc
                )
                comparisons.append({
                    "model": model,
                    "cost_rmb": 0.0,
                    "error": str(exc),
                })

        return comparisons


# ── Module-level singleton ───────────────────────────────────────────────────

_service: TokenService | None = None


def get_token_service() -> TokenService:
    """Return the module-level :class:`TokenService` singleton."""
    global _service
    if _service is None:
        _service = TokenService()
    return _service
