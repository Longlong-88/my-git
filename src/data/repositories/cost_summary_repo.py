"""CostSummaryRepository — queries for the cost_summaries table."""

from __future__ import annotations

from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from src.data.models.cost_summary import CostSummaryModel
from src.data.repositories.base import BaseRepository


class CostSummaryRepository(BaseRepository):
    def __init__(self, session: Session) -> None:
        super().__init__(session)

    def get_by_session_id(self, session_id: str) -> CostSummaryModel | None:
        return (
            self._session.query(CostSummaryModel)
            .filter_by(session_id=session_id)
            .first()
        )

    def get_by_project(self, project_name: str) -> list[CostSummaryModel]:
        return (
            self._session.query(CostSummaryModel)
            .filter_by(project_name=project_name)
            .order_by(CostSummaryModel.created_at.desc())
            .all()
        )

    def get_date_range(
        self,
        start_date: str,
        end_date: str,
        project: str | None = None,
    ) -> list[CostSummaryModel]:
        q = self._session.query(CostSummaryModel).filter(
            CostSummaryModel.created_at >= start_date,
            CostSummaryModel.created_at <= end_date,
        )
        if project:
            q = q.filter_by(project_name=project)
        return q.order_by(CostSummaryModel.created_at.desc()).all()
    def get_overview_metrics(self) -> dict:
        row = self._session.query(
            func.coalesce(func.sum(CostSummaryModel.total_cost_rmb), 0).label("total_cost"),
            func.count().label("total_sessions"),
            func.coalesce(
                func.sum(CostSummaryModel.total_input_tokens + CostSummaryModel.total_output_tokens),
                0,
            ).label("total_tokens"),
        ).first()
        assert row is not None
        tc = float(row[0])
        ts = int(row[1])
        tt = int(row[2])
        return {
            "total_cost_rmb": round(tc, 4),
            "total_sessions": ts,
            "total_tokens": tt,
            "avg_tokens_per_rmb": round(tt / tc, 0) if tc > 0 else 0.0,
        }

    def get_cache_hit_rate(self) -> float:
        row = self._session.query(
            func.coalesce(func.sum(CostSummaryModel.total_cache_hit_tokens), 0).label("cache_hit"),
            func.coalesce(
                func.sum(CostSummaryModel.total_input_tokens + CostSummaryModel.total_output_tokens),
                0,
            ).label("total"),
        ).first()
        assert row is not None
        ch = int(row[0])
        total = int(row[1])
        if total == 0:
            return 0.0
        return round(ch / (total + ch), 4)

    def get_model_distribution(self) -> list[dict]:
        rows = (
            self._session.query(
                CostSummaryModel.model,
                func.count().label("cnt"),
                func.sum(CostSummaryModel.total_cost_rmb).label("cost"),
            )
            .filter(CostSummaryModel.model.isnot(None))
            .group_by(CostSummaryModel.model)
            .order_by(func.count().desc())
            .all()
        )
        return [
            {"model": r[0], "sessions": r[1], "cost_rmb": round(float(r[2] or 0), 4)}
            for r in rows
        ]

    def get_project_summaries(self) -> list[dict]:
        rows = (
            self._session.query(
                CostSummaryModel.project_name,
                func.count().label("cnt"),
                func.sum(CostSummaryModel.total_cost_rmb).label("cost"),
                func.sum(CostSummaryModel.total_input_tokens).label("input_t"),
                func.sum(CostSummaryModel.total_output_tokens).label("output_t"),
            )
            .filter(CostSummaryModel.project_name.isnot(None))
            .group_by(CostSummaryModel.project_name)
            .order_by(func.sum(CostSummaryModel.total_cost_rmb).desc())
            .all()
        )
        return [
            {
                "project": r[0],
                "sessions": r[1],
                "cost_rmb": round(float(r[2] or 0), 4),
                "input_tokens": r[3] or 0,
                "output_tokens": r[4] or 0,
            }
            for r in rows
        ]

    def upsert(self, **kwargs) -> CostSummaryModel:
        sid: Any = kwargs.get("session_id")
        existing = self.get_by_session_id(sid)
        if existing:
            for k, v in kwargs.items():
                if v is not None:
                    setattr(existing, k, v)
            return existing
        cs = CostSummaryModel(**kwargs)
        self.add(cs)
        return cs
