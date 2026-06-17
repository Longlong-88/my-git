"""LLM 驱动的瓶颈分析器 — 识别系统性能问题。

收集 5 个维度的指标（数据库、缓存、代码结构、模型选择、Token 效率），
可选发送给 LLM 进行瓶颈识别，并返回结构化的 BottleneckReport。
"""

from __future__ import annotations

from typing import Any

from src.analysis.anomaly_detector import detect_all_anomalies
from src.analysis.rule_engine import evaluate_all_rules, rule_to_category
from src.analysis.settings_loader import get_deepseek_api_config, get_ollama_config
from src.core.database import Database
from src.llm.utils import parse_llm_response

SYSTEM_PROMPT = (
    "You are a system performance optimization expert. Analyze the provided "
    "metrics from an AI cost-control system and identify the top bottlenecks. "
    "For each bottleneck, provide: category, severity (high/medium/low), "
    "estimated_monthly_impact_rmb, evidence (specific data points), and an "
    "actionable suggestion. Be specific and data-driven. "
    "Return ONLY valid JSON with no markdown formatting:\n"
    '{"bottlenecks": [{"category": "database|cache|code_structure|model_selection|token_efficiency", '
    '"severity": "high|medium|low", "title": "...", "description": "...", '
    '"estimated_monthly_impact_rmb": 0.0, "evidence": "...", "suggestion": "..."}]}'
)

CATEGORIES = frozenset({
    "database", "cache", "code_structure", "model_selection", "token_efficiency",
})


def _collect_system_metrics(db: Database) -> dict[str, Any]:
    """Gather system-level metrics for bottleneck analysis."""
    metrics: dict[str, Any] = {}

    # Database: table counts, indexes
    idx_rows = db.fetch_all(
        "SELECT name, tbl_name FROM sqlite_master WHERE type='index' "
        "AND tbl_name IN ('sessions', 'cost_summaries', 'tool_events', "
        "'daily_aggregates', 'optimization_log')"
    )
    metrics["database_indexes"] = [dict(r) for r in idx_rows] if idx_rows else []

    row_counts = db.fetch_all(
        "SELECT 'sessions' as tbl, COUNT(*) as cnt FROM sessions "
        "UNION ALL SELECT 'cost_summaries', COUNT(*) FROM cost_summaries "
        "UNION ALL SELECT 'tool_events', COUNT(*) FROM tool_events "
        "UNION ALL SELECT 'optimization_log', COUNT(*) FROM optimization_log"
    )
    metrics["table_row_counts"] = {r["tbl"]: r["cnt"] for r in row_counts} if row_counts else {}

    # Cache: from optimization_log and daily_aggregates
    cache_hit = db.fetch_one(
        "SELECT AVG(total_cache_hit_tokens * 1.0 / MAX(total_input_tokens, 1)) as avg_hit_rate "
        "FROM cost_summaries WHERE total_input_tokens > 0"
    )
    metrics["avg_cache_hit_rate"] = round(cache_hit["avg_hit_rate"], 4) if cache_hit and cache_hit["avg_hit_rate"] else 0.0

    # Tool patterns
    tool_rows = db.fetch_all(
        "SELECT tool_name, COUNT(*) as cnt, AVG(tool_input_size) as avg_input, "
        "AVG(tool_result_size) as avg_result "
        "FROM tool_events GROUP BY tool_name ORDER BY cnt DESC LIMIT 20"
    )
    metrics["tool_stats"] = [dict(r) for r in tool_rows] if tool_rows else []

    # Repeated tool calls
    repeat_rows = db.fetch_all(
        "SELECT session_id, tool_name, COUNT(*) as cnt "
        "FROM tool_events GROUP BY session_id, tool_name HAVING cnt >= 3 "
        "ORDER BY cnt DESC LIMIT 20"
    )
    metrics["repeated_tool_calls"] = [dict(r) for r in repeat_rows] if repeat_rows else []

    # Model usage distribution
    model_rows = db.fetch_all(
        "SELECT COALESCE(cs.model, s.model_used) as model, COUNT(*) as cnt, "
        "SUM(cs.total_cost_rmb) as total_cost "
        "FROM sessions s LEFT JOIN cost_summaries cs ON cs.session_id = s.id "
        "GROUP BY model ORDER BY total_cost DESC"
    )
    metrics["model_usage"] = [dict(r) for r in model_rows] if model_rows else []

    # Token efficiency (bottom 10)
    eff_rows = db.fetch_all(
        "SELECT session_id, total_input_tokens, total_output_tokens, "
        "total_cost_rmb, tokens_per_rmb "
        "FROM cost_summaries WHERE tokens_per_rmb > 0 "
        "ORDER BY tokens_per_rmb ASC LIMIT 10"
    )
    metrics["low_efficiency_sessions"] = [dict(r) for r in eff_rows] if eff_rows else []

    # Optimization log summary
    opt_summary = db.fetch_one(
        "SELECT COUNT(*) as total, "
        "SUM(CASE WHEN was_applied=1 THEN 1 ELSE 0 END) as applied, "
        "SUM(potential_savings_rmb) as potential_savings "
        "FROM optimization_log"
    )
    if opt_summary:
        metrics["optimization_summary"] = dict(opt_summary)

    return metrics


