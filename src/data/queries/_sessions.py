"""会话级查询：列表、详情和筛选辅助。"""

import pandas as pd

from src.core.database import Database


def get_recent_sessions(db: Database, limit: int = 10) -> pd.DataFrame:
    """Recent sessions for the overview table."""
    rows = db.fetch_all("""
        SELECT s.id, s.project_name, s.model_used, s.started_at, s.ended_at,
               s.status, cs.total_input_tokens, cs.total_output_tokens,
               cs.total_cost_rmb, cs.duration_minutes, cs.tool_calls_count,
               cs.tokens_per_rmb
        FROM sessions s
        LEFT JOIN cost_summaries cs ON cs.session_id = s.id
        ORDER BY s.started_at DESC
        LIMIT ?
    """, (limit,))
    if not rows:
        return pd.DataFrame(columns=[
            "session_id", "project", "model", "started_at", "status",
            "input_tokens", "output_tokens", "cost_rmb", "duration_min",
            "tool_calls", "tokens_per_rmb"
        ])
    return pd.DataFrame([{
        "session_id": r["id"][:8] + "..." if r["id"] and len(r["id"]) > 12 else r["id"],
        "session_id_full": r["id"],
        "project": r["project_name"] or "-",
        "model": r["model_used"],
        "started_at": r["started_at"],
        "status": r["status"],
        "input_tokens": r["total_input_tokens"] or 0,
        "output_tokens": r["total_output_tokens"] or 0,
        "cost_rmb": r["total_cost_rmb"] or 0,
        "duration_min": r["duration_minutes"] or 0,
        "tool_calls": r["tool_calls_count"] or 0,
        "tokens_per_rmb": r["tokens_per_rmb"] or 0,
    } for r in rows])


def get_all_sessions(
    db: Database,
    project: str | None = None,
    model: str | None = None,
    limit: int = 50,
) -> pd.DataFrame:
    """Filtered session list for the sessions page."""
    conditions = []
    params = []
    if project:
        conditions.append("s.project_name = ?")
        params.append(project)
    if model:
        conditions.append("s.model_used = ?")
        params.append(model)

    where = ""
    if conditions:
        where = "WHERE " + " AND ".join(conditions)

    rows = db.fetch_all(f"""
        SELECT s.id, s.project_name, s.model_used, s.started_at, s.ended_at,
               s.status, s.cwd,
               cs.total_input_tokens, cs.total_output_tokens,
               cs.total_cost_rmb, cs.api_cost_rmb, cs.local_cost_rmb,
               cs.duration_minutes, cs.tool_calls_count, cs.tokens_per_rmb
        FROM sessions s
        LEFT JOIN cost_summaries cs ON cs.session_id = s.id
        {where}
        ORDER BY s.started_at DESC
        LIMIT ?
    """, (*params, limit))

    if not rows:
        return pd.DataFrame()

    return pd.DataFrame([{
        "session_id": r["id"],
        "project": r["project_name"] or "-",
        "model": r["model_used"],
        "started_at": r["started_at"],
        "ended_at": r["ended_at"],
        "status": r["status"],
        "cwd": r["cwd"],
        "input_tokens": r["total_input_tokens"] or 0,
        "output_tokens": r["total_output_tokens"] or 0,
        "total_cost": r["total_cost_rmb"] or 0,
        "api_cost": r["api_cost_rmb"] or 0,
        "local_cost": r["local_cost_rmb"] or 0,
        "duration_min": r["duration_minutes"] or 0,
        "tool_calls": r["tool_calls_count"] or 0,
        "tokens_per_rmb": r["tokens_per_rmb"] or 0,
    } for r in rows])


