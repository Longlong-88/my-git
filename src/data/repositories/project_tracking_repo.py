"""ProjectTrackingRepository — queries for the project_tracking table."""

from __future__ import annotations

from sqlalchemy import func
from sqlalchemy.orm import Session

from src.data.models.project_tracking import ProjectTrackingModel
from src.data.repositories.base import BaseRepository


class ProjectTrackingRepository(BaseRepository):
    def __init__(self, session: Session) -> None:
        super().__init__(session)

    def find_by_name(self, name: str) -> ProjectTrackingModel | None:
        return (
            self._session.query(ProjectTrackingModel)
            .filter_by(project_name=name)
            .first()
        )

    def get_all_ordered(self) -> list[ProjectTrackingModel]:
        return (
            self._session.query(ProjectTrackingModel)
            .order_by(ProjectTrackingModel.project_name.asc())
            .all()
        )

    def get_distinct_projects(self) -> list[str]:
        rows = (
            self._session.query(ProjectTrackingModel.project_name)
            .order_by(ProjectTrackingModel.project_name)
            .all()
        )
        return [r[0] for r in rows if r[0]]

    def upsert(
        self, project_name: str, project_path: str
    ) -> ProjectTrackingModel:
        existing = self.find_by_name(project_name)
        if existing:
            existing.project_path = project_path
            return existing
        pt = ProjectTrackingModel(
            project_name=project_name,
            project_path=project_path,
        )
        self.add(pt)
        return pt

    def update_savings(self, project_name: str) -> None:
        pt = self.find_by_name(project_name)
        if pt is None:
            return
        from src.data.models.cost_summary import CostSummaryModel
        from src.data.models.optimization_log import OptimizationLogModel

        row = (
            self._session.query(
                func.coalesce(func.sum(OptimizationLogModel.potential_savings_rmb), 0)
            )
            .join(CostSummaryModel, OptimizationLogModel.session_id == CostSummaryModel.session_id)
            .filter(
                CostSummaryModel.project_name == project_name,
                OptimizationLogModel.was_applied,
            )
            .first()
        )
        assert row is not None
        pt.estimated_cost_saved_rmb = float(row[0])
