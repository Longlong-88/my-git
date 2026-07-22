"""数据库抽象层 — 封装 SQLAlchemy，支持 SQLite / PostgreSQL。

保持与原始 sqlite3 实现相同的公共 API。
"""

import logging
import os
import time
from collections.abc import Callable
from functools import wraps
from pathlib import Path
from typing import Any

from sqlalchemy.engine import CursorResult
from sqlalchemy.exc import OperationalError

from src.data import Base, create_engine_from_config, get_dialect_name, get_session
from src.data.engine import reset_engine

# 项目根目录 — 用于将相对路径解析为绝对路径
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

logger = logging.getLogger("cost_control.database")

# ── Retryable error detection ───────────────────────────────────────────

_RETRYABLE_PATTERNS = [
    "database is locked",
    "database table is locked",
    "deadlock",
    "serialization failure",
]

_MAX_RETRIES = 3
_BASE_DELAY_SECONDS = 0.05  # 50ms initial backoff

from src.core._wrappers import (  # noqa: E402
    _RowProxy,
    _SessionWrapper,
    _wrap_row,
    _wrap_rows,
)

# ── Schema / Seed (kept for backward compatibility & reference) ──────────

SCHEMA = ""  # Schema is now managed via SQLAlchemy models + Alembic

SEED_RULES_SQL = """
INSERT OR IGNORE INTO optimization_rules (rule_name, rule_type, condition_sql, threshold, suggestion, severity)
VALUES
('R1_OverlongPrompts', 'prompt_length',
 'SELECT session_id FROM token_usage WHERE input_tokens > 8000', 8000,
 '将长提示拆分为更小、更聚焦的提示。考虑使用 /compact 减少上下文。', 'medium'),
('R2_ProModelForSimpleTasks', 'model_selection',
 NULL, 0.3,
 '此任务复杂度较低，可使用 Flash (1/3成本) 或本地 8B (近乎免费)。', 'high'),
('R3_CacheMissPattern', 'cache_miss',
 NULL, 0.1,
 '缓存命中率偏低。保持提示结构一致以利用缓存，可大幅降低成本。', 'medium'),
('R4_ToolOveruse', 'tool_overuse',
 'SELECT session_id FROM cost_summaries WHERE tool_calls_count > 50', 50,
 '工具调用过多。考虑批量操作减少Token开销。', 'medium'),
('R5_ReadOnlySessionWaste', 'model_selection',
 NULL, 0.0,
 '只读会话使用Pro模型浪费资源。仅查询/阅读任务推荐使用Flash或本地模型。', 'low'),
('R6_RepetitionDetection', 'repetition',
 NULL, 3,
 '检测到重复操作模式。考虑将重复任务脚本化。', 'low'),
('R7_LargeContextRetention', 'prompt_length',
 'SELECT session_id FROM token_usage WHERE input_tokens > 100000', 100000,
 '上下文窗口过大。运行 /compact 降低Token成本。', 'high'),
('R8_OffPeakUsage', 'usage_pattern',
 NULL, 0.0,
 '检测到非工作时间使用。考虑批量处理以降低认知负荷。', 'low');
"""

# (SQL translation helpers, _RowProxy, _SessionWrapper — now in src.core._wrappers)


# ── Database Class ──────────────────────────────────────────────────────

def _is_retryable(exception: Exception) -> bool:
    """Return True when the exception is a transient lock/deadlock error."""
    msg = str(exception).lower()
    return any(pattern in msg for pattern in _RETRYABLE_PATTERNS)


def _retry_on_deadlock(func: Callable) -> Callable:
    """Decorator that retries on SQLite/PG transient lock errors with backoff."""

    @wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        last_exc: Exception | None = None
        for attempt in range(_MAX_RETRIES):
            try:
                return func(*args, **kwargs)
            except OperationalError as exc:
                last_exc = exc
                if not _is_retryable(exc):
                    raise
                if attempt < _MAX_RETRIES - 1:
                    delay = _BASE_DELAY_SECONDS * (2 ** attempt)
                    logger.debug(
                        "Retryable DB error (attempt %d/%d): %s — retrying in %.3fs",
                        attempt + 1, _MAX_RETRIES, exc, delay,
                    )
                    time.sleep(delay)
            except Exception:
                raise
        raise last_exc  # type: ignore[misc]
    return wrapper


