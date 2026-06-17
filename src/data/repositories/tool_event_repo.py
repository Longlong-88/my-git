"""ToolEventRepository — queries for the tool_events table."""

from __future__ import annotations

from sqlalchemy import func
from sqlalchemy.orm import Session

from src.data.models.tool_event import ToolEventModel
from src.data.repositories.base import BaseRepository


class ToolEventRepository(BaseRepository):
    def __init__(self, session: Session) -> None:
        super().__init__(session)

    def get_by_session(self, session_id: str) -> list[ToolEventModel]:
        return (
            self._session.query(ToolEventModel)
            .filter_by(session_id=session_id)
            .order_by(ToolEventModel.timestamp.asc())
            .all()
        )

    def count_by_session(self, session_id: str) -> int:
        return self.count(ToolEventModel, session_id=session_id)

    def get_tool_usage_stats(self, limit: int = 20) -> list[dict]:
        rows = (
            self._session.query(
                ToolEventModel.tool_name,
                func.count().label("cnt"),
                func.sum(ToolEventModel.estimated_input_tokens).label("total_input"),
                func.sum(ToolEventModel.estimated_result_tokens).label("total_result"),
                func.avg(ToolEventModel.latency_ms).label("avg_latency"),
            )
            .group_by(ToolEventModel.tool_name)
            .order_by(func.count().desc())
            .limit(limit)
            .all()
        )
        return [
            {
                "tool": r[0],
                "count": r[1],
                "total_input_tokens": r[2] or 0,
                "total_result_tokens": r[3] or 0,
                "avg_latency_ms": round(r[4], 1) if r[4] else 0,
            }
            for r in rows
        ]

    def get_latency_stats(self) -> list[dict]:
        rows = (
            self._session.query(
                ToolEventModel.tool_name,
                func.count().label("cnt"),
                func.avg(ToolEventModel.latency_ms).label("avg_ms"),
                func.min(ToolEventModel.latency_ms).label("min_ms"),
                func.max(ToolEventModel.latency_ms).label("max_ms"),
            )
            .group_by(ToolEventModel.tool_name)
            .order_by(func.avg(ToolEventModel.latency_ms).desc())
            .all()
        )
        return [
            {
                "tool": r[0],
                "count": r[1],
                "avg_ms": round(r[2], 1) if r[2] else 0,
                "min_ms": r[3] or 0,
                "max_ms": r[4] or 0,
            }
            for r in rows
        ]

    def create(self, **kwargs) -> ToolEventModel:
        e = ToolEventModel(**kwargs)
        self.add(e)
        return e
