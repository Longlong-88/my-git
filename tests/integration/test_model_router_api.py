"""Integration tests for Model Router API endpoints."""

import pytest
from fastapi.testclient import TestClient


class TestModelRouterScore:
    def test_score(self, client: TestClient):
        resp = client.post("/api/v1/model-router/score", json={
            "prompt_text": "Hello, how are you?",
            "tool_count": 2,
        })
        assert resp.status_code == 200
        data = resp.json()
        assert "complexity_score" in data
        assert 0.0 <= data["complexity_score"] <= 1.0

    def test_score_empty_prompt_fails(self, client: TestClient):
        resp = client.post("/api/v1/model-router/score", json={
            "prompt_text": "",
            "tool_count": 0,
        })
        assert resp.status_code == 422


class TestModelRouterRecommend:
    def test_recommend(self, client: TestClient):
        resp = client.post("/api/v1/model-router/recommend", json={
            "complexity_score": 0.5,
        })
        assert resp.status_code == 200
        assert resp.json()["model"] in [
            "deepseek-8b-local",
            "deepseek-v4-flash",
            "deepseek-v4-pro",
        ]


class TestModelRouterRoute:
    def test_route_full_cycle(self, client: TestClient):
        resp = client.post("/api/v1/model-router/route", json={
            "session_id": "test-session-1",
            "prompt_text": "Write a complex algorithm for sorting",
            "tool_count": 5,
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["logged"] is True
        assert "model" in data

    def test_route_empty_session_fails(self, client: TestClient):
        resp = client.post("/api/v1/model-router/route", json={
            "session_id": "",
            "prompt_text": "hello",
        })
        assert resp.status_code == 422


class TestModelRouterStats:
    def test_stats(self, client: TestClient):
        resp = client.get("/api/v1/model-router/stats")
        assert resp.status_code == 200
        data = resp.json()
        assert "total_routing_decisions" in data
        assert "by_model" in data
        assert "potential_savings_rmb" in data


class TestModelRouterLog:
    def test_log(self, client: TestClient):
        resp = client.get("/api/v1/model-router/log?limit=10")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)


class TestBackwardCompat:
    def test_analysis_routing_stats_still_works(self, client: TestClient):
        resp = client.get("/api/v1/analysis/routing-stats")
        assert resp.status_code == 200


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
            yield c
    finally:
        reset_db()
        if old:
            os.environ["COST_CONTROL_DB_PATH"] = old
        os.unlink(db_path)
