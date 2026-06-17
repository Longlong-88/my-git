"""OptimizationLogRepository — queries for the optimization_log table."""

from __future__ import annotations

from sqlalchemy import func
from sqlalchemy.orm import Session

from src.data.models.optimization_log import OptimizationLogModel
from src.data.repositories.base import BaseRepository


class OptimizationLogRepository(BaseRepository):
    def __init__(self, session: Session) -> None:
        super().__init__(session)

    def get_by_session(self, session_id: str) -> list[OptimizationLogModel]:
        return (
            self._session.query(OptimizationLogModel)
            .filter_by(session_id=session_id)
            .order_by(OptimizationLogModel.created_at.desc())
            .all()
        )

    def get_by_rule(self, rule_id: int) -> list[OptimizationLogModel]:
        return (
            self._session.query(OptimizationLogModel)
            .filter_by(rule_id=rule_id)
            .order_by(OptimizationLogModel.created_at.desc())
            .all()
        )

    def get_savings_by_rule_type(self) -> list[dict]:
        from src.data.models.optimization_rule import OptimizationRuleModel

        rows = (
            self._session.query(
                OptimizationRuleModel.rule_type,
                func.count().label("cnt"),
                func.coalesce(func.sum(OptimizationLogModel.potential_savings_rmb), 0).label("savings"),
            )
            .join(OptimizationRuleModel)
            .group_by(OptimizationRuleModel.rule_type)
            .order_by(func.sum(OptimizationLogModel.potential_savings_rmb).desc())
            .all()
        )
        return [
            {"rule_type": r[0], "detections": r[1], "savings_rmb": round(float(r[2]), 4)}
            for r in rows
        ]

    def get_auto_apply_summary(self) -> dict:
        total = self.count(OptimizationLogModel)
        applied = self.count(OptimizationLogModel, was_applied=True)
        row = self._session.query(
            func.coalesce(func.sum(OptimizationLogModel.potential_savings_rmb), 0)
        ).filter_by(was_applied=True).first()
        assert row is not None
        realized = float(row[0])
        return {
            "total_detections": total,
            "applied": applied,
            "apply_rate": round(applied / total, 4) if total > 0 else 0.0,
            "realized_savings_rmb": round(realized, 4),
        }

    def get_savings_trend(self, days: int = 30) -> list[dict]:
        rows = (
            self._session.query(
                func.date(OptimizationLogModel.created_at).label("dt"),
                func.count().label("cnt"),
                func.coalesce(func.sum(OptimizationLogModel.potential_savings_rmb), 0).label("savings"),
            )
            .filter(
                OptimizationLogModel.created_at
                >= func.date("now", f"-{days} days")
            )
            .group_by(func.date(OptimizationLogModel.created_at))
            .order_by(func.date(OptimizationLogModel.created_at))
            .all()
        )
        return [
            {"date": str(r[0]), "detections": r[1], "savings_rmb": round(float(r[2]), 4)}
            for r in rows
        ]

    def get_daily_savings(self, days: int = 30) -> list[dict]:
        rows = (
            self._session.query(
                func.date(OptimizationLogModel.created_at).label("dt"),
                func.coalesce(func.sum(OptimizationLogModel.potential_savings_rmb), 0).label("savings"),
            )
            .filter(
                OptimizationLogModel.created_at
                >= func.date("now", f"-{days} days")
            )
            .group_by(func.date(OptimizationLogModel.created_at))
            .order_by(func.date(OptimizationLogModel.created_at))
            .all()
        )
        return [
            {"date": str(r[0]), "savings_rmb": round(float(r[1]), 4)}
            for r in rows
        ]

    def mark_applied(self, log_id: int) -> bool:
        from datetime import datetime
        entry = self.get_by_id(OptimizationLogModel, log_id)
        if entry is None or entry.was_applied:
            return False
        entry.was_applied = True
        entry.applied_at = datetime.utcnow()
        return True

    def create(self, **kwargs) -> OptimizationLogModel:
        entry = OptimizationLogModel(**kwargs)
        self.add(entry)
        return entry