def _build_analysis_prompt(metrics: dict, rule_findings: list[dict],
                           anomalies: dict) -> str:
    """Build a structured prompt from system metrics for LLM analysis."""
    parts = ["Analyze the following AI cost-control system metrics for bottlenecks:\n"]

    parts.append("## Table Row Counts")
    for tbl, cnt in metrics.get("table_row_counts", {}).items():
        parts.append(f"  {tbl}: {cnt} rows")

    parts.append(f"\n## Cache Hit Rate: {metrics.get('avg_cache_hit_rate', 0):.2%}")

    parts.append("\n## Model Usage Distribution")
    for m in metrics.get("model_usage", [])[:10]:
        parts.append(f"  {m['model']}: {m['cnt']} sessions, ¥{m.get('total_cost', 0):.4f}")

    parts.append("\n## Top Tool Call Patterns")
    for t in metrics.get("tool_stats", [])[:10]:
        parts.append(f"  {t['tool_name']}: {t['cnt']} calls (avg input={t.get('avg_input', 0):.0f})")

    if metrics.get("repeated_tool_calls"):
        parts.append("\n## Repeated Tool Calls (>=3 same tool per session)")
        for r in metrics["repeated_tool_calls"][:5]:
            parts.append(f"  Session {r['session_id'][:16]}... {r['tool_name']}: {r['cnt']}x")

    if metrics.get("low_efficiency_sessions"):
        parts.append("\n## Low Token Efficiency Sessions")
        for s in metrics["low_efficiency_sessions"][:5]:
            parts.append(f"  {s['session_id'][:16]}...: {s.get('tokens_per_rmb', 0):.0f} tok/¥")

    if rule_findings:
        parts.append(f"\n## Rule Engine Findings ({len(rule_findings)} total)")
        for f in rule_findings[:10]:
            parts.append(f"  [{f.get('severity', '?')}] {f.get('rule_name', '?')}: {f.get('detected_pattern', '')[:120]}")

    if anomalies:
        cost_anoms = anomalies.get("cost_anomalies", [])
        if cost_anoms:
            parts.append(f"\n## Cost Anomalies ({len(cost_anoms)} detected)")

    prompt = "\n".join(parts)
    if len(prompt) > 6000:
        prompt = prompt[:6000] + "\n... (truncated)"
    return prompt


def _analyze_with_ollama(metrics: dict, rule_findings: list[dict],
                         anomalies: dict) -> dict:
    """Send system metrics to local Ollama for bottleneck analysis."""
    config = get_ollama_config()
    try:
        import ollama
    except ImportError:
        return {"error": "ollama package not installed", "available": False}

    host = config.get("host", "http://localhost:11434")
    model = config.get("model", "deepseek-8b")
    timeout = config.get("timeout", 120)

    prompt = _build_analysis_prompt(metrics, rule_findings, anomalies)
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
    return parse_llm_response(content)


def _analyze_with_deepseek(metrics: dict, rule_findings: list[dict],
                           anomalies: dict) -> dict:
    """Send system metrics to DeepSeek API for bottleneck analysis."""
    import os

    config = get_deepseek_api_config()
    api_key_env = config.get("api_key_env", "DEEPSEEK_API_KEY")
    api_key = os.environ.get(api_key_env)
    if not api_key:
        return {"error": f"Environment variable {api_key_env} not set", "available": False}

    try:
        from openai import OpenAI
    except ImportError:
        return {"error": "openai package not installed", "available": False}

    base_url = config.get("base_url", "https://api.deepseek.com")
    timeout = config.get("timeout", 120)

    prompt = _build_analysis_prompt(metrics, rule_findings, anomalies)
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
    return parse_llm_response(content)  # type: ignore[arg-type]


