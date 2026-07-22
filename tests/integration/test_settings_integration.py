"""Integration tests for the Settings management REST API endpoints.

Uses FastAPI TestClient with a temporary database to verify the settings
router is registered and responds correctly.
"""

from __future__ import annotations

import contextlib
import os
import tempfile
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

_AUTH_KEYS_DIR = os.path.join(tempfile.gettempdir(), "test_settings_keys")


@pytest.fixture
def client():
    """Create a FastAPI TestClient with an isolated temp DB."""
    os.makedirs(_AUTH_KEYS_DIR, exist_ok=True)
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    db_path = tmp.name
    tmp.close()

    _prev_db_path = os.environ.get("COST_CONTROL_DB_PATH")
    _prev_env = os.environ.get("COST_CONTROL_ENV")
    _prev_key_dir = os.environ.get("COST_CONTROL_AUTH_KEY_DIR")
    os.environ["COST_CONTROL_DB_PATH"] = db_path
    os.environ["COST_CONTROL_ENV"] = "dev"
    os.environ["COST_CONTROL_AUTH_KEY_DIR"] = _AUTH_KEYS_DIR

    from src.core.database import reset_db
    reset_db()

    from src.api import create_app
    app = create_app()
    with TestClient(app) as tc:
        from src.core.rate_limiter import get_rate_limiter
        get_rate_limiter().clear()
        yield tc
    from src.core.rate_limiter import get_rate_limiter
    get_rate_limiter().clear()

    reset_db()
    if _prev_db_path is not None:
        os.environ["COST_CONTROL_DB_PATH"] = _prev_db_path
    else:
        os.environ.pop("COST_CONTROL_DB_PATH", None)
    if _prev_env is not None:
        os.environ["COST_CONTROL_ENV"] = _prev_env
    else:
        os.environ.pop("COST_CONTROL_ENV", None)
    if _prev_key_dir is not None:
        os.environ["COST_CONTROL_AUTH_KEY_DIR"] = _prev_key_dir
    else:
        os.environ.pop("COST_CONTROL_AUTH_KEY_DIR", None)
    with contextlib.suppress(PermissionError, OSError):
        Path(db_path).unlink(missing_ok=True)


@pytest.fixture
def auth_headers(client):
    """注册随机用户并返回 Bearer token 的 Authorization header。"""
    s = uuid.uuid4().hex[:8]
    client.post("/api/v1/auth/register", json={
        "email": f"settings_{s}@test.com",
        "password": "TestShared123!",
        "password_confirm": "TestShared123!",
        "username": f"testuser_{s}",
    })
    resp = client.post("/api/v1/auth/login", json={
        "email": f"settings_{s}@test.com",
        "password": "TestShared123!",
    })
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def admin_auth_headers(client):
    """注册用户并通过数据库提升为超级用户，返回 admin Bearer token header。"""
    from src.data.engine import get_session
    from src.data.models.user import UserModel

    s = uuid.uuid4().hex[:8]
    client.post("/api/v1/auth/register", json={
        "email": f"admin_{s}@test.com",
        "password": "AdminPass123!",
        "password_confirm": "AdminPass123!",
        "username": f"adminuser_{s}",
    })
    session = get_session()
    user = session.query(UserModel).filter(UserModel.email == f"admin_{s}@test.com").first()
    user.is_superuser = True
    session.commit()
    session.close()

    resp = client.post("/api/v1/auth/login", json={
        "email": f"admin_{s}@test.com",
        "password": "AdminPass123!",
    })
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


class TestSettingsGetEndpoints:

    def test_get_full_config_returns_200(self, client):
        resp = client.get("/api/v1/settings")
        assert resp.status_code == 200
        data = resp.json()
        assert data["env"] == "dev"
        assert "config" in data
        assert "config_hash" in data
        assert "loaded_at" in data

    def test_get_full_config_masks_secrets(self, client):
        resp = client.get("/api/v1/settings")
        data = resp.json()
        # All values in the config should be plain (no !enc: prefix exposed)
        config = data["config"]
        for section in config.values():
            if isinstance(section, dict):
                for val in section.values():
                    if isinstance(val, str):
                        assert not val.startswith("!enc:")

    def test_get_config_section(self, client):
        resp = client.get("/api/v1/settings/database")
        assert resp.status_code == 200
        data = resp.json()
        assert data["section"] == "database"
        assert "data" in data
        assert "path" in data["data"]

    def test_get_nonexistent_section_returns_empty(self, client):
        resp = client.get("/api/v1/settings/nonexistent_xyz")
        assert resp.status_code == 200
        data = resp.json()
        assert data["section"] == "nonexistent_xyz"
        assert data["data"] == {}


class TestSettingsReloadEndpoint:

    def test_reload_returns_200(self, client):
        resp = client.post("/api/v1/settings/reload")
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert "config_hash" in data


class TestSettingsHistoryEndpoint:

    def test_history_returns_200(self, client):
        # First save a version
        client.post("/api/v1/settings/save-version?comment=integration-test")
        resp = client.get("/api/v1/settings/history?limit=5")
        assert resp.status_code == 200
        data = resp.json()
        assert "versions" in data
        assert "total" in data
        assert data["total"] >= 1


class TestSettingsRollbackEndpoint:

    def test_rollback_without_confirm_returns_success_false(self, client, admin_auth_headers):
        resp = client.post("/api/v1/settings/rollback/1", json={"confirm": False}, headers=admin_auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is False
        assert "confirm" in data["message"].lower()

    def test_rollback_nonexistent_version(self, client, admin_auth_headers):
        resp = client.post("/api/v1/settings/rollback/99999", json={"confirm": True}, headers=admin_auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is False
