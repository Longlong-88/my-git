"""SessionRepository — 会话表查询。"""

from __future__ import annotations

from datetime import datetime
from typing import Any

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

    def list_filtered(
        self,
        filters: list[dict[str, Any]] | None = None,
        sort_orders: list[tuple[str, bool]] | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[SessionModel], int]:
        """数据库层过滤/排序/分页查询。

        Args:
            filters: [{"field": "model_used", "op": "eq", "value": "claude-opus"}, ...]
            sort_orders: [("started_at", True), ...]  — True = desc
            limit: 每页条数
            offset: 偏移量

        Returns:
            (items, total_count)
        """
        q = self._session.query(SessionModel)

        # 应用过滤 — 由调用方确保 filter.field 映射到 SessionModel 的安全列名
        if filters:
            for f in filters:
                field_name = f["field"]
                op = f["op"]
                value = f["value"]

                # 仅允许安全列名（白名单）
                if not hasattr(SessionModel, field_name):
                    continue

                column = getattr(SessionModel, field_name)

                if op == "eq":
                    q = q.filter(column == value)
                elif op == "ne":
                    q = q.filter(column != value)
                elif op == "like":
                    q = q.filter(column.ilike(f"%{value}%"))
                elif op == "gt":
                    q = q.filter(column > value)
                elif op == "gte":
                    q = q.filter(column >= value)
                elif op == "lt":
                    q = q.filter(column < value)
                elif op == "lte":
                    q = q.filter(column <= value)
                elif op == "in" and isinstance(value, list):
                    q = q.filter(column.in_(value))

        # 总数（在排序/分页前）
        total = q.count()

        # 应用排序
        if sort_orders:
            for field_name, desc in sort_orders:
                if hasattr(SessionModel, field_name):
                    column = getattr(SessionModel, field_name)
                    q = q.order_by(column.desc() if desc else column.asc())
        else:
            q = q.order_by(SessionModel.started_at.desc())

        # 分页
        items = q.offset(offset).limit(limit).all()
        return items, total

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
