"""Integration tests for Model Router API endpoints."""

import os
import tempfile
import uuid

import pytest
from fastapi.testclient import TestClient

_AUTH_KEYS_DIR = os.path.join(tempfile.gettempdir(), "test_router_keys")


@pytest.fixture
def client():
    os.makedirs(_AUTH_KEYS_DIR, exist_ok=True)
    from src.api import create_app
    from src.core.database import reset_db

    old = os.environ.get("COST_CONTROL_DB_PATH")
    old_key_dir = os.environ.get("COST_CONTROL_AUTH_KEY_DIR")
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name
    try:
        os.environ["COST_CONTROL_DB_PATH"] = db_path
        os.environ["COST_CONTROL_AUTH_KEY_DIR"] = _AUTH_KEYS_DIR
        reset_db()
        app = create_app()
        with TestClient(app) as c:
            from src.core.rate_limiter import get_rate_limiter
            get_rate_limiter().clear()
            yield c
    finally:
        reset_db()
        if old:
            os.environ["COST_CONTROL_DB_PATH"] = old
        if old_key_dir:
            os.environ["COST_CONTROL_AUTH_KEY_DIR"] = old_key_dir
        else:
            os.environ.pop("COST_CONTROL_AUTH_KEY_DIR", None)
        os.unlink(db_path)


@pytest.fixture
def auth_headers(client):
    """Register random user and return Bearer Authorization header."""
    from src.core.rate_limiter import get_rate_limiter
    get_rate_limiter().clear()
    s = uuid.uuid4().hex[:8]
    client.post("/api/v1/auth/register", json={
        "email": f"router_{s}@test.com",
        "password": "TestShared123!",
        "password_confirm": "TestShared123!",
        "username": f"testuser_{s}",
    })
    resp = client.post("/api/v1/auth/login", json={
        "email": f"router_{s}@test.com",
        "password": "TestShared123!",
    })
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


class TestModelRouterScore:
    def test_score(self, client: TestClient, auth_headers):
        resp = client.post("/api/v1/model-router/score", json={
            "prompt_text": "Hello, how are you?",
            "tool_count": 2,
        }, headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "complexity_score" in data
        assert 0.0 <= data["complexity_score"] <= 1.0

    def test_score_empty_prompt_fails(self, client: TestClient, auth_headers):
        resp = client.post("/api/v1/model-router/score", json={
            "prompt_text": "",
            "tool_count": 0,
        }, headers=auth_headers)
        assert resp.status_code == 422


class TestModelRouterRecommend:
    def test_recommend(self, client: TestClient, auth_headers):
        resp = client.post("/api/v1/model-router/recommend", json={
            "complexity_score": 0.5,
        }, headers=auth_headers)
        assert resp.status_code == 200
        assert resp.json()["model"] in [
            "deepseek-8b-local",
            "deepseek-v4-flash",
            "deepseek-v4-pro",
        ]


class TestModelRouterRoute:
    def test_route_full_cycle(self, client: TestClient, auth_headers):
        resp = client.post("/api/v1/model-router/route", json={
            "session_id": "test-session-1",
            "prompt_text": "Write a complex algorithm for sorting",
            "tool_count": 5,
        }, headers=auth_headers)
        assert resp.status_code == 201
        data = resp.json()
        assert data["logged"] is True
        assert "model" in data

    def test_route_empty_session_fails(self, client: TestClient, auth_headers):
        resp = client.post("/api/v1/model-router/route", json={
            "session_id": "",
            "prompt_text": "hello",
        }, headers=auth_headers)
        assert resp.status_code == 422


class TestModelRouterStats:
    def test_stats(self, client: TestClient, auth_headers):
        resp = client.get("/api/v1/model-router/stats", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "total_routing_decisions" in data
        assert "by_model" in data
        assert "potential_savings_rmb" in data


class TestModelRouterLog:
    def test_log(self, client: TestClient, auth_headers):
        resp = client.get("/api/v1/model-router/log?limit=10", headers=auth_headers)
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)


class TestBackwardCompat:
    def test_analysis_routing_stats_still_works(self, client: TestClient, auth_headers):
        resp = client.get("/api/v1/analysis/routing-stats", headers=auth_headers)
        assert resp.status_code == 200
