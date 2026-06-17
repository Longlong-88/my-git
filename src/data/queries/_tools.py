"""工具使用和延迟统计查询。"""

import pandas as pd

from src.core.database import Database


def get_tool_usage_stats(db: Database) -> pd.DataFrame:
    """Aggregated tool usage across all sessions."""
    rows = db.fetch_all("""
        SELECT tool_name,
               COUNT(*) as call_count,
               SUM(estimated_input_tokens) as total_input_tokens,
               SUM(estimated_result_tokens) as total_result_tokens,
               AVG(tool_input_size) as avg_input_size,
               AVG(tool_result_size) as avg_result_size
        FROM tool_events
        GROUP BY tool_name
        ORDER BY call_count DESC
    """)
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame([{
        "tool": r["tool_name"],
        "calls": r["call_count"],
        "total_input_tokens": r["total_input_tokens"],
        "total_result_tokens": r["total_result_tokens"],
        "avg_input_size": round(r["avg_input_size"], 1) if r["avg_input_size"] else 0,
        "avg_result_size": round(r["avg_result_size"], 1) if r["avg_result_size"] else 0,
    } for r in rows])


def get_tool_latency_stats(db: Database) -> pd.DataFrame:
    """Average latency per tool type."""
    rows = db.fetch_all("""
        SELECT tool_name,
               COUNT(*) as call_count,
               AVG(latency_ms) as avg_latency_ms,
               MAX(latency_ms) as max_latency_ms
        FROM tool_events
        GROUP BY tool_name
        ORDER BY avg_latency_ms DESC
    """)
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame([{
        "tool": r["tool_name"],
        "calls": r["call_count"],
        "avg_latency_ms": round(r["avg_latency_ms"], 1) if r["avg_latency_ms"] else 0,
        "max_latency_ms": r["max_latency_ms"] or 0,
    } for r in rows])
