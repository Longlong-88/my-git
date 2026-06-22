"""审计日志端点 — 搜索、过滤和导出安全审计追踪。"""

from datetime import date

from fastapi import APIRouter, Depends, Query

from src.api.dependencies import get_current_user
from src.core.database import Database, get_db
from src.core.rate_limiter import rate_limit

router = APIRouter()


@router.get("/audit-logs")
def api_list_audit_logs(
    user_id: int | None = Query(None, description="Filter by user ID"),
    username: str | None = Query(None, description="Filter by username"),
    action: str | None = Query(None, description="Filter by action (login, logout, create, etc.)"),
    resource: str | None = Query(None, description="Filter by resource type"),
    start_date: date | None = Query(None, description="Start date (inclusive)"),
    end_date: date | None = Query(None, description="End date (inclusive)"),
    search: str | None = Query(None, description="Full-text search in detail field"),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Database = Depends(get_db),
    current_user=Depends(get_current_user),
    _rate: None = Depends(rate_limit("audit")),
):
    """List audit log entries with optional filters and pagination."""
    conditions = []
    params: list = []

    if user_id is not None:
        conditions.append("user_id = ?")
        params.append(user_id)
    if username:
        conditions.append("username = ?")
        params.append(username)
    if action:
        conditions.append("action = ?")
        params.append(action)
    if resource:
        conditions.append("resource = ?")
        params.append(resource)
    if start_date:
        conditions.append("created_at >= ?")
        params.append(start_date.isoformat())
    if end_date:
        conditions.append("created_at <= ?")
        params.append(end_date.isoformat() + "T23:59:59")
    if search:
        conditions.append("detail LIKE ?")
        params.append(f"%{search}%")

    where_clause = " AND ".join(conditions) if conditions else "1=1"
    rows = db.fetch_all(
        f"SELECT * FROM audit_logs WHERE {where_clause} "
        "ORDER BY created_at DESC LIMIT ? OFFSET ?",
        tuple(params) + (limit, offset),
    )
    total = db.fetch_one(
        f"SELECT COUNT(*) as cnt FROM audit_logs WHERE {where_clause}",
        tuple(params),
    )
    return {
        "data": [dict(r) for r in rows],
        "total": total["cnt"] if total else 0,
        "limit": limit,
        "offset": offset,
    }


@router.get("/audit-logs/actions")
def api_audit_actions(db: Database = Depends(get_db), current_user=Depends(get_current_user), _rate: None = Depends(rate_limit("audit"))):
    """Return distinct action types for filter dropdowns."""
    rows = db.fetch_all(
        "SELECT DISTINCT action FROM audit_logs ORDER BY action"
    )
    return {"actions": [r["action"] for r in rows]}


@router.get("/audit-logs/stats")
def api_audit_stats(
    days: int = Query(7, ge=1, le=90),
    db: Database = Depends(get_db),
    current_user=Depends(get_current_user),
    _rate: None = Depends(rate_limit("audit")),
):
    """Return audit log statistics for a given time window."""
    rows = db.fetch_all(
        "SELECT action, DATE(created_at) as day, COUNT(*) as cnt "
        "FROM audit_logs "
        "WHERE created_at >= datetime('now', ?) "
        "GROUP BY action, DATE(created_at) "
        "ORDER BY day DESC, cnt DESC",
        (f"-{days} days",),
    )
    total = db.fetch_one(
        "SELECT COUNT(*) as cnt FROM audit_logs "
        "WHERE created_at >= datetime('now', ?)",
        (f"-{days} days",),
    )
    return {
        "data": [dict(r) for r in rows],
        "total": total["cnt"] if total else 0,
        "days": days,
    }
