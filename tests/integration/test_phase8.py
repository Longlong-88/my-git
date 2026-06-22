"""Phase 8: REST API tests — ~50 tests via FastAPI TestClient."""

import contextlib
import os
import tempfile
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

AUTH_KEYS_DIR = os.path.join(tempfile.gettempdir(), "test_phase8_keys")


@pytest.fixture
def client():
    """TestClient backed by a fresh temp database.

    Each test gets a fresh client with rate limiter cleared and auth keys set up.
    """
    os.makedirs(AUTH_KEYS_DIR, exist_ok=True)
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    db_path = tmp.name
    tmp.close()
    _prev_db_path = os.environ.get("COST_CONTROL_DB_PATH")
    os.environ["COST_CONTROL_DB_PATH"] = db_path
    os.environ["COST_CONTROL_AUTH_KEY_DIR"] = AUTH_KEYS_DIR

    from src.core.database import reset_db
    reset_db()

    # Create DB tables
    from src.data.engine import get_session as _gs
    session = _gs()
    try:
        from src.data.base import Base
        Base.metadata.create_all(session.get_bind())
    finally:
        session.close()

    from src.api import create_app
    app = create_app()
    with TestClient(app) as tc:
        from src.core.rate_limiter import get_rate_limiter
        get_rate_limiter().clear()
        yield tc

    from src.core.rate_limiter import get_rate_limiter
    get_rate_limiter().clear()
    from src.core.cache import reset_cache_manager
    reset_cache_manager()
    from src.data.engine import reset_engine
    reset_db()
    with contextlib.suppress(Exception):
        reset_engine()
    if _prev_db_path is not None:
        os.environ["COST_CONTROL_DB_PATH"] = _prev_db_path
    else:
        os.environ.pop("COST_CONTROL_DB_PATH", None)
    with contextlib.suppress(PermissionError, OSError):
        Path(db_path).unlink(missing_ok=True)


def _register_and_get_headers(client: TestClient) -> dict:
    """Register a random test user, login, and return auth headers."""
    s = uuid.uuid4().hex[:8]
    client.post("/api/v1/auth/register", json={
        "email": f"p8_{s}@test.com",
        "username": f"p8_{s}",
        "password": "TestPass123!",
        "password_confirm": "TestPass123!",
    })
    login = client.post("/api/v1/auth/login", json={
        "email": f"p8_{s}@test.com",
        "password": "TestPass123!",
    })
    token = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _populate(db):
    """Insert test sessions + cost summaries + budgets + alerts."""
    for sid, proj, model, cost, inp, out in [
        ("sess-001", "proj-x", "deepseek-v4-pro", 0.050, 2000, 800),
        ("sess-002", "proj-x", "deepseek-v4-flash", 0.015, 1500, 600),
        ("sess-003", "proj-y", "deepseek-v4-pro", 0.120, 5000, 2000),
    ]:
        db.insert_session(sid, model, project_name=proj)
        db.upsert_cost_summary({
            "session_id": sid, "project_name": proj, "model": model,
            "total_input_tokens": inp, "total_output_tokens": out,
            "total_cache_hit_tokens": 0, "total_cost_rmb": cost,
            "api_cost_rmb": cost, "local_cost_rmb": 0.0,
            "tool_calls_count": 2, "duration_minutes": 5.0,
            "tokens_per_rmb": int((inp + out) / cost) if cost > 0 else 0,
        })
        db.execute(
            "INSERT INTO tool_events(session_id, tool_name, tool_input_size, "
            "tool_result_size, estimated_input_tokens, estimated_result_tokens) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (sid, "read_file", 100, 500, 50, 200),
        )
    db.upsert_budget("test-budget", monthly_limit=500.0)
    db.upsert_budget("proj-x-budget", project_name="proj-x", monthly_limit=200.0)
    for proj in ("proj-x", "proj-y"):
        db.upsert_project_tracking(proj, f"/home/{proj}")
    db.insert_alert_log({
        "budget_name": "test-budget", "budget_id": 1,
        "alert_level": "warning", "alert_title": "Test Warning",
        "alert_message": "Budget nearing limit", "channels_used": "console",
        "current_spend": 50.0, "monthly_limit": 500.0, "spend_pct": 10.0,
    })


@pytest.fixture
def populated_client(client):
    """TestClient with pre-loaded sessions, budgets, and alerts."""
    from src.core.database import get_db
    db = get_db()
    _populate(db)
    return client


# ── Overview ─────────────────────────────────────────────────────────────────

