"""Tests for ChatService — session management and NLQ integration."""

import pytest

from src.services.chat_service import ChatService, ChatServiceError


@pytest.fixture
def db():
    import os
    import tempfile

    from src.core.database import reset_db

    old = os.environ.get("COST_CONTROL_DB_PATH")
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        path = f.name
    try:
        os.environ["COST_CONTROL_DB_PATH"] = path
        reset_db()
        from src.core.database import get_db as _get
        yield _get()
    finally:
        reset_db()
        if old:
            os.environ["COST_CONTROL_DB_PATH"] = old
        os.unlink(path)


@pytest.fixture
def svc(db):
    return ChatService(db)


class TestAsk:
    def test_ask_new_session(self, svc, db):
        db.execute(
            "INSERT INTO sessions (id, model_used, project_name, status, started_at) "
            "VALUES ('s1', 'deepseek-v4', 'proj-a', 'active', '2026-01-01T00:00:00')"
        )
        db.execute(
            "INSERT INTO cost_summaries (session_id, project_name, model, total_cost_rmb) "
            "VALUES ('s1', 'proj-a', 'deepseek-v4', 0.5)"
        )
        result = svc.ask("哪些项目花费最多？")
        assert result["session_id"] > 0
        assert "answer" in result
        assert "sql_query" in result

    def test_ask_continue_session(self, svc, db):
        db.execute(
            "INSERT INTO sessions (id, model_used, project_name, status, started_at) "
            "VALUES ('s1', 'deepseek-v4', 'proj-a', 'active', '2026-01-01T00:00:00')"
        )
        db.execute(
            "INSERT INTO cost_summaries (session_id, project_name, model, total_cost_rmb) "
            "VALUES ('s1', 'proj-a', 'deepseek-v4', 0.5)"
        )
        session_id = db.create_chat_session(title="Test")
        result1 = svc.ask("哪些项目花费最多？", session_id=session_id)
        assert result1["session_id"] == session_id
        result2 = svc.ask("总共花了多少钱？", session_id=session_id)
        assert result2["session_id"] == session_id
        # Should have 4 messages: 2 user + 2 assistant
        messages = db.get_chat_messages(session_id)
        assert len(messages) == 4

    def test_ask_invalid_session_raises(self, svc):
        with pytest.raises(ChatServiceError, match="未找到"):
            svc.ask("hello", session_id=99999)


class TestSessionManagement:
    def test_list_sessions_empty(self, svc):
        result = svc.list_sessions()
        assert isinstance(result, list)

    def test_list_sessions_with_data(self, svc, db):
        db.execute(
            "INSERT INTO sessions (id, model_used, project_name, status, started_at) "
            "VALUES ('s1', 'deepseek-v4', 'proj-a', 'active', '2026-01-01T00:00:00')"
        )
        db.execute(
            "INSERT INTO cost_summaries (session_id, project_name, model, total_cost_rmb) "
            "VALUES ('s1', 'proj-a', 'deepseek-v4', 0.5)"
        )
        svc.ask("哪些项目花费最多？")
        result = svc.list_sessions()
        assert len(result) >= 1
        assert "title" in result[0]

    def test_get_session_returns_messages(self, svc, db):
        db.execute(
            "INSERT INTO sessions (id, model_used, project_name, status, started_at) "
            "VALUES ('s1', 'deepseek-v4', 'proj-a', 'active', '2026-01-01T00:00:00')"
        )
        db.execute(
            "INSERT INTO cost_summaries (session_id, project_name, model, total_cost_rmb) "
            "VALUES ('s1', 'proj-a', 'deepseek-v4', 0.5)"
        )
        result = svc.ask("哪些项目花费最多？")
        session = svc.get_session(result["session_id"])
        assert session is not None
        assert len(session["messages"]) >= 2

    def test_get_session_missing_returns_none(self, svc):
        assert svc.get_session(99999) is None

    def test_delete_session_success(self, svc, db):
        db.execute(
            "INSERT INTO sessions (id, model_used, project_name, status, started_at) "
            "VALUES ('s1', 'deepseek-v4', 'proj-a', 'active', '2026-01-01T00:00:00')"
        )
        db.execute(
            "INSERT INTO cost_summaries (session_id, project_name, model, total_cost_rmb) "
            "VALUES ('s1', 'proj-a', 'deepseek-v4', 0.5)"
        )
        result = svc.ask("哪些项目花费最多？")
        assert svc.delete_session(result["session_id"]) is True

    def test_delete_session_missing(self, svc):
        assert svc.delete_session(99999) is False


class TestSuggestions:
    def test_get_suggestions_returns_list(self):
        items = ChatService.get_suggestions()
        assert isinstance(items, list)
        assert len(items) >= 4

    def test_each_suggestion_has_text_and_category(self):
        for item in ChatService.get_suggestions():
            assert "text" in item
            assert "category" in item
