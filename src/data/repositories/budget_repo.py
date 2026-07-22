"""BudgetRepository — queries for the budgets table."""

from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy.orm import Session

from src.data.models.budget import BudgetModel
from src.data.repositories.base import BaseRepository


class BudgetRepository(BaseRepository):
    def __init__(self, session: Session) -> None:
        super().__init__(session)

    def get_enabled(self) -> list[BudgetModel]:
        return self._session.query(BudgetModel).filter_by(enabled=True).all()
    def get_by_project(self, project_name: str) -> list[BudgetModel]:
        return (
            self._session.query(BudgetModel)
            .filter_by(project_name=project_name)
            .all()
        )

    def find_by_name(self, name: str) -> BudgetModel | None:
        return (
            self._session.query(BudgetModel)
            .filter_by(name=name)
            .first()
        )

    def get_all_ordered(self) -> list[BudgetModel]:
        return (
            self._session.query(BudgetModel)
            .order_by(
                BudgetModel.project_name.is_(None),
                BudgetModel.project_name,
                BudgetModel.name,
            )
            .all()
        )

    def toggle_enabled(self, budget_id: int, enabled: bool) -> bool:
        b = self.get_by_id(BudgetModel, budget_id)
        if b is None:
            return False
        b.enabled = enabled
        return True

    def delete_budget(self, budget_id: int) -> bool:
        b = self.get_by_id(BudgetModel, budget_id)
        if b is None:
            return False
        self.delete(b)
        return True

    def upsert(
        self,
        name: str,
        project_name: str | None = None,
        monthly_limit: float = 100.0,
        warning_pct: float = 80.0,
        critical_pct: float = 100.0,
        enabled: bool = True,
        notification_channels: str = "console",
    ) -> BudgetModel:
        today = date.today()
        period_start = today.replace(day=1)
        if today.month == 12:
            period_end = today.replace(year=today.year + 1, month=1, day=1)
        else:
            period_end = today.replace(month=today.month + 1, day=1)
        period_end = period_end - timedelta(days=1)

        existing = self.find_by_name(name)
        if existing:
            existing.project_name = project_name
            existing.monthly_limit_rmb = monthly_limit
            existing.warning_pct = warning_pct
            existing.critical_pct = critical_pct
            existing.enabled = enabled
            existing.notification_channels = notification_channels
            # 仅在未设置周期时才自动填充当月，避免覆盖已有的计费周期
            if existing.period_start is None:
                existing.period_start = period_start
            if existing.period_end is None:
                existing.period_end = period_end
            return existing

        b = BudgetModel(
            name=name,
            project_name=project_name,
            monthly_limit_rmb=monthly_limit,
            warning_pct=warning_pct,
            critical_pct=critical_pct,
            enabled=enabled,
            notification_channels=notification_channels,
            period_start=period_start,
            period_end=period_end,
        )
        self.add(b)
        return b

    def update_spend(self, budget_name: str) -> None:
        b = self.find_by_name(budget_name)
        if b is None:
            return

        from sqlalchemy import func

        from src.data.models.cost_summary import CostSummaryModel
        from src.data.models.session import SessionModel

        q = self._session.query(
            func.coalesce(func.sum(CostSummaryModel.total_cost_rmb), 0)
        )
        if b.project_name:
            q = q.join(SessionModel, SessionModel.id == CostSummaryModel.session_id).filter(
                SessionModel.project_name == b.project_name,
                func.date(CostSummaryModel.created_at) >= b.period_start,
                func.date(CostSummaryModel.created_at) <= b.period_end,
            )
        else:
            q = q.filter(
                func.date(CostSummaryModel.created_at) >= b.period_start,
                func.date(CostSummaryModel.created_at) <= b.period_end,
            )
        b.current_spend_rmb = float(q.scalar() or 0)
