"""TokenUsageRepository — queries for the token_usage table."""

from __future__ import annotations

from sqlalchemy import func
from sqlalchemy.orm import Session

from src.data.models.token_usage import TokenUsageModel
from src.data.repositories.base import BaseRepository


class TokenUsageRepository(BaseRepository):
    def __init__(self, session: Session) -> None:
        super().__init__(session)

    def get_by_session(self, session_id: str) -> list[TokenUsageModel]:
        return (
            self._session.query(TokenUsageModel)
            .filter_by(session_id=session_id)
            .order_by(TokenUsageModel.recorded_at.asc())
            .all()
        )

    def get_total_by_session(self, session_id: str) -> dict:
        row = (
            self._session.query(
                func.sum(TokenUsageModel.input_tokens).label("input"),
                func.sum(TokenUsageModel.output_tokens).label("output"),
                func.sum(TokenUsageModel.cache_hit_tokens).label("cache_hit"),
                func.sum(TokenUsageModel.cache_write_tokens).label("cache_write"),
                func.sum(TokenUsageModel.cost_total).label("cost"),
            )
            .filter_by(session_id=session_id)
            .first()
        )
        assert row is not None
        return {
            "input_tokens": row[0] or 0,
            "output_tokens": row[1] or 0,
            "cache_hit_tokens": row[2] or 0,
            "cache_write_tokens": row[3] or 0,
            "cost_total": row[4] or 0.0,
        }

    def create(self, **kwargs) -> TokenUsageModel:
        tu = TokenUsageModel(**kwargs)
        self.add(tu)
        return tu
