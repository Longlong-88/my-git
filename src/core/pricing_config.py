"""模型定价配置加载与管理。

定价数据来自 config/pricing.yaml，变更频率极低（仅在部署新模型时更新），
因此使用 lru_cache 避免每次调用都执行磁盘 I/O + YAML 解析。
"""

from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

_CONFIG_PATH = Path(__file__).parent.parent.parent / "config" / "pricing.yaml"


@lru_cache(maxsize=1)
def load_pricing(config_path: str | None = None) -> dict:
    """从 YAML 文件加载定价配置，结果缓存以消除热路径上的磁盘 I/O。

    注：config_path 参数保留用于测试等需要加载非默认路径的场景；
    当传入 None 时使用默认路径，缓存命中率最高。
    """
    path = Path(config_path) if config_path else _CONFIG_PATH
    with open(path, encoding="utf-8") as f:
        data: dict[str, Any] = yaml.safe_load(f)
    return data


def get_model_pricing(model: str, config_path: str | None = None) -> dict:
    pricing = load_pricing(config_path)
    models = pricing.get("models", {})
    if model not in models:
        raise ValueError(f"未知模型：{model}。可用：{list(models.keys())}")
    result: dict[str, Any] = models[model]
    return result


def get_effective_price(model: str, token_type: str = "input",
                        config_path: str | None = None) -> float:
    """Return effective price per 1K tokens after discount."""
    p = get_model_pricing(model, config_path)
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
        rate: float = discount.get("rate", 1.0)
        return base_price * rate
    return base_price


def calculate_api_cost(model: str, input_tokens: int, output_tokens: int,
                       cache_hit: int = 0, cache_write: int = 0,
                       config_path: str | None = None) -> dict:
    """Calculate DeepSeek API cost with discount logic. Returns costs in RMB."""
    pricing = get_model_pricing(model, config_path)
    discount = 1.0
    disc = pricing.get("discount", {})
    if disc.get("active"):
        expires = disc.get("expires")
        if expires:
            try:
                if datetime.strptime(expires, "%Y-%m-%d") >= datetime.now():
                    discount = disc.get("rate", 1.0)
            except ValueError:
                pass
        else:
            discount = disc.get("rate", 1.0)

    input_price = pricing.get("input_price_per_1k", 0.0) * discount
    output_price = pricing.get("output_price_per_1k", 0.0) * discount
    cache_hit_price = pricing.get("cache_hit_price_per_1k", 0.0) * discount
    # cache_write 默认按 input 原价计算（避免 discount=0 除零，直接用无折扣价 * discount）
    undiscounted_input = pricing.get("input_price_per_1k", 0.0)
    cache_write_price = pricing.get("cache_write_price_per_1k", undiscounted_input) * discount

    cost_input = (input_tokens / 1000) * input_price
    cost_output = (output_tokens / 1000) * output_price
    cost_cache_hit = (cache_hit / 1000) * cache_hit_price
    cost_cache_write = (cache_write / 1000) * cache_write_price

    return {
        "input_cost": round(cost_input, 6),
        "output_cost": round(cost_output, 6),
        "cache_hit_cost": round(cost_cache_hit, 6),
        "cache_write_cost": round(cost_cache_write, 6),
        "total_cost": round(cost_input + cost_output + cost_cache_hit + cost_cache_write, 6),
        "model": model,
        "discount_applied": discount,
    }


def calculate_local_cost(total_tokens: int, duration_seconds: float | None = None,
                         config_path: str | None = None) -> dict:
    """Calculate local Ollama cost based on electricity consumption."""
    pricing = get_model_pricing("deepseek-8b-local", config_path)
    tokens_per_second = pricing.get("tokens_per_second_avg", 50)
    gpu_watts = pricing.get("gpu_power_watts", 450)
    electricity_price = pricing.get("electricity_price_rmb_per_kwh", 0.6)

    if duration_seconds is not None:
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
