"""单元测试: BaseRepository + SessionRepository — CRUD 操作、N+1 预防、过滤查询。"""

from __future__ import annotations

import contextlib
import os
import tempfile

import pytest

from src.core.database import Database, reset_db
from src.data.engine import get_session
from src.data.models.session import SessionModel
from src.data.repositories.base import BaseRepository
from src.data.repositories.session_repo import SessionRepository


@pytest.fixture
def db():
    """临时 SQLite 数据库 (空)。"""
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    db_path = tmp.name
    tmp.close()
    database = Database(db_path)
    yield database
    reset_db()
    with contextlib.suppress(OSError):
        os.unlink(db_path)


def _seed_sessions(db: Database) -> None:
    db.execute(
        "INSERT INTO sessions (id, project_name, model_used, status, started_at, ended_at) "
        "VALUES (?, ?, ?, ?, datetime('now', ?), datetime('now', ?))",
        ("s1", "alpha", "deepseek-v4-pro", "active", "-2 hours", "+1 hour"),
    )
    db.execute(
        "INSERT INTO sessions (id, project_name, model_used, status, started_at, ended_at) "
        "VALUES (?, ?, ?, ?, datetime('now', ?), datetime('now', ?))",
        ("s2", "beta", "deepseek-v4-flash", "completed", "-3 hours", "-1 hour"),
    )
    db.execute(
        "INSERT INTO sessions (id, project_name, model_used, status, started_at, ended_at) "
        "VALUES (?, ?, ?, ?, datetime('now', ?), datetime('now', ?))",
        ("s3", "alpha", "deepseek-v4-pro", "active", "-1 hour", "+2 hours"),
    )


# ═══════════════════════════════════════════════════════════════════════════════
# BaseRepository
# ═══════════════════════════════════════════════════════════════════════════════


class TestBaseRepository:
    def test_add(self, db):
        session = get_session()
        repo = BaseRepository(session)
        s = SessionModel(id="t1", model_used="m1")
        result = repo.add(s)
        repo.commit()
        assert result is s
        found = repo.get_by_id(SessionModel, "t1")
        assert found is not None
        assert found.model_used == "m1"
        session.close()

    def test_add_all(self, db):
        session = get_session()
        repo = BaseRepository(session)
        instances = [
            SessionModel(id="ta1", model_used="m1"),
            SessionModel(id="ta2", model_used="m2"),
        ]
        result = repo.add_all(instances)
        repo.commit()
        assert len(result) == 2
        assert repo.count(SessionModel) == 2
        session.close()

    def test_get_by_id_missing(self, db):
        session = get_session()
        repo = BaseRepository(session)
        assert repo.get_by_id(SessionModel, "does-not-exist") is None
        session.close()

    def test_get_by_id_with_eager_load(self, db):
        _seed_sessions(db)
        session = get_session()
        repo = BaseRepository(session)
        found = repo.get_by_id(
            SessionModel, "s1", eager_load=[SessionModel.cost_summary],
        )
        assert found is not None
        assert found.id == "s1"
        session.close()

    def test_get_all(self, db):
        _seed_sessions(db)
        session = get_session()
        repo = BaseRepository(session)
        all_sessions = repo.get_all(SessionModel)
        assert len(all_sessions) == 3
        session.close()

    def test_get_all_with_filters(self, db):
        _seed_sessions(db)
        session = get_session()
        repo = BaseRepository(session)
        active = repo.get_all(SessionModel, status="active")
        assert len(active) == 2
        for s in active:
            assert s.status == "active"
        session.close()

    def test_count(self, db):
        _seed_sessions(db)
        session = get_session()
        repo = BaseRepository(session)
        assert repo.count(SessionModel) == 3
        assert repo.count(SessionModel, project_name="alpha") == 2
        session.close()

    def test_delete(self, db):
        _seed_sessions(db)
        session = get_session()
        repo = BaseRepository(session)
        s = repo.get_by_id(SessionModel, "s1")
        repo.delete(s)
        repo.commit()
        assert repo.get_by_id(SessionModel, "s1") is None
        assert repo.count(SessionModel) == 2
        session.close()

    def test_flush(self, db):
        session = get_session()
        repo = BaseRepository(session)
        s = SessionModel(id="flush1", model_used="m1")
        repo.add(s)
        repo.flush()
        found = repo.get_by_id(SessionModel, "flush1")
        assert found is not None
        session.close()

    def test_rollback(self, db):
        session = get_session()
        repo = BaseRepository(session)
        s = SessionModel(id="rb1", model_used="m1")
        repo.add(s)
        repo.flush()
        repo.rollback()
        session.close()

        session2 = get_session()
        repo2 = BaseRepository(session2)
        assert repo2.get_by_id(SessionModel, "rb1") is None
        session2.close()


