"""NLQ Engine — Natural Language to SQL for cost data queries.

Two-tier strategy:
1. Pre-built template matching (fast, no LLM cost)
2. LLM-based SQL generation (fallback for complex/novel questions)

All generated SQL is validated (SELECT-only) before execution.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Generator
from typing import Any

from src.core.database import Database

_logger = logging.getLogger(__name__)

# Schema metadata injected into LLM prompts for context
SCHEMA_CONTEXT = """Available tables and columns (SQLite):

sessions: id, model_used, project_name, cwd, status, started_at, ended_at
cost_summaries: session_id, project_name, model, total_input_tokens,
  total_output_tokens, total_cache_hit_tokens, total_cost_rmb, api_cost_rmb,
  local_cost_rmb, tool_calls_count, duration_minutes, created_at
daily_aggregates: date, total_sessions, total_input_tokens, total_output_tokens,
  total_cost_rmb, api_cost_rmb, local_cost_rmb, dominant_model
token_usage: session_id, model, input_tokens, output_tokens, cache_hit_tokens, cost_total
model_router_log: session_id, selected_model, complexity_score,
  actual_estimated_cost_rmb, would_have_cost_rmb_if_v4
budgets: name, project_name, monthly_limit_rmb, current_spend_rmb,
  warning_pct, critical_pct, enabled
tool_events: session_id, tool_name, call_count
"""

# Pre-built templates with keyword matching patterns
PREBUILT_TEMPLATES: list[dict[str, Any]] = [
    {
        "keywords": ["最贵", "花费最多", "消耗最多", "top cost", "most expensive", "哪个项目", "哪些项目"],
        "sql": """SELECT project_name, ROUND(SUM(total_cost_rmb), 6) as total_cost
FROM cost_summaries GROUP BY project_name
ORDER BY total_cost DESC LIMIT 10""",
        "chart": {"chart_type": "bar", "x_key": "project_name", "y_key": "total_cost",
                   "title": "Top Projects by Cost"},
    },
    {
        "keywords": ["趋势", "变化", "趋势图", "trend", "over time", "走势"],
        "sql": """SELECT date, total_cost_rmb, total_sessions
FROM daily_aggregates ORDER BY date DESC LIMIT 30""",
        "chart": {"chart_type": "line", "x_key": "date", "y_key": "total_cost_rmb",
                   "title": "Cost Trend (Last 30 Days)"},
    },
    {
        "keywords": ["模型", "分布", "占比", "model", "which model"],
        "sql": """SELECT model, COUNT(*) as sessions, ROUND(SUM(total_cost_rmb), 6) as total_cost
FROM cost_summaries GROUP BY model""",
        "chart": {"chart_type": "pie", "x_key": "model", "y_key": "total_cost",
                   "title": "Cost by Model"},
    },
    {
        "keywords": ["异常", "偏高", "spike", "abnormal", "unusual", "异常高"],
        "sql": """SELECT cs.session_id, cs.model, ROUND(cs.total_cost_rmb, 6) as total_cost_rmb,
       cs.tool_calls_count, cs.duration_minutes, s.started_at
FROM cost_summaries cs JOIN sessions s ON cs.session_id = s.id
WHERE cs.total_cost_rmb > (SELECT AVG(total_cost_rmb) * 3 FROM cost_summaries)
ORDER BY cs.total_cost_rmb DESC LIMIT 20""",
        "chart": {"chart_type": "bar", "x_key": "session_id", "y_key": "total_cost_rmb",
                   "title": "Abnormal Cost Sessions"},
    },
    {
        "keywords": ["今天", "今天花了", "昨日", "昨天", "today", "yesterday", "最近一天"],
        "sql": """SELECT date, total_cost_rmb, total_sessions, total_input_tokens,
       total_output_tokens FROM daily_aggregates ORDER BY date DESC LIMIT 2""",
        "chart": None,
    },
    {
        "keywords": ["预算", "超支", "还剩", "budget", "remaining", "overspent"],
        "sql": """SELECT name, project_name, monthly_limit_rmb, current_spend_rmb,
       ROUND(current_spend_rmb * 100.0 / NULLIF(monthly_limit_rmb, 0), 1) as spend_pct,
       ROUND(monthly_limit_rmb - current_spend_rmb, 2) as remaining
