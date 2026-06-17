"""ModelRouterLogRepository — queries for the model_router_log table."""

from __future__ import annotations

from sqlalchemy.orm import Session

from src.data.models.model_router_log import ModelRouterLogModel
from src.data.repositories.base import BaseRepository


class ModelRouterLogRepository(BaseRepository):
    def __init__(self, session: Session) -> None:
        super().__init__(session)

    def get_recent(self, limit: int = 50) -> list[ModelRouterLogModel]:
        return (
            self._session.query(ModelRouterLogModel)
            .order_by(ModelRouterLogModel.routed_at.desc())
            .limit(limit)
            .all()
        )

    def get_by_session(self, session_id: str) -> list[ModelRouterLogModel]:
        return (
            self._session.query(ModelRouterLogModel)
            .filter_by(session_id=session_id)
            .order_by(ModelRouterLogModel.routed_at.desc())
            .all()
        )

    def create(self, **kwargs) -> ModelRouterLogModel:
        entry = ModelRouterLogModel(**kwargs)
        self.add(entry)
        return entry
