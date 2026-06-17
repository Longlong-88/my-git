"""数据库查询分析 — EXPLAIN ANALYZE 辅助工具 + 慢查询日志。

用法::

    from src.core.query_analyzer import explain, analyze_slow_queries

    plan = explain(db, "SELECT * FROM sessions WHERE project_name = ?", ("myproj",))
    slow_queries = analyze_slow_queries(db, min_duration_ms=500)
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from functools import wraps
from typing import Any

from src.core.database import Database

logger = logging.getLogger("cost_control.query_analyzer")


def explain(
    db: Database,
    sql: str,
    params: tuple | list | dict = (),
) -> list[dict]:
    """Run EXPLAIN QUERY PLAN on a SQL statement and return the plan rows.

    Returns a list of dicts with keys: id, parent, detail.
    """
    is_query = sql.strip().upper().startswith("SELECT")
    prefix = "EXPLAIN QUERY PLAN " if is_query else "EXPLAIN "
    try:
        rows = db.fetch_all(prefix + sql, params)
        return [dict(r) for r in rows]
    except Exception:
        logger.debug("EXPLAIN 在 %s 上失败", sql[:120], exc_info=True)
        return []


def explain_analyze(
    db: Database,
    sql: str,
    params: tuple | list | dict = (),
) -> str:
    """Run EXPLAIN on a statement and return a formatted text plan.

    For SQLite this runs EXPLAIN QUERY PLAN. For PostgreSQL it would use
    EXPLAIN (ANALYZE, FORMAT TEXT).
    """
    rows = explain(db, sql, params)
    if not rows:
        return "No plan available."

    lines = ["Query Plan:", "-" * 60]
    for r in rows:
        pid = r.get("parent", 0)
        detail = r.get("detail", r.get("QUERY PLAN", str(r)))
        indent = "  " * (int(pid) if pid else 0)
        lines.append(f"{indent}{detail}")
    return "\n".join(lines)


def profile_query(
    db: Database,
    sql: str,
    params: tuple | list | dict = (),
) -> dict[str, Any]:
    """Execute a query and return timing + row count + plan.

    Returns:
        Dict with ``rows``, ``duration_ms``, ``row_count``, ``plan``.
    """
    start = time.perf_counter()
    rows = db.fetch_all(sql, params)
    duration_ms = round((time.perf_counter() - start) * 1000, 2)
    plan = explain_analyze(db, sql, params)

    return {
        "duration_ms": duration_ms,
        "row_count": len(rows),
        "plan": plan,
    }


def slow_query_logger(min_duration_ms: float = 500) -> Callable:
    """Decorator that logs database operations exceeding a time threshold.

    Usage::

        @slow_query_logger(min_duration_ms=200)
        def expensive_query(db, ...):
            ...
    """

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            start = time.perf_counter()
            result = func(*args, **kwargs)
            duration_ms = (time.perf_counter() - start) * 1000
            if duration_ms >= min_duration_ms:
                logger.warning(
                    "慢查询：%s（%.1fms, 阈值=%.0fms）",
                    func.__name__,
                    duration_ms,
                    min_duration_ms,
                )
            return result

        return wrapper

    return decorator
