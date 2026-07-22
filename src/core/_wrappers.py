"""行/会话包装器，从 database.py 提取以控制模块在 1000 行以内。

提供与 sqlite3.Row 兼容的 SQLAlchemy 行包装器、SQL 转换辅助（SQLite → PostgreSQL），
以及类似 sqlite3.Connection API 的会话包装器。
"""

from __future__ import annotations

import contextlib
import re
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import CursorResult, Row
from sqlalchemy.orm import Session

# ── Row wrapper (sqlite3.Row compatibility) ────────────────────────────────


class _RowProxy:
    """Wraps a SQLAlchemy Row to provide sqlite3.Row-compatible dict-like access.

    Supports both r['col'] (string key) and r[0] (integer index), plus dict(r).
    """

    __slots__ = ("_mapping", "_fields", "_data")

    def __init__(self, row: Row):
        self._mapping = row._mapping
        self._fields = row._fields
        self._data = tuple(row)

    def __getitem__(self, key):
        if isinstance(key, str):
            return self._mapping[key]
        return self._data[key]

    def __iter__(self):
        return iter(self._mapping.items())

    def __len__(self):
        return len(self._data)

    def keys(self):
        return self._fields

    def items(self):
        return self._mapping.items()

    def values(self):
        return self._mapping.values()

    def __contains__(self, key):
        return key in self._mapping

    def get(self, key, default=None):
        return self._mapping.get(key, default)

    def __repr__(self):
        return f"RowProxy({dict(self._mapping)})"


def _wrap_row(row: Row | None) -> _RowProxy | None:
    if row is None:
        return None
    return _RowProxy(row)


def _wrap_rows(rows: list[Row]) -> list[_RowProxy]:
    return [_RowProxy(r) for r in rows]


# ── SQL translation helpers ────────────────────────────────────────────────

# Table primary key(s) for INSERT OR REPLACE → ON CONFLICT conversion
_TABLE_PKS: dict[str, str | tuple[str, ...]] = {
    "sessions": "id",
    "optimization_rules": "id",
    "cost_summaries": "session_id",
    "daily_aggregates": "date",
    "project_tracking": "project_name",
    "budgets": "name",
}

# Columns excluded from ON CONFLICT DO UPDATE SET (primary keys)
_SKIP_ON_CONFLICT = frozenset({"id", "session_id", "date", "project_name", "name"})


def _translate_sql(sql: str, params: tuple | list | dict) -> tuple[str, dict]:
    """Convert SQLite-style SQL to SQLAlchemy-compatible form.

    - Converts ? placeholders to :pN named parameters
    - Converts INSERT OR REPLACE to INSERT ... ON CONFLICT
    - Handles INSERT OR IGNORE
    """
    # Convert positional params to named
    param_dict: dict[str, Any]
    if isinstance(params, (tuple, list)):
        param_dict = {f"p{i}": v for i, v in enumerate(params)}
    else:
        param_dict = dict(params)

    # Replace ? with :pN placeholders
    if "?" in sql:
        idx = 0

        def _replace_qmark(m: re.Match) -> str:
            nonlocal idx
            name = f"p{idx}"
            idx += 1
            return f":{name}"

        sql = re.sub(r"\?", _replace_qmark, sql)

    # INSERT OR REPLACE → INSERT ... ON CONFLICT (PostgreSQL)
    m_replace = re.match(
        r"INSERT\s+OR\s+REPLACE\s+INTO\s+(\w+)\s*\(([^)]+)\)\s*VALUES\s*\(([^)]+)\)",
        sql,
        re.IGNORECASE,
    )
    if m_replace:
        table = m_replace.group(1)
        cols_raw = m_replace.group(2)
        vals_raw = m_replace.group(3)
        cols = [c.strip() for c in cols_raw.split(",")]
        vals = [v.strip() for v in vals_raw.split(",")]

        pk = _TABLE_PKS.get(table)
        if pk:
            pk_cols = pk if isinstance(pk, tuple) else (pk,)
            set_clauses = [
                f"{c} = EXCLUDED.{c}"
                for c in cols
                if c not in _SKIP_ON_CONFLICT
            ]
            pk_str = ", ".join(pk_cols)
            set_str = ", ".join(set_clauses)
            sql = (
                f"INSERT INTO {table} ({cols_raw}) VALUES ({', '.join(vals)}) "
                f"ON CONFLICT ({pk_str}) DO UPDATE SET {set_str}"
            )

    # INSERT OR IGNORE → INSERT ... ON CONFLICT DO NOTHING
    m_ignore = re.match(
        r"INSERT\s+OR\s+IGNORE\s+INTO\s+(\w+)\s*\(([^)]+)\)\s*VALUES\s*\(([^)]+)\)",
        sql,
        re.IGNORECASE,
    )
    if m_ignore:
        table = m_ignore.group(1)
        cols_raw = m_ignore.group(2)
        vals_raw = m_ignore.group(3)
        pk = _TABLE_PKS.get(table)
        if pk:
            pk_cols = pk if isinstance(pk, tuple) else (pk,)
            pk_str = ", ".join(pk_cols)
            sql = (
                f"INSERT INTO {table} ({cols_raw}) VALUES ({vals_raw}) "
                f"ON CONFLICT ({pk_str}) DO NOTHING"
            )
        else:
            # Tables without known PK (e.g., tool_events) — just INSERT
            sql = f"INSERT INTO {table} ({cols_raw}) VALUES ({vals_raw})"

    return sql, param_dict


# ── PRAGMA no-op for PostgreSQL ─────────────────────────────────────────────


def _is_pragma(sql: str) -> bool:
    return sql.strip().upper().startswith("PRAGMA")


# ── Session Wrapper ─────────────────────────────────────────────────────────


class _SessionWrapper:
    """Wraps a SQLAlchemy Session to provide an sqlite3.Connection-like API."""

    def __init__(self, session: Session):
        self._session = session
        self._last_result: CursorResult | None = None

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self._session.close()
        return False

    def execute(self, sql: str, params: tuple | list | dict = ()) -> CursorResult:
        if _is_pragma(sql):
            # PRAGMA is SQLite-only; silently skip on PostgreSQL
            from sqlalchemy.engine import CursorResult as CR
            return CR.__new__(CR)

        translated_sql, param_dict = _translate_sql(sql, params)
        result = self._session.execute(text(translated_sql), param_dict)
        self._last_result = result  # type: ignore[assignment]
        return result  # type: ignore[return-value]
    def executemany(self, sql: str, params_list: list[tuple]) -> None:
        if not params_list:
            return
        # Translate SQL once and build param dicts for driver-level executemany
        translated_sql, _ = _translate_sql(sql, params_list[0])
        dict_list = [{f"p{i}": v for i, v in enumerate(params)} for params in params_list]
        self._session.execute(text(translated_sql), dict_list)

    def executescript(self, script: str) -> None:
        """Execute a multi-statement SQL script, splitting on semicolons."""
        for stmt in script.split(";"):
            stmt = stmt.strip()
            if stmt and not _is_pragma(stmt):
                # idempotent scripts may fail harmlessly
                with contextlib.suppress(Exception):
                    self.execute(stmt)

    def commit(self) -> None:
        self._session.commit()

    def close(self) -> None:
        self._session.close()

    @property
    def rowcount(self) -> int:
        return self._last_result.rowcount if self._last_result else 0

    @property
    def lastrowid(self) -> int | None:
        if self._last_result:
            pk = self._last_result.inserted_primary_key
            if pk:
                return pk[0]  # type: ignore[no-any-return]
        return None
