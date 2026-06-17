"""基于 LLM 的根因分析。

使用 Ollama（本地）或 DeepSeek API 分析成本异常证据，
提供超出规则匹配的更深层根因洞察。
"""

import os

from src.analysis.settings_loader import get_deepseek_api_config, get_ollama_config, get_rca_config
from src.llm.utils import parse_llm_response

SYSTEM_PROMPT = (
    "You are a cost optimization expert analyzing AI/LLM usage patterns. "
    "Given evidence about anomalous cost spikes (session data, token usage, "
    "tool calls, budget alerts, model comparisons, and rule-based pattern matches), "
    "your task is to identify the root cause of the cost anomaly.\n\n"
    "Return ONLY valid JSON with no markdown formatting:\n"
    '{"primary_cause": "<one sentence root cause>", '
    '"explanation": "<2-3 paragraph detailed analysis>", '
    '"contributing_factors": ["<factor 1>", "<factor 2>"], '
    '"recommendations": [{"title": "...", "description": "...", "estimated_savings_rmb": 0.0}], '
    '"confidence": 0.0-1.0, '
    '"is_anomaly": true/false, '
    '"severity": "minor|moderate|severe"}'
)


def _build_analysis_prompt(evidence: dict, pattern_matches: list[dict]) -> str:
    """Construct a structured prompt from evidence and pattern matches."""
    parts = ["## Cost Anomaly Evidence\n"]

    # Session summaries
    sessions = evidence.get("sessions", [])
    if sessions:
        parts.append("### Anomalous Sessions")
        for s in sessions[:5]:
            parts.append(
                f"- Session {s.get('session_id', '?')}: model={s.get('model', '?')}, "
                f"cost={s.get('total_cost_rmb', 0):.2f} RMB, "
                f"tokens={s.get('total_tokens', 0)}, "
                f"tool_calls={s.get('tool_calls_count', 0)}, "
                f"project={s.get('project_name', '?')}"
            )

    # Model usage comparison
    model_comparisons = evidence.get("model_comparisons", [])
    if model_comparisons:
        parts.append("\n### Model Usage Comparison (anomaly vs baseline)")
        for mc in model_comparisons[:5]:
            parts.append(
                f"- {mc.get('model', '?')}: "
                f"anomalous avg cost={mc.get('anomaly_avg_cost', 0):.2f} vs "
                f"baseline avg cost={mc.get('baseline_avg_cost', 0):.2f}"
            )

    # Tool event stats
    tool_stats = evidence.get("tool_stats", {})
    if tool_stats:
        parts.append("\n### Tool Call Statistics")
        for tool_name, count in sorted(tool_stats.items(), key=lambda x: -x[1])[:10]:
            parts.append(f"- {tool_name}: {count} calls")

    # Budget alerts
    budget_alerts = evidence.get("budget_alerts", [])
    if budget_alerts:
        parts.append("\n### Related Budget Alerts")
        for a in budget_alerts[:5]:
            parts.append(
                f"- [{a.get('alert_level', '?')}] {a.get('alert_title', '?')}: "
                f"spend={a.get('current_spend', 0):.2f}/{a.get('monthly_limit', 0):.2f} "
                f"({a.get('spend_pct', 0):.1f}%)"
            )

    # Daily aggregates
    daily = evidence.get("daily_aggregates", [])
    if daily:
        parts.append("\n### Daily Cost Trend")
        for d in daily[:14]:
            parts.append(f"- {d.get('date', '?')}: {d.get('total_cost_rmb', 0):.2f} RMB")

    # Rule-based pattern matches
    if pattern_matches:
        parts.append("\n## Rule-Based Pattern Matches")
        for p in pattern_matches:
            parts.append(
                f"- [{p.get('pattern_name', '?')}] confidence={p.get('confidence', 0):.2f}: "
                f"{p.get('description', '?')}"
            )

    prompt = "\n".join(parts)

    # Truncate to stay within context limits
    rca_config = get_rca_config()
    max_tokens = rca_config.get("llm", {}).get("max_context_tokens", 3000)
    # Rough estimate: 1 token ~ 4 chars
    max_chars = max_tokens * 4
    if len(prompt) > max_chars:
        prompt = prompt[:max_chars] + "\n\n[Evidence truncated due to length]"

    return prompt


def analyze_root_cause_with_ollama(
    evidence: dict, pattern_matches: list[dict], config: dict | None = None,
) -> dict:
    """Send evidence to local Ollama for RCA."""
    ollama_config = config or get_ollama_config()

    try:
        import ollama
    except ImportError:
        return {"error": "ollama package not installed", "available": False}

    host = ollama_config.get("host", "http://localhost:11434")
    model = ollama_config.get("model", "deepseek-8b")
    timeout = ollama_config.get("timeout", 60)

    prompt = _build_analysis_prompt(evidence, pattern_matches)

    try:
        client = ollama.Client(host=host, timeout=timeout)
        response = client.chat(
            model=model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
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
        parsed["model"] = model
        return parsed

    return {
        "primary_cause": parsed.get("primary_cause", ""),
        "explanation": parsed.get("explanation", ""),
        "contributing_factors": parsed.get("contributing_factors", []),
        "recommendations": parsed.get("recommendations", []),
        "confidence": parsed.get("confidence", 0.5),
        "is_anomaly": parsed.get("is_anomaly", True),
        "severity": parsed.get("severity", "moderate"),
        "provider": "ollama",
        "model": model,
        "available": True,
    }


def analyze_root_cause_with_deepseek(
    evidence: dict, pattern_matches: list[dict], config: dict | None = None,
) -> dict:
    """Send evidence to DeepSeek API for RCA."""
    api_config = config or get_deepseek_api_config()

    api_key_env = api_config.get("api_key_env", "DEEPSEEK_API_KEY")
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

    base_url = api_config.get("base_url", "https://api.deepseek.com")
    timeout = api_config.get("timeout", 120)

    prompt = _build_analysis_prompt(evidence, pattern_matches)

    try:
        client = OpenAI(api_key=api_key, base_url=base_url, timeout=timeout)
        response = client.chat.completions.create(
            model="deepseek-chat",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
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

    return {
        "primary_cause": parsed.get("primary_cause", ""),
        "explanation": parsed.get("explanation", ""),
        "contributing_factors": parsed.get("contributing_factors", []),
        "recommendations": parsed.get("recommendations", []),
        "confidence": parsed.get("confidence", 0.5),
        "is_anomaly": parsed.get("is_anomaly", True),
        "severity": parsed.get("severity", "moderate"),
        "provider": "deepseek",
        "model": "deepseek-chat",
        "available": True,
    }


def analyze_root_cause_with_llm(
    evidence: dict, pattern_matches: list[dict],
    provider: str = "ollama", config: dict | None = None,
) -> dict:
    """Main entry point: perform LLM-based root cause analysis.

    Args:
        evidence: Collected session/cost/token/tool evidence dict.
        pattern_matches: List of rule-based pattern match dicts.
        provider: "ollama" or "deepseek".
        config: Provider-specific config override.

    Returns:
        Dict with root cause analysis results or error info on failure.
    """
    if provider == "deepseek":
        return analyze_root_cause_with_deepseek(evidence, pattern_matches, config)
    return analyze_root_cause_with_ollama(evidence, pattern_matches, config)