FROM budgets WHERE enabled = 1 ORDER BY spend_pct DESC""",
        "chart": {"chart_type": "bar", "x_key": "name", "y_key": "spend_pct",
                   "title": "Budget Usage (%)"},
    },
    {
        "keywords": ["工具", "tool", "哪个工具", "tool usage", "工具使用"],
        "sql": """SELECT tool_name, SUM(call_count) as total_calls
FROM tool_events GROUP BY tool_name ORDER BY total_calls DESC LIMIT 10""",
        "chart": {"chart_type": "bar", "x_key": "tool_name", "y_key": "total_calls",
                   "title": "Most Used Tools"},
    },
    {
        "keywords": ["总花费", "总共花了", "total cost", "overall cost", "汇总", "花了多少"],
        "sql": """SELECT ROUND(SUM(total_cost_rmb), 6) as total_cost_rmb,
       COUNT(DISTINCT session_id) as total_sessions,
       SUM(total_input_tokens) as total_input_tokens,
       SUM(total_output_tokens) as total_output_tokens
FROM cost_summaries""",
        "chart": None,
    },
]

FORBIDDEN_KEYWORDS = [
    "INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "CREATE",
    "TRUNCATE", "EXEC", "EXECUTE", "GRANT", "REVOKE",
]


def _validate_sql(sql: str) -> bool:
    """Ensure the SQL is a safe SELECT-only statement."""
    stripped = sql.strip()
    if not stripped.upper().startswith("SELECT"):
        return False
    upper = stripped.upper()
    return not any(kw in upper for kw in FORBIDDEN_KEYWORDS)


def _match_template(question: str) -> dict | None:
    """Match a question against pre-built templates using keyword matching."""
    lower_q = question.lower()
    for template in PREBUILT_TEMPLATES:
        for kw in template["keywords"]:
            if kw.lower() in lower_q:
                return template
    return None


def _generate_sql_via_llm(question: str) -> str | None:
    """Attempt to generate SQL using an available LLM provider."""
    try:
        from src.analysis.settings_loader import get_rca_config
        config = get_rca_config()
        provider = config.get("llm_provider", "ollama")

        prompt = f"""You are a SQL expert. Given the database schema below, convert the
user's natural language question into a single SELECT-only SQL query for SQLite.

{SCHEMA_CONTEXT}

Rules:
- Return ONLY the SQL query, no explanation, no markdown formatting.
- Only SELECT statements are allowed.
- Use SQLite-compatible syntax.
- For relative dates like "last 7 days", use: date >= date('now', '-7 days')
- Limit results to at most 100 rows unless specified otherwise.

User question: {question}

