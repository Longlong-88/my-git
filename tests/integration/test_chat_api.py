"""Chat With Data API 端点集成测试。"""

import pytest
from fastapi.testclient import TestClient


class TestChatAsk:
    def test_ask_creates_new_session(self, client: TestClient):
        resp = client.post("/api/v1/chat/ask", json={
            "question": "哪些项目花费最多？",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["session_id"] > 0
        assert data["message_id"] > 0
        assert "answer" in data

    def test_ask_existing_session(self, client: TestClient):
        r1 = client.post("/api/v1/chat/ask", json={
            "question": "各模型成本分布如何？",
        })
        sid = r1.json()["session_id"]
        r2 = client.post("/api/v1/chat/ask", json={
            "session_id": sid,
            "question": "哪些项目花费最多？",
        })
        assert r2.status_code == 200
        assert r2.json()["session_id"] == sid

    def test_ask_nonexistent_session_422(self, client: TestClient):
        resp = client.post("/api/v1/chat/ask", json={
            "session_id": 99999,
            "question": "hello",
        })
        assert resp.status_code == 422


class TestChatSessions:
    def test_list_sessions(self, client: TestClient):
        client.post("/api/v1/chat/ask", json={"question": "test question"})
        resp = client.get("/api/v1/chat/sessions")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)
        assert len(resp.json()) >= 1

    def test_get_session_detail(self, client: TestClient):
        ask = client.post("/api/v1/chat/ask", json={"question": "哪些项目花费最多？"})
        sid = ask.json()["session_id"]
        resp = client.get(f"/api/v1/chat/sessions/{sid}")
        assert resp.status_code == 200
        data = resp.json()
        assert data["id"] == sid
        assert len(data["messages"]) >= 2  # user + assistant

    def test_get_nonexistent_session_404(self, client: TestClient):
        resp = client.get("/api/v1/chat/sessions/99999")
        assert resp.status_code == 404

    def test_delete_session(self, client: TestClient):
        ask = client.post("/api/v1/chat/ask", json={"question": "哪些项目花费最多？"})
        sid = ask.json()["session_id"]
        resp = client.delete(f"/api/v1/chat/sessions/{sid}")
        assert resp.status_code == 200
        assert resp.json()["detail"] == "Session deleted"

    def test_delete_nonexistent_404(self, client: TestClient):
        resp = client.delete("/api/v1/chat/sessions/99999")
        assert resp.status_code == 404


class TestChatSuggestions:
    def test_suggestions(self, client: TestClient):
        resp = client.get("/api/v1/chat/suggestions")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["suggestions"]) >= 1
        assert "text" in data["suggestions"][0]


@pytest.fixture
def client():
    import os
    import tempfile

    from src.api import create_app
    from src.core.database import reset_db

    old = os.environ.get("COST_CONTROL_DB_PATH")
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name
    try:
        os.environ["COST_CONTROL_DB_PATH"] = db_path
        reset_db()
        app = create_app()
        with TestClient(app) as c:
            from src.core.rate_limiter import get_rate_limiter
            get_rate_limiter().clear()
            yield c
    finally:
        from src.core.rate_limiter import get_rate_limiter
        get_rate_limiter().clear()
        reset_db()
        if old:
            os.environ["COST_CONTROL_DB_PATH"] = old
        os.unlink(db_path)
