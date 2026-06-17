"""API Contract 测试 — OpenAPI schema + 公共端点 + 错误处理规范。

注: Auth 流程 contract 测试见 test_auth.py (已完整覆盖 19 个测试)。
    分页/端点 contract 测试见 test_phase8.py (已覆盖 sessions/projects/budgets)。
"""

from __future__ import annotations

import contextlib
import os
import tempfile

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def auth_keys_dir() -> str:
    path = os.path.join(tempfile.gettempdir(), "test_contract_keys_final")
    os.makedirs(path, exist_ok=True)
    return path


@pytest.fixture
def client(auth_keys_dir: str):
    """每次测试创建独立 client (function scope), 匹配 test_auth.py 模式。"""
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    db_path = tmp.name
    tmp.close()

    os.environ["COST_CONTROL_DB_PATH"] = db_path
    os.environ["COST_CONTROL_AUTH_KEY_DIR"] = auth_keys_dir

    from src.core.database import reset_db

    reset_db()

    import src.data.models  # noqa: F401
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

    from src.core.database import reset_db
    from src.core.rate_limiter import get_rate_limiter
    get_rate_limiter().clear()
    from src.data.engine import reset_engine

    reset_db()
    with contextlib.suppress(Exception):
        reset_engine()
    with contextlib.suppress(OSError):
        os.unlink(db_path)


# ── OpenAPI Schema ───────────────────────────────────────────────────────────


class TestOpenAPISchema:
    def test_openapi_json_accessible(self, client: TestClient):
        resp = client.get("/openapi.json")
        assert resp.status_code == 200
        schema = resp.json()
        assert "paths" in schema
        assert "info" in schema
        assert schema["info"]["title"] == "AI Cost Control Expert API"

    def test_all_paths_use_v1_prefix(self, client: TestClient):
        schema = client.get("/openapi.json").json()
        for path in schema["paths"]:
            is_system = path in ("/health", "/openapi.json", "/docs", "/redoc", "/metrics")
            assert path.startswith("/api/v1/") or is_system, \
                f"路径 {path} 未使用 /api/v1/ 前缀"

    def test_api_version(self, client: TestClient):
        schema = client.get("/openapi.json").json()
        assert schema["info"]["version"] == "1.0.0"

    def test_swagger_ui_accessible(self, client: TestClient):
        assert client.get("/docs").status_code == 200

    def test_swagger_css(self, client: TestClient):
        resp = client.get("/api/v1/theme/swagger.css")
        assert resp.status_code == 200


# ── Auth 基本流程 (简版, 完整测试见 test_auth.py) ────────────────────────────


class TestAuthContract:
    def test_register_returns_201(self, client: TestClient):
        import uuid
        s = uuid.uuid4().hex[:8]
        resp = client.post(
            "/api/v1/auth/register",
            json={
                "email": f"ac_{s}@test.com",
                "username": f"ac_{s}",
                "password": "TestPass123!",
                "password_confirm": "TestPass123!",
            },
        )
        assert resp.status_code == 201

    def test_login_returns_token_structure(self, client: TestClient):
        import uuid
        s = uuid.uuid4().hex[:8]
        client.post(
            "/api/v1/auth/register",
            json={
                "email": f"ac2_{s}@test.com",
                "username": f"ac2_{s}",
                "password": "TestPass123!",
                "password_confirm": "TestPass123!",
            },
        )
        resp = client.post(
            "/api/v1/auth/login",
            json={"email": f"ac2_{s}", "password": "TestPass123!"},
        )
        assert resp.status_code == 200
        body = resp.json()
        for key in ("access_token", "refresh_token", "token_type", "expires_in"):
            assert key in body, f"Token 响应缺少 {key}"

    def test_register_missing_fields_returns_422(self, client: TestClient):
        resp = client.post("/api/v1/auth/register", json={})
        assert resp.status_code == 422

    def test_login_missing_fields_returns_422(self, client: TestClient):
        resp = client.post("/api/v1/auth/login", json={})
        assert resp.status_code == 422


# ── 公共端点 ─────────────────────────────────────────────────────────────────


class TestPublicEndpoints:
    def test_health_returns_200(self, client: TestClient):
        assert client.get("/health").status_code == 200

    def test_health_has_status_field(self, client: TestClient):
        assert "status" in client.get("/health").json()


# ── 错误处理 ─────────────────────────────────────────────────────────────────


class TestErrorHandling:
    def test_404_unknown_endpoint(self, client: TestClient):
        assert client.get("/api/v1/xyz-nonexistent").status_code == 404

    def test_405_method_not_allowed(self, client: TestClient):
        assert client.get("/api/v1/auth/login").status_code == 405

    def test_422_validation_error_has_detail(self, client: TestClient):
        resp = client.post("/api/v1/auth/login", json={})
        assert resp.status_code == 422
        assert "detail" in resp.json()


# ── 需认证端点 (Auth-Protected Endpoints) ─────────────────────────────────────


def _register_and_login(client: TestClient) -> str:
    """Helper: 注册一个新用户并登录，返回 access_token。"""
    import uuid
    s = uuid.uuid4().hex[:8]
    client.post(
        "/api/v1/auth/register",
        json={
            "email": f"ac_{s}@test.com",
            "username": f"ac_{s}",
            "password": "TestPass123!",
            "password_confirm": "TestPass123!",
        },
    )
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": f"ac_{s}@test.com", "password": "TestPass123!"},
    )
    return login_resp.json()["access_token"]


class TestAuthProtectedSessions:
    """验证 /api/v1/sessions 端点需要认证。"""

    def test_sessions_without_auth_returns_401_or_422(self, client: TestClient):
        resp = client.get("/api/v1/sessions")
        assert resp.status_code in (401, 422)

    def test_sessions_with_valid_auth_returns_200(self, client: TestClient):
        token = _register_and_login(client)
        resp = client.get("/api/v1/sessions", headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 200
        body = resp.json()
        assert "items" in body
        assert "total" in body

    def test_sessions_with_invalid_token_returns_401(self, client: TestClient):
        resp = client.get("/api/v1/sessions", headers={"Authorization": "Bearer bad.token.here"})
        assert resp.status_code == 401

    def test_session_detail_without_auth_returns_401_or_422(self, client: TestClient):
        resp = client.get("/api/v1/sessions/some-uuid")
        assert resp.status_code in (401, 422)


class TestAuthProtectedOverview:
    """验证 /api/v1/overview 端点需要认证。"""

    def test_overview_without_auth_returns_401_or_422(self, client: TestClient):
        resp = client.get("/api/v1/overview")
        assert resp.status_code in (401, 422)

    def test_overview_with_valid_auth_returns_200(self, client: TestClient):
        token = _register_and_login(client)
        resp = client.get("/api/v1/overview", headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 200
        body = resp.json()
        assert "total_cost_rmb" in body
        assert "total_sessions" in body

    def test_overview_with_invalid_token_returns_401(self, client: TestClient):
        resp = client.get("/api/v1/overview", headers={"Authorization": "Bearer bad.token.here"})
        assert resp.status_code == 401

    def test_daily_trends_without_auth_returns_401_or_422(self, client: TestClient):
        resp = client.get("/api/v1/trends/daily")
        assert resp.status_code in (401, 422)

    def test_daily_trends_with_valid_auth_returns_200(self, client: TestClient):
        token = _register_and_login(client)
        resp = client.get("/api/v1/trends/daily", headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 200