class Database:
    SEED_RULE_IDS = frozenset(range(1, 9))

    def __init__(self, db_path: str = "data/cost_control.db"):
        self.db_path = db_path
        # Create directory if it exists and is SQLite
        if not db_path.startswith("sqlite://") and not db_path.startswith("postgresql"):
            parent = os.path.dirname(db_path)
            if parent and parent != ".":
                os.makedirs(parent, exist_ok=True)

        # Determine the database URL
        self._db_url = os.environ.get("DATABASE_URL", "")
        if not self._db_url:
            normalised = db_path.replace("\\", "/")
            if normalised.startswith("sqlite://") or normalised.startswith("postgresql"):
                self._db_url = normalised
            else:
                self._db_url = f"sqlite:///{normalised}"

        self._engine = create_engine_from_config(self._db_url)
        self._init_db()

    def _init_db(self):
        """Create tables and seed rules (idempotent — uses IF NOT EXISTS / ON CONFLICT)."""
        # Create tables from model metadata (idempotent)
        Base.metadata.create_all(self._engine)

        # Seed optimization rules
        session = get_session()
        try:
            from src.data.models.optimization_rule import OptimizationRuleModel

            existing = session.query(OptimizationRuleModel).count()
            if existing == 0:
                seed_rules = [
                    ("R1_OverlongPrompts", "prompt_length",
                     "SELECT session_id FROM token_usage WHERE input_tokens > 8000", 8000,
                     "将长提示拆分为更小、更聚焦的提示。考虑使用 /compact 减少上下文。", "medium"),
                    ("R2_ProModelForSimpleTasks", "model_selection",
                     None, 0.3,
                     "此任务复杂度较低，可使用 Flash (1/3成本) 或本地 8B (近乎免费)。", "high"),
                    ("R3_CacheMissPattern", "cache_miss",
                     None, 0.1,
                     "缓存命中率偏低。保持提示结构一致以利用缓存，可大幅降低成本。", "medium"),
                    ("R4_ToolOveruse", "tool_overuse",
                     "SELECT session_id FROM cost_summaries WHERE tool_calls_count > 50", 50,
                     "工具调用过多。考虑批量操作减少Token开销。", "medium"),
                    ("R5_ReadOnlySessionWaste", "model_selection",
                     None, 0.0,
                     "只读会话使用Pro模型浪费资源。仅查询/阅读任务推荐使用Flash或本地模型。", "low"),
                    ("R6_RepetitionDetection", "repetition",
                     None, 3,
                     "检测到重复操作模式。考虑将重复任务脚本化。", "low"),
                    ("R7_LargeContextRetention", "prompt_length",
                     "SELECT session_id FROM token_usage WHERE input_tokens > 100000", 100000,
                     "上下文窗口过大。运行 /compact 降低Token成本。", "high"),
                    ("R8_OffPeakUsage", "usage_pattern",
                     None, 0.0,
                     "检测到非工作时间使用。考虑批量处理以降低认知负荷。", "low"),
                ]
                for rn, rt, cs, th, sg, sv in seed_rules:
                    session.add(OptimizationRuleModel(
                        rule_name=rn, rule_type=rt, condition_sql=cs,
                        threshold=th, suggestion=sg, severity=sv, enabled=1,
                    ))
                session.commit()
        finally:
            session.close()

    def connect(self) -> _SessionWrapper:
        return _SessionWrapper(get_session())

    def commit(self) -> None:
        """提交当前会话的事务（用于需要显式提交的批量操作等场景）。

        注意：execute/fetch_one/fetch_all 等每次调用已在内部 commit，
        此方法用于那些直接通过 connect() 获取会话后手动操作的场景。
        """
        session = get_session()
        try:
            session.commit()
        finally:
            session.close()

    def execute(self, sql: str, params: tuple | list | dict = ()) -> CursorResult:
        return _retry_on_deadlock(self._execute_inner)(sql, params)  # type: ignore[no-any-return]
    def _execute_inner(self, sql: str, params: tuple | list | dict = ()) -> CursorResult:
        with self.connect() as conn:
            try:
                result = conn.execute(sql, params)
            except OverflowError:
                raise ValueError("参数值超出 SQLite INTEGER 范围 (最大 2^63-1)") from None
            conn.commit()
            return result  # type: ignore[no-any-return]
    def execute_many(self, sql: str, params_list: list[tuple | list]) -> None:
        return _retry_on_deadlock(self._execute_many_inner)(sql, params_list)  # type: ignore[no-any-return]
    def _execute_many_inner(self, sql: str, params_list: list[tuple | list]) -> None:
        with self.connect() as conn:
            conn.executemany(sql, params_list)
            conn.commit()

    def fetch_one(self, sql: str, params: tuple | list | dict = ()) -> _RowProxy | None:
        """Return a single row as a dict-like Row object, or None."""
        with self.connect() as conn:
            result = conn.execute(sql, params)
            row = result.fetchone()
            return _wrap_row(row)

    def fetch_all(self, sql: str, params: tuple | list | dict = ()) -> list[_RowProxy]:
        """Return all rows as dict-like Row objects."""
        with self.connect() as conn:
            result = conn.execute(sql, params)
            return _wrap_rows(list(result.fetchall()))

    # ── Session lifecycle ────────────────────────────────────────────

    def insert_session(self, session_id: str, model_used: str,
                       project_name: str | None = None, cwd: str | None = None,
                       transcript_path: str | None = None):
        self.execute(
            """INSERT OR REPLACE INTO sessions (id, model_used, project_name, cwd, transcript_path)
               VALUES (?, ?, ?, ?, ?)""",
            (session_id, model_used, project_name, cwd, transcript_path),
        )

    def update_session_end(self, session_id: str, status: str = "completed"):
        self.execute(
            "UPDATE sessions SET ended_at = CURRENT_TIMESTAMP, status = ? WHERE id = ?",
            (status, session_id),
        )

    # ── Tool events ──────────────────────────────────────────────────

    def insert_tool_event(self, event: dict):
        self.execute(
            """INSERT INTO tool_events
               (session_id, tool_name, tool_input_size, tool_result_size,
                estimated_input_tokens, estimated_result_tokens, latency_ms, event_type)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (event["session_id"], event["tool_name"], event["tool_input_size"],
             event["tool_result_size"], event["estimated_input_tokens"],
             event["estimated_result_tokens"], event.get("latency_ms", 0),
             event.get("event_type", "post")),
        )

    # ── Token usage ──────────────────────────────────────────────────

    def insert_token_usage(self, usage: dict):
        self.execute(
            """INSERT INTO token_usage
               (session_id, model, input_tokens, output_tokens, cache_hit_tokens,
                cache_write_tokens, estimated, cost_input, cost_output, cost_total)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (usage["session_id"], usage["model"], usage["input_tokens"],
             usage["output_tokens"], usage.get("cache_hit_tokens", 0),
             usage.get("cache_write_tokens", 0), usage.get("estimated", True),
             usage["cost_input"], usage["cost_output"], usage["cost_total"]),
        )

    # ── Cost summaries ───────────────────────────────────────────────

    def upsert_cost_summary(self, summary: dict):
        self.execute(
            """INSERT OR REPLACE INTO cost_summaries
               (session_id, project_name, model, total_input_tokens, total_output_tokens,
                total_cache_hit_tokens, total_cost_rmb, local_cost_rmb, api_cost_rmb,
                tool_calls_count, duration_minutes, tokens_per_rmb)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (summary["session_id"], summary.get("project_name"), summary["model"],
             summary["total_input_tokens"], summary["total_output_tokens"],
             summary.get("total_cache_hit_tokens", 0), summary["total_cost_rmb"],
             summary.get("local_cost_rmb", 0), summary.get("api_cost_rmb", 0),
             summary.get("tool_calls_count", 0), summary.get("duration_minutes", 0),
             summary.get("tokens_per_rmb", 0)),
        )

    # ── Optimization log ─────────────────────────────────────────────

    def insert_optimization_log(self, log_entry: dict):
        import json
        pattern_params = log_entry.get("pattern_params", {})
        if isinstance(pattern_params, dict):
            pattern_params = json.dumps(pattern_params, ensure_ascii=False)
        self.execute(
            """INSERT INTO optimization_log
               (rule_id, session_id, detected_pattern, pattern_key, pattern_params,
                affected_tokens, potential_savings_rmb)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (log_entry["rule_id"], log_entry["session_id"],
             log_entry["detected_pattern"],
             log_entry.get("pattern_key", ""),
             pattern_params,
             log_entry.get("affected_tokens", 0),
             log_entry.get("potential_savings_rmb", 0.0)),
        )

    # ── Daily aggregates ─────────────────────────────────────────────

    def upsert_daily_aggregate(self, date_str: str):
        """Upsert daily aggregate row — checks existence to choose INSERT/UPDATE.

        Uses the idx_cost_summaries_created index for fast date-scoped scans.
        """
        existing = self.fetch_one(
            "SELECT date FROM daily_aggregates WHERE date = ?", (date_str,)
        )
        if existing:
            self.execute(
                """UPDATE daily_aggregates SET
                    total_sessions = (SELECT COUNT(*) FROM cost_summaries
                                      WHERE DATE(created_at) = DATE(?)),
                    total_input_tokens = (SELECT COALESCE(SUM(total_input_tokens), 0)
                                          FROM cost_summaries WHERE DATE(created_at) = DATE(?)),
                    total_output_tokens = (SELECT COALESCE(SUM(total_output_tokens), 0)
                                           FROM cost_summaries WHERE DATE(created_at) = DATE(?)),
                    total_cost_rmb = (SELECT COALESCE(SUM(total_cost_rmb), 0)
                                      FROM cost_summaries WHERE DATE(created_at) = DATE(?)),
                    api_cost_rmb = (SELECT COALESCE(SUM(api_cost_rmb), 0)
                                    FROM cost_summaries WHERE DATE(created_at) = DATE(?)),
                    local_cost_rmb = (SELECT COALESCE(SUM(local_cost_rmb), 0)
                                      FROM cost_summaries WHERE DATE(created_at) = DATE(?)),
                    dominant_model = (SELECT model FROM cost_summaries
                                      WHERE DATE(created_at) = DATE(?)
                                      GROUP BY model ORDER BY COUNT(*) DESC LIMIT 1),
                    avg_tokens_per_session = (SELECT
                        CASE WHEN COUNT(*) > 0
                        THEN COALESCE(SUM(total_input_tokens + total_output_tokens), 0)
                             / CAST(COUNT(*) AS REAL)
                        ELSE 0 END
                        FROM cost_summaries WHERE DATE(created_at) = DATE(?)),
                    optimization_savings_rmb = (SELECT COALESCE(SUM(ol.potential_savings_rmb), 0)
                        FROM optimization_log ol
                        JOIN cost_summaries cs ON ol.session_id = cs.session_id
                        WHERE DATE(cs.created_at) = DATE(?)
                        AND ol.was_applied = 1)
                WHERE date = ?""",
                (date_str,) * 10,
            )
        else:
            self.execute(
                """INSERT INTO daily_aggregates (date, total_sessions,
                   total_input_tokens, total_output_tokens, total_cost_rmb,
                   api_cost_rmb, local_cost_rmb, dominant_model,
                   avg_tokens_per_session, optimization_savings_rmb)
                SELECT
                    DATE(?),
                    COUNT(*),
                    COALESCE(SUM(total_input_tokens), 0),
                    COALESCE(SUM(total_output_tokens), 0),
                    COALESCE(SUM(total_cost_rmb), 0),
                    COALESCE(SUM(api_cost_rmb), 0),
                    COALESCE(SUM(local_cost_rmb), 0),
                    (SELECT model FROM cost_summaries
                     WHERE DATE(created_at) = DATE(?)
                     GROUP BY model ORDER BY COUNT(*) DESC LIMIT 1),
                    CASE WHEN COUNT(*) > 0
                         THEN (COALESCE(SUM(total_input_tokens + total_output_tokens), 0)
                               / CAST(COUNT(*) AS REAL))
                         ELSE 0 END,
                    (SELECT COALESCE(SUM(ol.potential_savings_rmb), 0)
                     FROM optimization_log ol
                     JOIN cost_summaries cs ON ol.session_id = cs.session_id
                     WHERE DATE(cs.created_at) = DATE(?)
                     AND ol.was_applied = 1)
                FROM cost_summaries WHERE DATE(created_at) = DATE(?)""",
                (date_str, date_str, date_str, date_str),
            )

    # ── Project tracking ─────────────────────────────────────────────

    def update_project_savings(self, project_name: str):
        self.execute(
            """UPDATE project_tracking SET estimated_cost_saved_rmb = (
                SELECT COALESCE(SUM(ol.potential_savings_rmb), 0)
                FROM optimization_log ol
                JOIN cost_summaries cs ON ol.session_id = cs.session_id
                WHERE cs.project_name = ? AND ol.was_applied = 1
            )
            WHERE project_name = ?""",
            (project_name, project_name),
        )

    def upsert_project_tracking(self, project_name: str, project_path: str):
        existing = self.fetch_one(
            "SELECT project_name FROM project_tracking WHERE project_name = ?",
            (project_name,),
        )
        if existing:
            self.execute(
                """UPDATE project_tracking SET
                    last_session = (SELECT MAX(created_at) FROM cost_summaries
                                    WHERE project_name = ?),
                    total_sessions = (SELECT COUNT(*) FROM cost_summaries
                                      WHERE project_name = ?),
                    total_cost_rmb = (SELECT COALESCE(SUM(total_cost_rmb), 0)
                                      FROM cost_summaries WHERE project_name = ?)
                WHERE project_name = ?""",
                (project_name, project_name, project_name, project_name),
            )
        else:
            self.execute(
                """INSERT INTO project_tracking (project_name, project_path,
                   first_session, last_session, total_sessions, total_cost_rmb)
                SELECT ?, ?, MIN(created_at), MAX(created_at), COUNT(*),
                       COALESCE(SUM(total_cost_rmb), 0)
                FROM cost_summaries WHERE project_name = ?""",
                (project_name, project_path, project_name),
            )

    def insert_project(self, project_name: str, project_path: str) -> bool:
        """手动创建项目追踪记录（不影响已有会话统计）。"""
        with self.connect() as conn:
            conn.execute(
                """INSERT OR IGNORE INTO project_tracking (project_name, project_path)
                   VALUES (?, ?)""",
                (project_name, project_path),
            )
            conn.commit()
            return conn.rowcount == 1  # type: ignore[no-any-return]

    def update_project(self, name: str, new_name: str | None = None,
                       new_path: str | None = None) -> bool:
        """更新项目名称和/或路径。"""
        sets: list[str] = []
        params: list[str] = []
        if new_name is not None:
            sets.append("project_name = ?")
            params.append(new_name)
        if new_path is not None:
            sets.append("project_path = ?")
            params.append(new_path)
        if not sets:
            return False
        params.append(name)
        with self.connect() as conn:
            result = conn.execute(
                f"UPDATE project_tracking SET {', '.join(sets)} WHERE project_name = ?",
                tuple(params),
            )
            conn.commit()
            return result.rowcount == 1  # type: ignore[no-any-return]

    def delete_project(self, project_name: str) -> bool:
        """删除项目追踪记录（不删除关联的会话数据）。"""
        with self.connect() as conn:
            result = conn.execute(
                "DELETE FROM project_tracking WHERE project_name = ?",
                (project_name,),
            )
            conn.commit()
            return result.rowcount == 1  # type: ignore[no-any-return]

    # ── Rules ────────────────────────────────────────────────────────

    def get_rule_by_name(self, rule_name: str):
        return self.fetch_one("SELECT * FROM optimization_rules WHERE rule_name = ?", (rule_name,))

    def get_session_tool_count(self, session_id: str) -> int:
        row = self.fetch_one(
            "SELECT COUNT(*) as cnt FROM tool_events WHERE session_id = ?", (session_id,),
        )
        return row["cnt"] if row else 0

    def mark_optimization_applied(self, log_id: int) -> bool:
        with self.connect() as conn:
            result = conn.execute(
                "UPDATE optimization_log SET was_applied = 1, applied_at = CURRENT_TIMESTAMP "
                "WHERE id = ? AND was_applied = 0",
                (log_id,),
            )
            conn.commit()
            return result.rowcount == 1  # type: ignore[no-any-return]
    def get_session_count(self) -> int:
        row = self.fetch_one("SELECT COUNT(*) as cnt FROM sessions")
        return row["cnt"] if row else 0

    def toggle_rule_enabled(self, rule_id: int, enabled: bool) -> bool:
        with self.connect() as conn:
            result = conn.execute(
                "UPDATE optimization_rules SET enabled = ? WHERE id = ?",
                (1 if enabled else 0, rule_id),
            )
            conn.commit()
            return result.rowcount == 1  # type: ignore[no-any-return]
    def insert_rule(self, rule_name: str, rule_type: str, suggestion: str,
                    severity: str = "medium", condition_sql: str | None = None,
                    threshold: float = 0.0, enabled: bool = True) -> int:
        with self.connect() as conn:
            result = conn.execute(
                """INSERT INTO optimization_rules
                   (rule_name, rule_type, condition_sql, threshold, suggestion, severity, enabled)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (rule_name, rule_type, condition_sql, threshold, suggestion,
                 severity, 1 if enabled else 0),
            )
            conn.commit()
            return result.lastrowid or 0

    def update_rule(self, rule_id: int, **kwargs) -> bool:
        if rule_id in self.SEED_RULE_IDS:
            return False
        allowed = {"rule_name", "rule_type", "condition_sql", "threshold",
                   "suggestion", "severity", "enabled"}
        updates = {k: v for k, v in kwargs.items() if k in allowed and v is not None}
        if not updates:
            return False
        if "enabled" in updates:
            updates["enabled"] = 1 if updates["enabled"] else 0
        set_clause = ", ".join(f"{k} = ?" for k in updates)
        with self.connect() as conn:
            result = conn.execute(
                f"UPDATE optimization_rules SET {set_clause} WHERE id = ?",
                (*updates.values(), rule_id),
            )
            conn.commit()
            return result.rowcount > 0  # type: ignore[no-any-return]
    def delete_rule(self, rule_id: int) -> bool:
        if rule_id in self.SEED_RULE_IDS:
            return False
        with self.connect() as conn:
            result = conn.execute(
                "DELETE FROM optimization_rules WHERE id = ?", (rule_id,),
            )
            conn.commit()
            return result.rowcount > 0  # type: ignore[no-any-return]
    # ── Backup ───────────────────────────────────────────────────────

    def backup_database(self, output_path: str) -> str:
        dialect = get_dialect_name()
        if dialect == "sqlite":
            os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
            with self.connect() as conn:
                conn.execute("VACUUM INTO ?", (output_path,))
            return output_path
        else:
            raise NotImplementedError(
                "Database backup via VACUUM is only supported on SQLite. "
                "For PostgreSQL, use pg_dump."
            )

    # ── Budget management ────────────────────────────────────────────

    def upsert_budget(self, name: str, project_name: str | None = None,
                      monthly_limit: float = 100.0, warning_pct: float = 80.0,
                      critical_pct: float = 100.0, enabled: bool = True,
                      notification_channels: str = "console") -> int:
        from datetime import date as dt_date
        today = dt_date.today()
        period_start = today.replace(day=1)
        # last day of current month
        if today.month == 12:
            period_end = today.replace(year=today.year + 1, month=1, day=1)
        else:
            period_end = today.replace(month=today.month + 1, day=1)
        from datetime import timedelta
        period_end = period_end - timedelta(days=1)

        with self.connect() as conn:
            result = conn.execute(
                """INSERT INTO budgets (name, project_name, monthly_limit_rmb,
                   warning_pct, critical_pct, enabled, notification_channels,
                   period_start, period_end)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(name) DO UPDATE SET
                   project_name = excluded.project_name,
                   monthly_limit_rmb = excluded.monthly_limit_rmb,
                   warning_pct = excluded.warning_pct,
                   critical_pct = excluded.critical_pct,
                   enabled = excluded.enabled,
                   notification_channels = excluded.notification_channels,
                   updated_at = CURRENT_TIMESTAMP""",
                (name, project_name, monthly_limit, warning_pct, critical_pct,
                 1 if enabled else 0, notification_channels,
                 period_start.isoformat(), period_end.isoformat()),
            )
            conn.commit()
            return result.lastrowid or 0

    def get_all_budgets(self):
        return self.fetch_all(
            "SELECT * FROM budgets ORDER BY project_name IS NULL DESC, project_name, name",
        )

    def get_budget(self, budget_id: int):
        return self.fetch_one("SELECT * FROM budgets WHERE id = ?", (budget_id,))

    def get_budget_by_name(self, name: str):
        return self.fetch_one("SELECT * FROM budgets WHERE name = ?", (name,))

    def delete_budget(self, budget_id: int) -> bool:
        with self.connect() as conn:
            conn.execute("DELETE FROM alert_log WHERE budget_id = ?", (budget_id,))
            result = conn.execute("DELETE FROM budgets WHERE id = ?", (budget_id,))
            conn.commit()
            return result.rowcount == 1  # type: ignore[no-any-return]
    def update_budget_spend(self, budget_name: str) -> None:
        self.execute(
            """UPDATE budgets SET current_spend_rmb = (
                SELECT COALESCE(SUM(cs.total_cost_rmb), 0)
                FROM cost_summaries cs
                LEFT JOIN sessions s ON s.id = cs.session_id
                WHERE (budgets.project_name IS NULL
                       OR s.project_name = budgets.project_name)
                AND DATE(cs.created_at) BETWEEN budgets.period_start
                                            AND budgets.period_end
            ), updated_at = CURRENT_TIMESTAMP
            WHERE budgets.name = ?""",
            (budget_name,),
        )

    def batch_update_all_budget_spends(self) -> None:
        """批量更新所有启用预算的 current_spend_rmb — 单次 SQL 操作消除 N+1。

        在 get_all_budgets / check_all_budgets 前调用，
        替代逐条 update_budget_spend + re-read 的 N+1 模式。
        """
        self.execute(
            """UPDATE budgets SET current_spend_rmb = (
                SELECT COALESCE(SUM(cs.total_cost_rmb), 0)
                FROM cost_summaries cs
                LEFT JOIN sessions s ON s.id = cs.session_id
                WHERE (budgets.project_name IS NULL
                       OR s.project_name = budgets.project_name)
                AND DATE(cs.created_at) BETWEEN budgets.period_start
                                            AND budgets.period_end
            ), updated_at = CURRENT_TIMESTAMP
            WHERE budgets.enabled = 1""",
        )

    def get_budget_spend_in_period(self, project_name: str | None,
                                    period_start: str, period_end: str) -> float:
        if project_name:
            row = self.fetch_one(
                """SELECT COALESCE(SUM(cs.total_cost_rmb), 0) as spend
                   FROM cost_summaries cs
                   LEFT JOIN sessions s ON s.id = cs.session_id
                   WHERE s.project_name = ?
                   AND DATE(cs.created_at) BETWEEN ? AND ?""",
                (project_name, period_start, period_end),
            )
        else:
            row = self.fetch_one(
                """SELECT COALESCE(SUM(total_cost_rmb), 0) as spend
                   FROM cost_summaries
                   WHERE DATE(created_at) BETWEEN ? AND ?""",
                (period_start, period_end),
            )
        return row["spend"] if row else 0.0

    def insert_alert_log(self, entry: dict) -> int:
        with self.connect() as conn:
            result = conn.execute(
                """INSERT INTO alert_log
                   (budget_id, budget_name, alert_level, alert_title,
                    alert_message, channels_used, current_spend,
                    monthly_limit, spend_pct)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (entry.get("budget_id"), entry["budget_name"],
                 entry["alert_level"], entry["alert_title"],
                 entry["alert_message"], entry["channels_used"],
                 entry.get("current_spend", 0.0),
                 entry.get("monthly_limit", 0.0),
                 entry.get("spend_pct", 0.0)),
            )
            conn.commit()
            return result.lastrowid or 0

    def get_alert_log(self, budget_id: int | None = None,
                      alert_level: str | None = None,
                      limit: int = 50):
        conditions = []
        params = []
        if budget_id is not None:
            conditions.append("budget_id = ?")
            params.append(budget_id)
        if alert_level is not None:
            conditions.append("alert_level = ?")
            params.append(alert_level)  # type: ignore[arg-type]
        where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
        query = f"SELECT * FROM alert_log {where} ORDER BY triggered_at DESC LIMIT ?"
        params.append(limit)
        return self.fetch_all(query, tuple(params))

    def get_last_alert_for_budget(self, budget_id: int,
                                   alert_level: str):
        return self.fetch_one(
            """SELECT * FROM alert_log
               WHERE budget_id = ? AND alert_level = ?
               ORDER BY triggered_at DESC LIMIT 1""",
            (budget_id, alert_level),
        )

    def toggle_budget_enabled(self, budget_id: int, enabled: bool) -> bool:
        with self.connect() as conn:
            result = conn.execute(
                "UPDATE budgets SET enabled = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (1 if enabled else 0, budget_id),
            )
            conn.commit()
            return result.rowcount == 1  # type: ignore[no-any-return]
    # ── Root Cause Analysis ──────────────────────────────────────────

    def upsert_root_cause_analysis(self, entry: dict) -> int:
        """Insert a new RCA record. Returns the new row id."""
        with self.connect() as conn:
            result = conn.execute(
                """INSERT INTO root_cause_analyses
                   (anomaly_ids, session_ids, trigger_type, severity,
                    confidence_score, evidence_json, rule_patterns_json,
                    llm_findings_text, primary_cause, root_cause_description,
                    contributing_factors, recommendations,
                    total_cost_impact_rmb, llm_used, llm_provider)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (entry.get("anomaly_ids"), entry["session_ids"],
                 entry["trigger_type"], entry["severity"],
                 entry.get("confidence_score", 0.0),
                 entry.get("evidence_json"), entry.get("rule_patterns_json"),
                 entry.get("llm_findings_text"), entry.get("primary_cause"),
                 entry.get("root_cause_description"),
                 entry.get("contributing_factors"),
                 entry.get("recommendations"),
                 entry.get("total_cost_impact_rmb", 0.0),
                 1 if entry.get("llm_used") else 0,
                 entry.get("llm_provider")),
            )
            conn.commit()
            return result.lastrowid or 0

    def get_root_cause_analysis(self, analysis_id: int):
        return self.fetch_one(
            "SELECT * FROM root_cause_analyses WHERE id = ?", (analysis_id,)
        )

    def list_root_cause_analyses(
        self, limit: int = 20, offset: int = 0,
        severity: str | None = None,
        trigger_type: str | None = None,
    ):
        conditions = []
        params: list = []
        if severity:
            conditions.append("severity = ?")
            params.append(severity)
        if trigger_type:
            conditions.append("trigger_type = ?")
            params.append(trigger_type)
        where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
        query = (
            f"SELECT * FROM root_cause_analyses {where} "
            f"ORDER BY created_at DESC LIMIT ? OFFSET ?"
        )
        params.extend([limit, offset])
        return self.fetch_all(query, tuple(params))

    def count_root_cause_analyses(
        self, severity: str | None = None, trigger_type: str | None = None,
    ) -> int:
        conditions = []
        params: list = []
        if severity:
            conditions.append("severity = ?")
            params.append(severity)
        if trigger_type:
            conditions.append("trigger_type = ?")
            params.append(trigger_type)
        where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
        row = self.fetch_one(
            f"SELECT COUNT(*) as cnt FROM root_cause_analyses {where}",
            tuple(params),
        )
        return row["cnt"] if row else 0

    def update_rca_feedback(
        self, analysis_id: int, feedback: str, note: str | None = None,
    ) -> bool:
        with self.connect() as conn:
            result = conn.execute(
                """UPDATE root_cause_analyses
                   SET feedback = ?, feedback_note = ?
                   WHERE id = ?""",
                (feedback, note, analysis_id),
            )
            conn.commit()
            return result.rowcount == 1  # type: ignore[no-any-return]
    def delete_root_cause_analysis(self, analysis_id: int) -> bool:
        with self.connect() as conn:
            result = conn.execute(
                "DELETE FROM root_cause_analyses WHERE id = ?", (analysis_id,),
            )
            conn.commit()
            return result.rowcount == 1  # type: ignore[no-any-return]
    # ── Agent Plan CRUD ────────────────────────────────────────────────────

    def create_agent_plan(self, entry: dict) -> int:
        """Insert a new agent plan. Returns the new row id."""
        with self.connect() as conn:
            result = conn.execute(
                """INSERT INTO agent_plans
                   (status, mode, bottlenecks_json, actions_json,
                    total_estimated_savings_rmb, total_actual_savings_rmb,
                    actions_total, actions_executed, llm_used, llm_provider,
                    completed_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (entry.get("status", "draft"), entry.get("mode", "semi_auto"),
                 entry.get("bottlenecks_json"), entry.get("actions_json"),
                 entry.get("total_estimated_savings_rmb", 0.0),
                 entry.get("total_actual_savings_rmb", 0.0),
                 entry.get("actions_total", 0), entry.get("actions_executed", 0),
                 1 if entry.get("llm_used") else 0, entry.get("llm_provider"),
                 entry.get("completed_at")),
            )
            conn.commit()
            return result.lastrowid or 0

    def get_agent_plan(self, plan_id: int):
        return self.fetch_one(
            "SELECT * FROM agent_plans WHERE id = ?", (plan_id,)
        )

    def update_agent_plan_status(self, plan_id: int, status: str, **kwargs) -> bool:
        """Update plan status and optional fields (actions_json, savings, etc.)."""
        set_clauses = ["status = ?"]
        params: list = [status]
        for col in ["actions_json", "bottlenecks_json", "mode",
                     "total_estimated_savings_rmb", "total_actual_savings_rmb",
                     "actions_total", "actions_executed", "completed_at"]:
            if col in kwargs and kwargs[col] is not None:
                set_clauses.append(f"{col} = ?")
                params.append(kwargs[col])
        params.append(plan_id)
        with self.connect() as conn:
            result = conn.execute(
                f"UPDATE agent_plans SET {', '.join(set_clauses)} WHERE id = ?",
                tuple(params),
            )
            conn.commit()
            return result.rowcount == 1  # type: ignore[no-any-return]
    def list_agent_plans(self, limit: int = 20, offset: int = 0,
                         status: str | None = None):
        conditions = []
        params: list = []
        if status:
            conditions.append("status = ?")
            params.append(status)
        where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
        query = (
            f"SELECT * FROM agent_plans {where} "
            f"ORDER BY created_at DESC LIMIT ? OFFSET ?"
        )
        params.extend([limit, offset])
        return self.fetch_all(query, tuple(params))

    def count_agent_plans(self, status: str | None = None) -> int:
        conditions = []
        params: list = []
        if status:
            conditions.append("status = ?")
            params.append(status)
        where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
        row = self.fetch_one(
            f"SELECT COUNT(*) as cnt FROM agent_plans {where}", tuple(params),
        )
        return row["cnt"] if row else 0

    # ── Agent Execution CRUD ────────────────────────────────────────────────

    def create_agent_execution(self, entry: dict) -> int:
        """Log an agent execution action. Returns the new row id."""
        with self.connect() as conn:
            result = conn.execute(
                """INSERT INTO agent_executions
                   (plan_id, action_index, action_title, category, mode,
                    result_json, savings_achieved_rmb, status)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (entry["plan_id"], entry["action_index"], entry["action_title"],
                 entry.get("category", "other"), entry.get("mode", "semi_auto"),
                 entry.get("result_json"), entry.get("savings_achieved_rmb", 0.0),
                 entry.get("status", "completed")),
            )
            conn.commit()
            return result.lastrowid or 0

    def update_agent_execution(self, execution_id: int, **kwargs) -> bool:
        set_clauses = []
        params: list = []
        for col in ["status", "result_json", "savings_achieved_rmb"]:
            if col in kwargs and kwargs[col] is not None:
                set_clauses.append(f"{col} = ?")
                params.append(kwargs[col])
        if not set_clauses:
            return False
        params.append(execution_id)
        with self.connect() as conn:
            result = conn.execute(
                f"UPDATE agent_executions SET {', '.join(set_clauses)} WHERE id = ?",
                tuple(params),
            )
            conn.commit()
            return result.rowcount == 1  # type: ignore[no-any-return]
    def list_agent_executions(self, plan_id: int | None = None,
                              limit: int = 50, offset: int = 0):
        conditions = []
        params: list = []
        if plan_id is not None:
            conditions.append("plan_id = ?")
            params.append(plan_id)
        where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
        query = (
            f"SELECT * FROM agent_executions {where} "
            f"ORDER BY created_at DESC LIMIT ? OFFSET ?"
        )
        params.extend([limit, offset])
        return self.fetch_all(query, tuple(params))

    def get_agent_execution_stats(self) -> dict:
        """Return aggregate execution stats for dashboard display."""
        total_row = self.fetch_one("SELECT COUNT(*) as cnt FROM agent_executions")
        completed_row = self.fetch_one(
            "SELECT COUNT(*) as cnt FROM agent_executions WHERE status = 'completed'"
        )
        savings_row = self.fetch_one(
            "SELECT COALESCE(SUM(savings_achieved_rmb), 0) as total "
            "FROM agent_executions WHERE status = 'completed'"
        )
        total = total_row["cnt"] if total_row else 0
        completed = completed_row["cnt"] if completed_row else 0
        return {
            "total_executions": total,
            "completed_count": completed,
            "pending_count": total - completed,
            "total_savings_achieved_rmb": round(
                savings_row["total"] if savings_row else 0, 6
            ),
        }


    # ── Chat Sessions ──────────────────────────────────────────────────

    def create_chat_session(self, title: str = "New Chat") -> int:
        with self.connect() as conn:
            result = conn.execute(
                "INSERT INTO chat_sessions (title, message_count) VALUES (?, 0)",
                (title,),
            )
            conn.commit()
            return result.lastrowid or 0

    def get_chat_session(self, session_id: int):
        return self.fetch_one(
            "SELECT * FROM chat_sessions WHERE id = ?", (session_id,)
        )

    def list_chat_sessions(
        self, limit: int = 50, offset: int = 0
    ) -> list[dict]:
        rows = self.fetch_all(
            "SELECT * FROM chat_sessions ORDER BY updated_at DESC LIMIT ? OFFSET ?",
            (limit, offset),
        )
        return [dict(r) for r in rows]

    def delete_chat_session(self, session_id: int) -> bool:
        with self.connect() as conn:
            conn.execute(
                "DELETE FROM chat_messages WHERE session_id = ?", (session_id,)
            )
            result = conn.execute(
                "DELETE FROM chat_sessions WHERE id = ?", (session_id,)
            )
            conn.commit()
            return result.rowcount == 1  # type: ignore[no-any-return]
    def update_chat_session(
        self,
        session_id: int,
        title: str | None = None,
        increment_messages: bool = False,
    ) -> bool:
        parts: list[str] = []
        params: list = []
        if title is not None:
            parts.append("title = ?")
            params.append(title)
        if increment_messages:
            parts.append("message_count = message_count + 1")
        if not parts:
            return False
        parts.append("updated_at = CURRENT_TIMESTAMP")
        params.append(session_id)
        with self.connect() as conn:
            result = conn.execute(
                f"UPDATE chat_sessions SET {', '.join(parts)} WHERE id = ?",
                tuple(params),
            )
            conn.commit()
            return result.rowcount == 1  # type: ignore[no-any-return]
    # ── Chat Messages ──────────────────────────────────────────────────

    def insert_chat_message(self, entry: dict) -> int:
        with self.connect() as conn:
            result = conn.execute(
                """INSERT INTO chat_messages
                   (session_id, role, content, sql_query, chart_config)
                   VALUES (?, ?, ?, ?, ?)""",
                (
                    entry["session_id"],
                    entry["role"],
                    entry["content"],
                    entry.get("sql_query"),
                    entry.get("chart_config"),
                ),
            )
            conn.commit()
            return result.lastrowid or 0

    def get_chat_messages(self, session_id: int, limit: int = 100):
        rows = self.fetch_all(
            "SELECT * FROM chat_messages WHERE session_id = ? "
            "ORDER BY created_at ASC LIMIT ?",
            (session_id, limit),
        )
        return [dict(r) for r in rows]

    # ── Model Router Log ───────────────────────────────────────────────

    def get_router_log(
        self, limit: int = 50, session_id: str | None = None
    ) -> list[dict]:
        """Query model_router_log entries, newest first."""
        if session_id:
            rows = self.fetch_all(
                "SELECT * FROM model_router_log WHERE session_id = ? "
                "ORDER BY routed_at DESC LIMIT ?",
                (session_id, limit),
            )
        else:
            rows = self.fetch_all(
                "SELECT * FROM model_router_log ORDER BY routed_at DESC LIMIT ?",
                (limit,),
            )
        return [dict(r) for r in rows]

    def insert_router_log(self, entry: dict) -> int:
        """Insert a model_router_log entry. Returns the new row id."""
        with self.connect() as conn:
            result = conn.execute(
                """INSERT INTO model_router_log
                   (session_id, prompt_snippet, prompt_length, complexity_score,
                    selected_model, decision_reason, would_have_cost_rmb_if_v4,
                    actual_estimated_cost_rmb)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    entry["session_id"],
                    entry.get("prompt_snippet", ""),
                    entry.get("prompt_length", 0),
                    entry.get("complexity_score", 0.0),
                    entry["selected_model"],
                    entry.get("decision_reason", ""),
                    entry.get("would_have_cost_rmb_if_v4", 0.0),
                    entry.get("actual_estimated_cost_rmb", 0.0),
                ),
            )
            conn.commit()
            return result.lastrowid or 0

# ── Module-level singleton ─────────────────────────────────────────────

_db_instance: Database | None = None


def get_db(db_path: str | None = None) -> Database:
    """Return the global Database singleton, creating it if necessary.

    数据库路径解析优先级：
    1. 显式传入的 ``db_path``
    2. 环境变量 ``COST_CONTROL_DB_PATH``
    3. 项目根目录下的 ``data/cost_control.db``（绝对路径，不依赖 cwd）
    """
    global _db_instance
    if _db_instance is None:
        path = db_path or os.environ.get("COST_CONTROL_DB_PATH")
        if not path:
            path = str(_PROJECT_ROOT / "data" / "cost_control.db")
        _db_instance = Database(path)
    return _db_instance


def reset_db() -> None:
    """Reset the DB singleton and dispose of the engine (for testing)."""
    global _db_instance
    _db_instance = None
    reset_engine()