class TestOverview:
    def test_overview_empty(self, client):
        headers = _register_and_get_headers(client)
        resp = client.get("/api/v1/overview", headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_sessions"] == 0
        assert data["total_cost_rmb"] == 0.0

    def test_overview_requires_auth(self, client):
        resp = client.get("/api/v1/overview")
        assert resp.status_code in (401, 422)

    def test_overview_with_data(self, populated_client):
        headers = _register_and_get_headers(populated_client)
        resp = populated_client.get("/api/v1/overview", headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_sessions"] == 3
        assert data["total_cost_rmb"] > 0

    def test_trends_empty(self, client):
        headers = _register_and_get_headers(client)
        resp = client.get("/api/v1/trends/daily", headers=headers)
        assert resp.status_code == 200
        assert resp.json() == []

    def test_trends_requires_auth(self, client):
        resp = client.get("/api/v1/trends/daily")
        assert resp.status_code in (401, 422)

    def test_trends_with_date_filter(self, populated_client):
        headers = _register_and_get_headers(populated_client)
        resp = populated_client.get(
            "/api/v1/trends/daily?start_date=2020-01-01&end_date=2030-01-01",
            headers=headers,
        )
        assert resp.status_code == 200


# ── Sessions ─────────────────────────────────────────────────────────────────

class TestSessions:
    def test_sessions_empty(self, client):
        headers = _register_and_get_headers(client)
        resp = client.get("/api/v1/sessions", headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["items"] == []
        assert data["total"] == 0

    def test_sessions_requires_auth(self, client):
        resp = client.get("/api/v1/sessions")
        assert resp.status_code in (401, 422)

    def test_sessions_with_data(self, populated_client):
        headers = _register_and_get_headers(populated_client)
        resp = populated_client.get("/api/v1/sessions", headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["items"]) == 3
        assert data["total"] == 3

    def test_sessions_pagination_limit(self, populated_client):
        headers = _register_and_get_headers(populated_client)
        resp = populated_client.get("/api/v1/sessions?limit=1", headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["items"]) == 1
        assert data["total"] == 3
        assert data["limit"] == 1

    def test_sessions_offset(self, populated_client):
        headers = _register_and_get_headers(populated_client)
        resp = populated_client.get("/api/v1/sessions?limit=1&offset=2", headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["items"]) == 1
        assert data["offset"] == 2

    def test_sessions_filter_by_project(self, populated_client):
        headers = _register_and_get_headers(populated_client)
        resp = populated_client.get("/api/v1/sessions?project=proj-x", headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 2
        assert all(i["project"] == "proj-x" for i in data["items"])

    def test_sessions_filter_by_model(self, populated_client):
        headers = _register_and_get_headers(populated_client)
        resp = populated_client.get("/api/v1/sessions?model=deepseek-v4-pro", headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 2

    def test_sessions_filter_by_date(self, populated_client):
        headers = _register_and_get_headers(populated_client)
        resp = populated_client.get(
            "/api/v1/sessions?start_date=2020-01-01&end_date=2030-12-31",
            headers=headers,
        )
        assert resp.status_code == 200
        assert resp.json()["total"] == 3

    def test_sessions_limit_clamped(self, populated_client):
        headers = _register_and_get_headers(populated_client)
        resp = populated_client.get("/api/v1/sessions?limit=999", headers=headers)
        assert resp.status_code == 422  # exceeds max 500

    def test_session_detail_found(self, populated_client):
        headers = _register_and_get_headers(populated_client)
        resp = populated_client.get("/api/v1/sessions/sess-001", headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["session_id"] == "sess-001"
        assert data["project"] == "proj-x"
        assert len(data["tool_events"]) == 1

    def test_session_detail_not_found(self, client):
        headers = _register_and_get_headers(client)
        resp = client.get("/api/v1/sessions/nonexistent", headers=headers)
        assert resp.status_code == 404


# ── Projects ─────────────────────────────────────────────────────────────────

class TestProjects:
    def test_projects_empty(self, client):
        resp = client.get("/api/v1/projects")
        assert resp.status_code == 200
        assert resp.json() == []

    def test_projects_with_data(self, populated_client):
        resp = populated_client.get("/api/v1/projects")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) >= 1

    def test_project_detail_found(self, populated_client):
        resp = populated_client.get("/api/v1/projects/proj-x")
        assert resp.status_code == 200
        data = resp.json()
        assert data["project"] == "proj-x"

    def test_project_detail_not_found(self, client):
        resp = client.get("/api/v1/projects/nonexistent")
        assert resp.status_code == 404


# ── Budgets ──────────────────────────────────────────────────────────────────

class TestBudgets:
    def test_budgets_list_empty(self, client):
        resp = client.get("/api/v1/budgets")
        assert resp.status_code == 200
        assert resp.json() == []

    def test_budgets_list_with_data(self, populated_client):
        resp = populated_client.get("/api/v1/budgets")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 2
        assert data[0]["name"] in ("test-budget", "proj-x-budget")

    def test_budget_create(self, client):
        resp = client.post("/api/v1/budgets", json={
            "name": "new-budget",
            "monthly_limit": 300.0,
            "warning_pct": 80.0,
            "critical_pct": 100.0,
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["name"] == "new-budget"
        assert data["monthly_limit_rmb"] == 300.0
        assert data["spend_pct"] == 0.0
        assert data["status"] == "ok"

    def test_budget_upsert_existing(self, populated_client):
        resp = populated_client.post("/api/v1/budgets", json={
            "name": "test-budget",
            "monthly_limit": 999.0,
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["monthly_limit_rmb"] == 999.0

    def test_budget_create_unlimited(self, client):
        resp = client.post("/api/v1/budgets", json={
            "name": "unlimited-budget",
            "monthly_limit": 0.0,
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["status"] == "ok"
        assert data["spend_pct"] == 0.0

    def test_budget_detail_found(self, populated_client):
        resp = populated_client.get("/api/v1/budgets/1")
        assert resp.status_code == 200
        data = resp.json()
        assert data["name"] == "test-budget"
        assert "daily_burn" in data

    def test_budget_detail_not_found(self, client):
        resp = client.get("/api/v1/budgets/999")
        assert resp.status_code == 404

    def test_budget_delete(self, populated_client):
        resp = populated_client.delete("/api/v1/budgets/2")
        assert resp.status_code == 200
        data = resp.json()
        assert "deleted" in data["detail"]

    def test_budget_delete_not_found(self, client):
        resp = client.delete("/api/v1/budgets/999")
        assert resp.status_code == 404

    def test_budget_toggle(self, populated_client):
        resp = populated_client.put(
            "/api/v1/budgets/1/toggle", json={"enabled": False}
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["enabled"] is False

    def test_budget_toggle_not_found(self, client):
        resp = client.put(
            "/api/v1/budgets/999/toggle", json={"enabled": False}
        )
        assert resp.status_code == 404


# ── Alerts ───────────────────────────────────────────────────────────────────

class TestAlerts:
    def test_alerts_list_empty(self, client):
        resp = client.get("/api/v1/alerts")
        assert resp.status_code == 200
        assert resp.json() == []

    def test_alerts_list_with_data(self, populated_client):
        resp = populated_client.get("/api/v1/alerts")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1
        assert data[0]["alert_level"] == "warning"

    def test_alerts_filter_by_level(self, populated_client):
        resp = populated_client.get("/api/v1/alerts?alert_level=critical")
        assert resp.status_code == 200
        assert resp.json() == []

    def test_alerts_check_empty(self, client):
        resp = client.post("/api/v1/alerts/check")
        assert resp.status_code == 200
        data = resp.json()
        assert "budgets" in data
        assert "spikes" in data

    def test_alerts_check_with_budgets(self, populated_client):
        resp = populated_client.post("/api/v1/alerts/check")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["budgets"]) >= 1


# ── Optimization ─────────────────────────────────────────────────────────────

class TestOptimization:
    def test_rules_list(self, client):
        resp = client.get("/api/v1/optimization/rules")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 8  # 8 seed rules

    def test_rules_toggle(self, client):
        resp = client.put(
            "/api/v1/optimization/rules/1/toggle?enabled=false"
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["enabled"] is False

    def test_rules_toggle_not_found(self, client):
        resp = client.put(
            "/api/v1/optimization/rules/999/toggle?enabled=false"
        )
        assert resp.status_code == 404

    def test_optimization_log_empty(self, client):
        resp = client.get("/api/v1/optimization/log")
        assert resp.status_code == 200
        assert resp.json() == []


# ── Models ───────────────────────────────────────────────────────────────────

class TestModels:
    def test_models_list_empty(self, client):
        resp = client.get("/api/v1/models")
        assert resp.status_code == 200
        assert resp.json() == []

    def test_models_list_with_data(self, populated_client):
        resp = populated_client.get("/api/v1/models")
        assert resp.status_code == 200
        data = resp.json()
        assert "deepseek-v4-pro" in data
        assert "deepseek-v4-flash" in data

    def test_model_distribution_empty(self, client):
        resp = client.get("/api/v1/models/distribution")
        assert resp.status_code == 200
        assert resp.json() == []

    def test_model_distribution_with_data(self, populated_client):
        resp = populated_client.get("/api/v1/models/distribution")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) >= 2


# ── Config ───────────────────────────────────────────────────────────────────

class TestConfig:
    def test_config_has_expected_keys(self, client, auth_headers):
        resp = client.get("/api/v1/config", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "database" in data
        assert "budgets" in data
        assert "notifications" in data
        assert "api" in data

    def test_config_redacts_secrets(self, client, auth_headers):
        resp = client.get("/api/v1/config", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["deepseek_api"]["api_key_env"] == "***"
        assert data["notifications"]["slack"]["webhook_url_env"] == "***"
        assert data["notifications"]["email"]["password_env"] == "***"


# ── Pagination & Edge Cases ──────────────────────────────────────────────────

class TestPagination:
    def test_limit_zero_rejected(self, client):
        headers = _register_and_get_headers(client)
        resp = client.get("/api/v1/sessions?limit=0", headers=headers)
        assert resp.status_code == 422

    def test_offset_beyond_total(self, populated_client):
        headers = _register_and_get_headers(populated_client)
        resp = populated_client.get("/api/v1/sessions?offset=100", headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["items"] == []
        assert data["total"] == 3


class TestErrorHandling:
    def test_invalid_budget_id_string(self, client):
        resp = client.get("/api/v1/budgets/not-a-number")
        assert resp.status_code == 422

    def test_missing_required_fields(self, client):
        resp = client.post("/api/v1/budgets", json={})
        assert resp.status_code == 422

    def test_invalid_budget_monthly_limit(self, client):
        resp = client.post("/api/v1/budgets", json={
            "name": "test", "monthly_limit": -5.0,
        })
        assert resp.status_code == 422
