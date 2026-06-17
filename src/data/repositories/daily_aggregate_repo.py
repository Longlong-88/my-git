"""DailyAggregateRepository — queries for the daily_aggregates table."""

from __future__ import annotations

from datetime import date

from sqlalchemy.orm import Session

from src.data.models.daily_aggregate import DailyAggregateModel
from src.data.repositories.base import BaseRepository


class DailyAggregateRepository(BaseRepository):
    def __init__(self, session: Session) -> None:
        super().__init__(session)

    def get_by_date(self, d: date | str) -> DailyAggregateModel | None:
        return self.get_by_id(DailyAggregateModel, d)

    def get_date_range(
        self, start_date: str, end_date: str
    ) -> list[DailyAggregateModel]:
        return (
            self._session.query(DailyAggregateModel)
            .filter(
                DailyAggregateModel.date >= start_date,
                DailyAggregateModel.date <= end_date,
            )
            .order_by(DailyAggregateModel.date.asc())
            .all()
        )

    def get_all_ordered(self) -> list[DailyAggregateModel]:
        return (
            self._session.query(DailyAggregateModel)
            .order_by(DailyAggregateModel.date.asc())
            .all()
        )

    def upsert(self, d: date | str, **kwargs) -> DailyAggregateModel:
        existing = self.get_by_id(DailyAggregateModel, d)
        if existing:
            for k, v in kwargs.items():
                if v is not None:
                    setattr(existing, k, v)
            return existing
        da = DailyAggregateModel(date=d, **kwargs)
        self.add(da)
        return da
