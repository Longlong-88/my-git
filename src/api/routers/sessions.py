"""会话端点：分页列表和详情。"""

from fastapi import APIRouter, Depends, HTTPException, Query

from src.api.dependencies import get_current_user, get_db
from src.core.database import Database
from src.core.rate_limiter import rate_limit
from src.core.structured_logging import get_structured_logger
from src.data.queries import (
    count_sessions,
    get_all_sessions_date_filtered,
    get_session_detail,
)
from src.schemas import PaginatedSessions, SessionDetail, SessionItem

router = APIRouter()
logger = get_structured_logger("sessions")


@router.get("/sessions", response_model=PaginatedSessions)
def api_sessions(
    project: str | None = Query(None),
    model: str | None = Query(None),
    start_date: str | None = Query(None),
    end_date: str | None = Query(None),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Database = Depends(get_db),
    current_user=Depends(get_current_user),
    _rate: None = Depends(rate_limit("sessions")),
):
    total = count_sessions(db, project, model, start_date, end_date)

    df = get_all_sessions_date_filtered(
        db,
        project=project,
        model=model,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
        offset=offset,
    )
    if df.empty:
        return PaginatedSessions(items=[], total=total, limit=limit, offset=offset)

    return PaginatedSessions(
        items=[SessionItem(**row) for row in df.to_dict("records")],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/sessions/{session_id}", response_model=SessionDetail)
def api_session_detail(session_id: str, db: Database = Depends(get_db), current_user=Depends(get_current_user), _rate: None = Depends(rate_limit("sessions"))):
    detail = get_session_detail(db, session_id)
    if detail is None:
        raise HTTPException(
            status_code=404, detail=f"Session '{session_id}' not found"
        )
    return SessionDetail(**detail)