# ═══════════════════════════════════════════════════════════════════════════════
# SessionRepository
# ═══════════════════════════════════════════════════════════════════════════════


class TestSessionRepository:
    def test_find_by_id(self, db):
        _seed_sessions(db)
        session = get_session()
        repo = SessionRepository(session)
        assert repo.find_by_id("s1") is not None
        assert repo.find_by_id("s1").project_name == "alpha"
        assert repo.find_by_id("nope") is None
        session.close()

    def test_find_by_id_with_cost(self, db):
        _seed_sessions(db)
        session = get_session()
        repo = SessionRepository(session)
        found = repo.find_by_id_with_cost("s1")
        assert found is not None
        assert found.id == "s1"
        session.close()

    def test_find_by_project(self, db):
        _seed_sessions(db)
        session = get_session()
        repo = SessionRepository(session)
        alpha = repo.find_by_project("alpha")
        assert len(alpha) == 2
        for s in alpha:
            assert s.project_name == "alpha"
        session.close()

    def test_get_active(self, db):
        _seed_sessions(db)
        session = get_session()
        repo = SessionRepository(session)
        active = repo.get_active()
        assert len(active) == 2
        for s in active:
            assert s.status == "active"
        session.close()

    def test_get_recent(self, db):
        _seed_sessions(db)
        session = get_session()
        repo = SessionRepository(session)
        recent = repo.get_recent(limit=2)
        assert len(recent) == 2
        session.close()

    def test_get_date_filtered(self, db):
        _seed_sessions(db)
        session = get_session()
        repo = SessionRepository(session)
        results = repo.get_date_filtered(project="alpha")
        assert len(results) == 2
        results_model = repo.get_date_filtered(model="deepseek-v4-flash")
        assert len(results_model) == 1
        assert results_model[0].id == "s2"
        session.close()

    def test_count_filtered(self, db):
        _seed_sessions(db)
        session = get_session()
        repo = SessionRepository(session)
        assert repo.count_filtered(project="alpha") == 2
        assert repo.count_filtered(model="deepseek-v4-flash") == 1
        assert repo.count_filtered(project="nonexistent") == 0
        session.close()

    def test_get_distinct_projects(self, db):
        _seed_sessions(db)
        session = get_session()
        repo = SessionRepository(session)
        projects = repo.get_distinct_projects()
        assert sorted(projects) == ["alpha", "beta"]
        session.close()

    def test_get_distinct_models(self, db):
        _seed_sessions(db)
        session = get_session()
        repo = SessionRepository(session)
        models = repo.get_distinct_models()
        assert sorted(models) == ["deepseek-v4-flash", "deepseek-v4-pro"]
        session.close()

    def test_create(self, db):
        session = get_session()
        repo = SessionRepository(session)
        s = repo.create(
            session_id="new1",
            model_used="deepseek-v4-pro",
            project_name="gamma",
            cwd="/tmp",
            transcript_path="/tmp/transcript.json",
        )
        repo.commit()
        assert s.id == "new1"
        assert s.project_name == "gamma"
        assert s.status == "active"
        session.close()

    def test_mark_ended(self, db):
        _seed_sessions(db)
        session = get_session()
        repo = SessionRepository(session)
        ok = repo.mark_ended("s1", status="completed")
        repo.commit()
        assert ok is True
        updated = repo.find_by_id("s1")
        assert updated.status == "completed"
        assert updated.ended_at is not None
        session.close()

    def test_mark_ended_missing(self, db):
        session = get_session()
        repo = SessionRepository(session)
        assert repo.mark_ended("ghost") is False
        session.close()
