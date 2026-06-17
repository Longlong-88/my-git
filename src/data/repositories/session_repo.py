"""SessionRepository — 会话表查询。"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session, joinedload

from src.data.models.cost_summary import CostSummaryModel
from src.data.models.session import SessionModel
from src.data.repositories.base import BaseRepository


class SessionRepository(BaseRepository):
    def __init__(self, session: Session) -> None:
        super().__init__(session)

    def find_by_id(self, session_id: str) -> SessionModel | None:
        return self.get_by_id(SessionModel, session_id)

    def find_by_id_with_cost(self, session_id: str) -> SessionModel | None:
        """Get a session with its cost summary eagerly loaded (avoids N+1)."""
        q = (
            self._session.query(SessionModel)
            .outerjoin(CostSummaryModel, CostSummaryModel.session_id == SessionModel.id)
            .options(joinedload(SessionModel.cost_summary))
            .filter(SessionModel.id == session_id)
        )
        return q.first()

    def find_by_project(self, project_name: str) -> list[SessionModel]:
        return (
            self._session.query(SessionModel)
            .filter_by(project_name=project_name)
            .order_by(SessionModel.started_at.desc())
            .all()
        )

    def get_active(self) -> list[SessionModel]:
        return (
            self._session.query(SessionModel)
            .filter_by(status="active")
            .order_by(SessionModel.started_at.desc())
            .all()
        )

    def get_recent(self, limit: int = 10) -> list[SessionModel]:
        return (
            self._session.query(SessionModel)
            .order_by(SessionModel.started_at.desc())
            .limit(limit)
            .all()
        )

    def get_date_filtered(
        self,
        start_date: str | None = None,
        end_date: str | None = None,
        project: str | None = None,
        model: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[SessionModel]:
        q = self._session.query(SessionModel)
        if project:
            q = q.filter_by(project_name=project)
        if model:
            q = q.filter_by(model_used=model)
        if start_date:
            q = q.filter(SessionModel.started_at >= start_date)
        if end_date:
            q = q.filter(SessionModel.started_at <= end_date)
        return q.order_by(SessionModel.started_at.desc()).offset(offset).limit(limit).all()
    def count_filtered(
        self,
        project: str | None = None,
        model: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> int:
        q = self._session.query(SessionModel)
        if project:
            q = q.filter_by(project_name=project)
        if model:
            q = q.filter_by(model_used=model)
        if start_date:
            q = q.filter(SessionModel.started_at >= start_date)
        if end_date:
            q = q.filter(SessionModel.started_at <= end_date)
        return q.count()
    def get_distinct_projects(self) -> list[str]:
        rows = (
            self._session.query(SessionModel.project_name)
            .distinct()
            .filter(SessionModel.project_name.isnot(None))
            .order_by(SessionModel.project_name)
            .all()
        )
        return [r[0] for r in rows if r[0]]

    def get_distinct_models(self) -> list[str]:
        rows = (
            self._session.query(SessionModel.model_used)
            .distinct()
            .order_by(SessionModel.model_used)
            .all()
        )
        return [r[0] for r in rows if r[0]]

    def create(
        self,
        session_id: str,
        model_used: str,
        project_name: str | None = None,
        cwd: str | None = None,
        transcript_path: str | None = None,
    ) -> SessionModel:
        s = SessionModel(
            id=session_id,
            model_used=model_used,
            project_name=project_name,
            cwd=cwd,
            transcript_path=transcript_path,
        )
        self.add(s)
        return s

    def mark_ended(self, session_id: str, status: str = "completed") -> bool:
        s = self.find_by_id(session_id)
        if s is None:
            return False
        s.ended_at = datetime.utcnow()
        s.status = status
        return True