def get_session_detail(db: Database, session_id: str) -> dict | None:
    """Full detail for a single session including tool events."""
    session = db.fetch_one("""
        SELECT s.*, cs.total_input_tokens, cs.total_output_tokens,
               cs.total_cache_hit_tokens, cs.total_cost_rmb, cs.api_cost_rmb,
               cs.local_cost_rmb, cs.tool_calls_count, cs.duration_minutes,
               cs.tokens_per_rmb
        FROM sessions s
        LEFT JOIN cost_summaries cs ON cs.session_id = s.id
        WHERE s.id = ?
    """, (session_id,))
    if not session:
        return None

    tools = db.fetch_all("""
        SELECT tool_name, tool_input_size, tool_result_size,
               estimated_input_tokens, estimated_result_tokens, timestamp
        FROM tool_events
        WHERE session_id = ?
        ORDER BY timestamp ASC
    """, (session_id,))

    return {
        "session_id": session["id"],
        "project": session["project_name"] or "-",
        "model": session["model_used"],
        "started_at": session["started_at"],
        "ended_at": session["ended_at"],
        "status": session["status"],
        "cwd": session["cwd"],
        "input_tokens": session["total_input_tokens"] or 0,
        "output_tokens": session["total_output_tokens"] or 0,
        "cache_hit_tokens": session["total_cache_hit_tokens"] or 0,
        "total_cost": session["total_cost_rmb"] or 0,
        "api_cost": session["api_cost_rmb"] or 0,
        "local_cost": session["local_cost_rmb"] or 0,
        "duration_min": session["duration_minutes"] or 0,
        "tool_calls": session["tool_calls_count"] or 0,
        "tokens_per_rmb": session["tokens_per_rmb"] or 0,
        "tool_events": [{
            "name": t["tool_name"],
            "input_size": t["tool_input_size"],
            "result_size": t["tool_result_size"],
            "est_input_tokens": t["estimated_input_tokens"],
            "est_result_tokens": t["estimated_result_tokens"],
            "timestamp": t["timestamp"],
        } for t in tools],
    }


def get_all_sessions_date_filtered(
    db: Database,
    project: str | None = None,
    model: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> pd.DataFrame:
    """Filtered session list with date range support and pagination."""
    conditions = []
    params = []
    if project:
        conditions.append("s.project_name = ?")
        params.append(project)
    if model:
        conditions.append("s.model_used = ?")
        params.append(model)
    if start_date:
        conditions.append("DATE(s.started_at) >= ?")
        params.append(start_date)
    if end_date:
        conditions.append("DATE(s.started_at) <= ?")
        params.append(end_date)

    where = ""
    if conditions:
        where = "WHERE " + " AND ".join(conditions)

    rows = db.fetch_all(f"""
        SELECT s.id, s.project_name, s.model_used, s.started_at, s.ended_at,
               s.status, s.cwd,
               cs.total_input_tokens, cs.total_output_tokens,
               cs.total_cost_rmb, cs.api_cost_rmb, cs.local_cost_rmb,
               cs.duration_minutes, cs.tool_calls_count, cs.tokens_per_rmb
        FROM sessions s
        LEFT JOIN cost_summaries cs ON cs.session_id = s.id
        {where}
        ORDER BY s.started_at DESC
        LIMIT ? OFFSET ?
    """, (*params, limit, offset))

    if not rows:
        return pd.DataFrame()

    return pd.DataFrame([{
        "session_id": r["id"],
        "project": r["project_name"] or "-",
        "model": r["model_used"],
        "started_at": r["started_at"],
        "ended_at": r["ended_at"],
        "status": r["status"],
        "cwd": r["cwd"],
        "input_tokens": r["total_input_tokens"] or 0,
        "output_tokens": r["total_output_tokens"] or 0,
        "total_cost": r["total_cost_rmb"] or 0,
        "api_cost": r["api_cost_rmb"] or 0,
        "local_cost": r["local_cost_rmb"] or 0,
        "duration_min": r["duration_minutes"] or 0,
        "tool_calls": r["tool_calls_count"] or 0,
        "tokens_per_rmb": r["tokens_per_rmb"] or 0,
    } for r in rows])


def count_sessions(
    db: Database,
    project: str | None = None,
    model: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
) -> int:
    """Count sessions matching the optional filters."""
    conditions = []
    params: list = []
    if project:
        conditions.append("s.project_name = ?")
        params.append(project)
    if model:
        conditions.append("s.model_used = ?")
        params.append(model)
    if start_date:
        conditions.append("DATE(s.started_at) >= ?")
        params.append(start_date)
    if end_date:
        conditions.append("DATE(s.started_at) <= ?")
        params.append(end_date)
    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
    row = db.fetch_one(
        f"SELECT COUNT(*) as cnt FROM sessions s {where}", tuple(params)
    )
    return row["cnt"] if row else 0


def get_distinct_projects(db: Database) -> list[str]:
    """List of all project names for filter dropdowns."""
    rows = db.fetch_all(
        "SELECT DISTINCT project_name FROM project_tracking ORDER BY project_name"
    )
    return [r["project_name"] for r in rows] if rows else []


def get_distinct_models(db: Database) -> list[str]:
    """List of all models used for filter dropdowns."""
    rows = db.fetch_all(
        "SELECT DISTINCT model_used FROM sessions ORDER BY model_used"
    )
    return [r["model_used"] for r in rows] if rows else []
