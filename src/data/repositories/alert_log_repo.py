"""AlertLogRepository — queries for the alert_log table."""

from __future__ import annotations

from sqlalchemy.orm import Session

from src.data.models.alert_log import AlertLogModel
from src.data.repositories.base import BaseRepository


class AlertLogRepository(BaseRepository):
    def __init__(self, session: Session) -> None:
        super().__init__(session)

    def get_by_budget(self, budget_id: int) -> list[AlertLogModel]:
        return (
            self._session.query(AlertLogModel)
            .filter_by(budget_id=budget_id)
            .order_by(AlertLogModel.triggered_at.desc())
            .all()
        )

    def get_recent(self, limit: int = 50) -> list[AlertLogModel]:
        return (
            self._session.query(AlertLogModel)
            .order_by(AlertLogModel.triggered_at.desc())
            .limit(limit)
            .all()
        )

    def get_filtered(
        self,
        budget_id: int | None = None,
        alert_level: str | None = None,
        limit: int = 50,
    ) -> list[AlertLogModel]:
        q = self._session.query(AlertLogModel)
        if budget_id is not None:
            q = q.filter_by(budget_id=budget_id)
        if alert_level is not None:
            q = q.filter_by(alert_level=alert_level)
        return q.order_by(AlertLogModel.triggered_at.desc()).limit(limit).all()
    def get_last_for_budget(
        self, budget_id: int, alert_level: str
    ) -> AlertLogModel | None:
        return (
            self._session.query(AlertLogModel)
            .filter_by(budget_id=budget_id, alert_level=alert_level)
            .order_by(AlertLogModel.triggered_at.desc())
            .first()
        )

    def create(self, **kwargs) -> AlertLogModel:
        entry = AlertLogModel(**kwargs)
        self.add(entry)
        return entry
