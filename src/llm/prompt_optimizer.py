"""基于 LLM 的提示词优化。

使用 Ollama（本地）或 DeepSeek API 分析和优化提示词以提高 Token 效率。
LLM 在保持意图的同时更简洁地重写提示词，tiktoken 测量实际的 Token 节省量。
"""

import os

from src.analysis.settings_loader import get_deepseek_api_config, get_ollama_config
from src.core.token_counter import count_tokens
from src.llm.utils import parse_llm_response

SYSTEM_PROMPT = (
    "You are a prompt optimization expert. Given a user's prompt to an AI assistant, "
    "rewrite it to be more concise while preserving ALL intent, requirements, and context. "
    "Remove redundancy, tighten wording, and eliminate filler. "
    "Return ONLY valid JSON with no markdown formatting:\n"
    '{"optimized_prompt": "<the rewritten prompt>", "suggestions": ["<specific change 1>", "<specific change 2>"]}'
)


def estimate_token_savings(original: str, optimized: str) -> dict:
    """Measure actual token difference between two texts using tiktoken."""
    orig_tokens = count_tokens(original)
    opt_tokens = count_tokens(optimized)
    saved = orig_tokens - opt_tokens
    return {
        "original_tokens": orig_tokens,
        "optimized_tokens": opt_tokens,
        "tokens_saved": saved,
        "savings_pct": round(saved / orig_tokens * 100, 2) if orig_tokens > 0 else 0.0,
    }


def analyze_prompt_with_ollama(prompt_text: str, ollama_config: dict | None = None) -> dict:
    """Send a prompt to local Ollama for optimization analysis."""
    config = ollama_config or get_ollama_config()

    try:
        import ollama
    except ImportError:
        return {"error": "ollama package not installed", "available": False}

    host = config.get("host", "http://localhost:11434")
    model = config.get("model", "deepseek-8b")
    timeout = config.get("timeout", 60)

    try:
        client = ollama.Client(host=host, timeout=timeout)
        response = client.chat(
            model=model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"Optimize this prompt:\n\n{prompt_text}"},
            ],
            options={"temperature": 0.3},
        )
    except Exception as e:
        return {"error": f"Ollama API error: {e}", "available": False, "host": host}

    content = response.get("message", {}).get("content", "")
    parsed = parse_llm_response(content)
    if "error" in parsed:
        parsed["available"] = True
        parsed["provider"] = "ollama"
        return parsed

    optimized = parsed.get("optimized_prompt", prompt_text)
    savings = estimate_token_savings(prompt_text, optimized)

    return {
        "original_tokens": savings["original_tokens"],
        "optimized_text": optimized,
        "optimized_tokens": savings["optimized_tokens"],
        "tokens_saved": savings["tokens_saved"],
        "savings_pct": savings["savings_pct"],
        "suggestions": parsed.get("suggestions", []),
        "provider": "ollama",
        "model": model,
        "available": True,
    }


def analyze_prompt_with_deepseek(prompt_text: str, api_config: dict | None = None) -> dict:
    """Send a prompt to DeepSeek API (via openai client) for optimization analysis."""
    config = api_config or get_deepseek_api_config()

    api_key_env = config.get("api_key_env", "DEEPSEEK_API_KEY")
    api_key = os.environ.get(api_key_env)
    if not api_key:
        return {
            "error": f"Environment variable {api_key_env} not set",
            "available": False,
        }

    try:
        from openai import OpenAI
    except ImportError:
        return {"error": "openai package not installed", "available": False}

    base_url = config.get("base_url", "https://api.deepseek.com")
    timeout = config.get("timeout", 120)

    try:
        client = OpenAI(api_key=api_key, base_url=base_url, timeout=timeout)
        response = client.chat.completions.create(
            model="deepseek-chat",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"Optimize this prompt:\n\n{prompt_text}"},
            ],
            temperature=0.3,
        )
    except Exception as e:
        return {"error": f"DeepSeek API error: {e}", "available": False}

    content = response.choices[0].message.content if response.choices else ""
    parsed = parse_llm_response(content)  # type: ignore[arg-type]
    if "error" in parsed:
        parsed["available"] = True
        parsed["provider"] = "deepseek"
        return parsed

    optimized = parsed.get("optimized_prompt", prompt_text)
    savings = estimate_token_savings(prompt_text, optimized)

    return {
        "original_tokens": savings["original_tokens"],
        "optimized_text": optimized,
        "optimized_tokens": savings["optimized_tokens"],
        "tokens_saved": savings["tokens_saved"],
        "savings_pct": savings["savings_pct"],
        "suggestions": parsed.get("suggestions", []),
        "provider": "deepseek",
        "model": "deepseek-chat",
        "available": True,
    }


def optimize_prompt(prompt_text: str, provider: str = "ollama") -> dict:
    """Main entry point: analyze a prompt and return optimization suggestions.

    Args:
        prompt_text: The prompt to optimize.
        provider: "ollama" or "deepseek".

    Returns:
        Dict with original_tokens, optimized_text, optimized_tokens, tokens_saved,
        savings_pct, suggestions, provider, available, and optionally error.
    """
    if not prompt_text or not prompt_text.strip():
        return {"error": "No prompt text provided", "available": False}

    if provider == "deepseek":
        return analyze_prompt_with_deepseek(prompt_text)
    return analyze_prompt_with_ollama(prompt_text)