SQL:"""

        if provider == "deepseek_api":
            return _call_deepseek(prompt)
        else:
            return _call_ollama(prompt)
    except Exception as e:
        _logger.warning("LLM 调用失败 (provider=%s): %s", provider, e)
        return None


def _call_ollama(prompt: str) -> str | None:
    import requests

    from src.analysis.settings_loader import get_ollama_config

    cfg = get_ollama_config()
    host = cfg.get("host", "http://localhost:11434")
    model = cfg.get("model", "deepseek-8b")
    try:
        resp = requests.post(
            f"{host}/api/generate",
            json={"model": model, "prompt": prompt, "stream": False},
            timeout=30,
        )
        data = resp.json()
        sql = data.get("response", "").strip()
        sql = re.sub(r"```\w*\n?", "", sql).replace("```", "")
        return sql.strip().rstrip(";")
    except Exception as e:
        _logger.warning("Ollama 调用失败: %s", e)
        return None


def _call_deepseek(prompt: str) -> str | None:
    import os

    from openai import OpenAI
    try:
        client = OpenAI(
            api_key=os.getenv("DEEPSEEK_API_KEY", ""),
            base_url="https://api.deepseek.com",
        )
        resp = client.chat.completions.create(
            model="deepseek-chat",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=500,
            temperature=0,
        )
        sql = resp.choices[0].message.content or ""
        sql = re.sub(r"```\w*\n?", "", sql).replace("```", "")
        return sql.strip().rstrip(";")
    except Exception as e:
        _logger.warning("DeepSeek API 调用失败: %s", e)
        return None


def _chunk_text(text: str, size: int = 3) -> Generator[str, None, None]:
    """将文本按指定字符数切块，用于模拟打字机流式输出效果。"""
    for i in range(0, len(text), size):
        yield text[i : i + size]


def _format_answer(question: str, data: list[dict], chart_config: dict | None) -> str:
    """Produce a human-readable natural language answer from query results."""
    if not data:
        return "查询没有返回数据，请尝试换一种问法。"

    count = len(data)
    if count == 1:
        row = data[0]
        parts = []
        for k, v in row.items():
            if v is not None:
                parts.append(f"- **{k}**: {v}")
        return "查询到 1 条结果：\n\n" + "\n".join(parts)

    return f"查询到 {count} 条结果，详见下方数据。" + (
        f" (图表: {chart_config['chart_type']})" if chart_config else ""
    )


class NLQEngine:
    """Natural Language Query engine for cost data exploration."""

    def __init__(self, db: Database) -> None:
        self._db = db

    def ask(self, question: str) -> dict:
        """Process a natural language question and return data + answer + chart."""
        # 1. Try template matching first (fast, reliable)
        template = _match_template(question)

        if template:
            sql = template["sql"]
            chart_config = template.get("chart")
            data = [dict(r) for r in self._db.fetch_all(sql)]
            answer = _format_answer(question, data, chart_config)
            return {
                "answer": answer,
                "data": data,
                "sql_query": sql,
                "chart_config": chart_config,
                "source": "template",
            }

        # 2. Try LLM-based SQL generation
        sql = _generate_sql_via_llm(question)
        if sql and _validate_sql(sql):
            try:
                rows = self._db.fetch_all(sql)
                data = [dict(r) for r in rows]
                answer = _format_answer(question, data, None)
                return {
                    "answer": answer,
                    "data": data,
                    "sql_query": sql,
                    "chart_config": None,
                    "source": "llm",
                }
            except Exception:
                pass  # Fall through to generic response

        # 3. Fallback
        return {
            "answer": (
                "抱歉，我暂时无法理解您的问题。请尝试：\n"
                '- **哪些项目花费最多？**\n'
                '- **最近7天的成本趋势**\n'
                '- **各模型的成本分布**\n'
                '- **当前预算使用情况**\n'
                '- **显示异常高成本的会话**'
            ),
            "data": [],
            "sql_query": None,
            "chart_config": None,
            "source": "fallback",
        }

    def ask_stream(self, question: str) -> Generator[dict[str, Any], None, None]:
        """流式处理自然语言问题，通过 Generator 逐事件产出。

        事件类型：
          - status:  处理阶段提示  {stage, message}
          - token:   逐段回答文本  {text}
          - result:  最终结构化结果 {sql_query, chart_config, data, source}
        """
        # Stage 1: 分析问题，尝试模板匹配
        yield {"type": "status", "stage": "analyzing", "message": "正在分析您的问题..."}

        template = _match_template(question)

        if template:
            yield {"type": "status", "stage": "matched", "message": "匹配到查询模板，正在查询数据..."}
            sql = template["sql"]
            chart_config = template.get("chart")
            data = [dict(r) for r in self._db.fetch_all(sql)]
            answer = _format_answer(question, data, chart_config)
            for chunk in _chunk_text(answer):
                yield {"type": "token", "text": chunk}
            yield {
                "type": "result",
                "sql_query": sql,
                "chart_config": chart_config,
                "data": data,
                "source": "template",
            }
            return

        # Stage 2: 模板未匹配，尝试 LLM 生成 SQL
        yield {"type": "status", "stage": "calling_llm", "message": "正在调用 AI 生成 SQL 查询..."}
        sql = _generate_sql_via_llm(question)

        if sql and _validate_sql(sql):
            yield {"type": "status", "stage": "executing", "message": "正在执行查询..."}
            try:
                rows = self._db.fetch_all(sql)
                data = [dict(r) for r in rows]
                answer = _format_answer(question, data, None)
                for chunk in _chunk_text(answer):
                    yield {"type": "token", "text": chunk}
                yield {
                    "type": "result",
                    "sql_query": sql,
                    "chart_config": None,
                    "data": data,
                    "source": "llm",
                }
                return
            except Exception:
                pass  # SQL 执行失败，落入兜底

        # Stage 3: 兜底 — 引导用户尝试预置问题
        fallback_text = (
            "抱歉，我暂时无法理解您的问题。请尝试：\n"
            "- **哪些项目花费最多？**\n"
            "- **最近7天的成本趋势**\n"
            "- **各模型的成本分布**\n"
            "- **当前预算使用情况**\n"
            "- **显示异常高成本的会话**"
        )
        for chunk in _chunk_text(fallback_text):
            yield {"type": "token", "text": chunk}
        yield {
            "type": "result",
            "sql_query": None,
            "chart_config": None,
            "data": [],
            "source": "fallback",
        }
