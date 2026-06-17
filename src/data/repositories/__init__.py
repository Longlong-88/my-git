"""仓库层 — 基于 SQLAlchemy 的实体数据访问。

提供基于 ORM 的清晰替代方案，替代原始 SQL ``Database`` 类。
所有仓库在构造函数中接受 SQLAlchemy ``Session``。

Usage::

    from src.data import get_session
    from src.data.repositories import SessionRepository, BudgetRepository

    session = get_session()
    try:
        repo = SessionRepository(session)
        recent = repo.get_recent(10)
    finally:
        session.close()
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from src.data import get_session as _get_data_session
from src.data.repositories.alert_log_repo import AlertLogRepository
from src.data.repositories.base import BaseRepository
from src.data.repositories.budget_repo import BudgetRepository
from src.data.repositories.cost_summary_repo import CostSummaryRepository
from src.data.repositories.daily_aggregate_repo import DailyAggregateRepository
from src.data.repositories.model_router_log_repo import ModelRouterLogRepository
from src.data.repositories.optimization_log_repo import OptimizationLogRepository
from src.data.repositories.optimization_rule_repo import OptimizationRuleRepository
from src.data.repositories.project_tracking_repo import ProjectTrackingRepository
from src.data.repositories.session_repo import SessionRepository
from src.data.repositories.token_usage_repo import TokenUsageRepository
from src.data.repositories.tool_event_repo import ToolEventRepository

__all__ = [
    "BaseRepository",
    "SessionRepository",
    "ToolEventRepository",
    "TokenUsageRepository",
    "CostSummaryRepository",
    "OptimizationRuleRepository",
    "OptimizationLogRepository",
    "DailyAggregateRepository",
    "ProjectTrackingRepository",
    "ModelRouterLogRepository",
    "BudgetRepository",
    "AlertLogRepository",
    "UnitOfWork",
]


class UnitOfWork:
    """Lightweight unit-of-work that owns a Session and all repositories.

    Usage::

        with UnitOfWork() as uow:
            uow.sessions.create(session_id="abc", model_used="deepseek-v4-flash")
            uow.commit()
    """

    def __init__(self, session: Session | None = None) -> None:
        self._session = session or _get_data_session()
        self._owns_session = session is None

        self.sessions = SessionRepository(self._session)
        self.tool_events = ToolEventRepository(self._session)
        self.token_usage = TokenUsageRepository(self._session)
        self.cost_summaries = CostSummaryRepository(self._session)
        self.optimization_rules = OptimizationRuleRepository(self._session)
        self.optimization_logs = OptimizationLogRepository(self._session)
        self.daily_aggregates = DailyAggregateRepository(self._session)
        self.project_tracking = ProjectTrackingRepository(self._session)
        self.model_router_logs = ModelRouterLogRepository(self._session)
        self.budgets = BudgetRepository(self._session)
        self.alert_logs = AlertLogRepository(self._session)

    def __enter__(self) -> UnitOfWork:
        return self

    def __exit__(self, _exc_type, _exc_val, _exc_tb) -> bool:  # type: ignore[exit-return]
        if _exc_type is None:
            self.commit()
        else:
            self.rollback()
        if self._owns_session:
            self._session.close()
        return False

    def commit(self) -> None:
        self._session.commit()

    def flush(self) -> None:
        self._session.flush()

    def rollback(self) -> None:
        self._session.rollback()
