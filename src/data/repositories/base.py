"""BaseRepository — SQLAlchemy 模型通用 CRUD 操作。"""

from __future__ import annotations

from typing import Any, TypeVar

from sqlalchemy import text
from sqlalchemy.orm import Session, joinedload

T = TypeVar("T")


class BaseRepository:
    """Generic repository with common CRUD operations.

    Subclass per entity to add domain-specific query methods.

    Use the *eager_load* parameter on read methods to eliminate N+1 queries
    by pre-loading related entities via SQLAlchemy ``joinedload``.
    """

    def __init__(self, session: Session) -> None:
        self._session = session

    @property
    def session(self) -> Session:
        return self._session

    # ── Create ──

    def add(self, instance: T) -> T:
        self._session.add(instance)
        return instance

    def add_all(self, instances: list[T]) -> list[T]:
        self._session.add_all(instances)
        return instances

    # ── Read ──

    def get_by_id(
        self, model_class: type[T], id_: Any, *, eager_load: list[Any] | None = None,
    ) -> T | None:
        q = self._session.query(model_class)
        if eager_load:
            for rel in eager_load:
                q = q.options(joinedload(rel))
        return q.filter(model_class.id == id_).first()  # type: ignore[attr-defined]
    def get_all(
        self, model_class: type[T], *, eager_load: list[Any] | None = None, **filters: Any,
    ) -> list[T]:
        q = self._session.query(model_class)
        if eager_load:
            for rel in eager_load:
                q = q.options(joinedload(rel))
        if filters:
            q = q.filter_by(**filters)
        return q.all()
    def count(self, model_class: type[T], **filters: Any) -> int:
        q = self._session.query(model_class)
        if filters:
            q = q.filter_by(**filters)
        return q.count()
    # ── Delete ──

    def delete(self, instance: T) -> None:
        self._session.delete(instance)

    # ── Raw SQL (compatibility escape hatch) ──

    def execute_raw(self, sql: str, params: dict | tuple = ()) -> Any:
        """Execute raw SQL via SQLAlchemy ``text()``. Prefer ORM methods when possible."""
        if isinstance(params, tuple):
            param_dict = {f"p{i}": v for i, v in enumerate(params)}
        else:
            param_dict = dict(params)
        return self._session.execute(text(sql), param_dict)

    # ── Lifecycle ──

    def flush(self) -> None:
        self._session.flush()

    def commit(self) -> None:
        self._session.commit()

    def rollback(self) -> None:
        self._session.rollback()