def _rule_based_bottlenecks(metrics: dict, rule_findings: list[dict]) -> list[dict]:
    """Generate bottlenecks from rule engine findings alone (LLM fallback)."""
    bottlenecks: list[dict] = []

    # Cache hit rate analysis
    hit_rate = metrics.get("avg_cache_hit_rate", 0)
    if hit_rate < 0.05:
        bottlenecks.append({
            "category": "cache", "severity": "high",
            "title": "Low Cache Hit Rate",
            "description": f"Average cache hit rate is only {hit_rate:.2%}",
            "estimated_monthly_impact_rmb": 0.0, "evidence": f"avg_cache_hit_rate = {hit_rate:.4f}",
            "suggestion": "Enable prompt caching and increase cache TTL to improve hit rates",
        })

    # Model usage: check for expensive model dominance
    for m in metrics.get("model_usage", []):
        if m.get("model", "").endswith("-pro") and m.get("cnt", 0) > 5:
            bottlenecks.append({
                "category": "model_selection", "severity": "medium",
                "title": f"Heavy usage of expensive model: {m['model']}",
                "description": f"{m['cnt']} sessions using {m['model']} at ¥{m.get('total_cost', 0):.4f} total",
                "estimated_monthly_impact_rmb": round(m.get("total_cost", 0) * 0.3, 4),
                "evidence": f"Model {m['model']} used in {m['cnt']} sessions",
                "suggestion": "Consider using flash or local model for simpler tasks",
            })

    # Tool overuse
    for t in metrics.get("tool_stats", []):
        if t["cnt"] > 50:
            bottlenecks.append({
                "category": "code_structure", "severity": "medium",
                "title": f"High tool call frequency: {t['tool_name']}",
                "description": f"{t['tool_name']} called {t['cnt']} times",
                "estimated_monthly_impact_rmb": round(t["cnt"] * 0.001, 4),
                "evidence": f"tool_stats: {t['tool_name']} count={t['cnt']}",
                "suggestion": "Batch or reduce redundant tool calls",
            })

    # Low efficiency sessions
    low_eff = metrics.get("low_efficiency_sessions", [])
    if low_eff:
        worst = low_eff[0]
        bottlenecks.append({
            "category": "token_efficiency", "severity": "medium",
            "title": "Low Token Efficiency Sessions Detected",
            "description": f"Session {worst['session_id'][:16]}... has only {worst.get('tokens_per_rmb', 0):.0f} tokens/¥",
            "estimated_monthly_impact_rmb": round(worst.get("total_cost_rmb", 0) * 0.2, 4),
            "evidence": f"{len(low_eff)} sessions with low tokens_per_rmb",
            "suggestion": "Optimize prompts and reduce unnecessary context in these sessions",
        })

    # Map rule findings to bottlenecks
    severity_order = {"high": 0, "medium": 1, "low": 2}
    sorted_findings = sorted(rule_findings,
                             key=lambda f: severity_order.get(f.get("severity", "low"), 99))
    for f in sorted_findings[:5]:
        if f.get("potential_savings_rmb", 0) > 0:
            bottlenecks.append({
                "category": rule_to_category(f.get("rule_name", "")),
                "severity": f.get("severity", "low"),
                "title": f"Rule: {f.get('rule_name', '')}",
                "description": f.get("detected_pattern", "")[:200],
                "estimated_monthly_impact_rmb": round(f.get("potential_savings_rmb", 0), 4),
                "evidence": f"Rule engine finding: {f.get('rule_name')}",
                "suggestion": f.get("suggestion", ""),
            })

    return bottlenecks




def analyze_bottlenecks(db: Database, use_llm: bool = False,
                        llm_provider: str = "ollama") -> dict[str, Any]:
    """Main entry point: collect metrics + rule findings + anomalies, produce bottlenecks.

    Returns:
        {"bottlenecks": [...], "metrics": {...}, "llm_used": bool, "llm_provider": str|None}
    """
    metrics = _collect_system_metrics(db)
    rule_findings = evaluate_all_rules(db)
    anomalies = detect_all_anomalies(db)

    bottlenecks: list[dict] = []
    llm_used = False
    llm_provider_used = None

    if use_llm:
        if llm_provider == "deepseek":
            result = _analyze_with_deepseek(metrics, rule_findings, anomalies)
        else:
            result = _analyze_with_ollama(metrics, rule_findings, anomalies)

        if "error" not in result:
            raw_bottlenecks = result.get("bottlenecks", [])
            for b in raw_bottlenecks:
                if b.get("category") in CATEGORIES:
                    bottlenecks.append({
                        "category": b["category"],
                        "severity": b.get("severity", "medium"),
                        "title": b.get("title", ""),
                        "description": b.get("description", ""),
                        "estimated_monthly_impact_rmb": float(b.get("estimated_monthly_impact_rmb", 0)),
                        "evidence": b.get("evidence", ""),
                        "suggestion": b.get("suggestion", ""),
                    })
            llm_used = True
            llm_provider_used = llm_provider

    # Fall back to rule-based if LLM produced no results or was disabled
    if not bottlenecks:
        bottlenecks = _rule_based_bottlenecks(metrics, rule_findings)

    # Deduplicate by title
    seen = set()
    unique = []
    for b in bottlenecks:
        if b["title"] not in seen:
            seen.add(b["title"])
            unique.append(b)

    severity_order = {"high": 0, "medium": 1, "low": 2}
    unique.sort(key=lambda b: (severity_order.get(b["severity"], 99),
                                -b["estimated_monthly_impact_rmb"]))

    return {
        "bottlenecks": unique,
        "metrics_summary": {
            "table_row_counts": metrics.get("table_row_counts", {}),
            "avg_cache_hit_rate": metrics.get("avg_cache_hit_rate", 0),
            "model_count": len(metrics.get("model_usage", [])),
            "tool_types": len(metrics.get("tool_stats", [])),
            "rule_findings_count": len(rule_findings),
            "anomaly_count": len(anomalies.get("cost_anomalies", [])),
        },
        "llm_used": llm_used,
        "llm_provider": llm_provider_used,
    }
