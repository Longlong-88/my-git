"""集成测试: 认证端点 (注册/登录/刷新/获取当前用户)。"""

from __future__ import annotations

import contextlib
import os
import tempfile

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def auth_keys_dir() -> str:
    """模块级临时密钥目录。"""
    path = os.path.join(tempfile.gettempdir(), "test_auth_keys")
    os.makedirs(path, exist_ok=True)
    return path


@pytest.fixture
def client(auth_keys_dir: str):
    """创建带临时数据库的 TestClient。"""
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    db_path = tmp.name
    tmp.close()

    os.environ["COST_CONTROL_DB_PATH"] = db_path
    os.environ["COST_CONTROL_AUTH_KEY_DIR"] = auth_keys_dir

    from src.core.database import reset_db
    reset_db()

    from src.data.base import Base

    # 确保测试表被创建
    try:

        # 重新导入以获取测试用的 engine
        import importlib

        import src.data.engine as eng_module
        importlib.reload(eng_module)
    except Exception:
        pass

    # 手动创建表
    from src.data.engine import get_session as _gs
    session = _gs()
    try:
        from src.data.base import Base
        from src.data.models import (
            RefreshTokenModel,
            TokenBlacklistModel,
            UserModel,
        )
        Base.metadata.create_all(
            session.get_bind(),
            tables=[
                UserModel.__table__,
                RefreshTokenModel.__table__,
                TokenBlacklistModel.__table__,
            ],
        )
    finally:
        session.close()

    from src.api import create_app
    app = create_app()
    with TestClient(app) as tc:
        # 每次测试前清除速率限制状态
        from src.core.rate_limiter import get_rate_limiter
        get_rate_limiter().clear()
        yield tc

    # 清理
    from src.core.database import reset_db
    from src.core.rate_limiter import get_rate_limiter
    get_rate_limiter().clear()
    from src.data.engine import reset_engine
    reset_db()
    with contextlib.suppress(Exception):
        reset_engine()

    with contextlib.suppress(OSError):
        os.unlink(db_path)


# ═══════════════════════════════════════════════════════════════════════════════
# 注册端点
# ═══════════════════════════════════════════════════════════════════════════════


class TestRegister:
    """POST /api/v1/auth/register 测试。"""

    def test_register_success(self, client: TestClient) -> None:
        """正常注册返回 201。"""
        resp = client.post("/api/v1/auth/register", json={
            "email": "test@example.com",
            "username": "testuser",
            "password": "MyPass123",
            "password_confirm": "MyPass123",
        })
        assert resp.status_code == 201, resp.text
        data = resp.json()
        assert data["email"] == "test@example.com"
        assert data["username"] == "testuser"
        assert "password" not in data
        assert "hashed_password" not in data

    def test_register_duplicate_email(self, client: TestClient) -> None:
        """重复邮箱返回 409。"""
        payload = {
            "email": "dup@example.com",
            "username": "user1",
            "password": "MyPass123",
            "password_confirm": "MyPass123",
        }
        client.post("/api/v1/auth/register", json=payload)
        payload["username"] = "user2"
        resp = client.post("/api/v1/auth/register", json=payload)
        assert resp.status_code == 409

    def test_register_duplicate_username(self, client: TestClient) -> None:
        """重复用户名返回 409。"""
        payload = {
            "email": "email1@example.com",
            "username": "sameuser",
            "password": "MyPass123",
            "password_confirm": "MyPass123",
        }
        client.post("/api/v1/auth/register", json=payload)
        payload["email"] = "email2@example.com"
        resp = client.post("/api/v1/auth/register", json=payload)
        assert resp.status_code == 409

    def test_register_password_mismatch(self, client: TestClient) -> None:
        """密码不一致返回 422。"""
        resp = client.post("/api/v1/auth/register", json={
            "email": "test@example.com",
            "username": "testuser",
            "password": "MyPass123",
            "password_confirm": "DifferentPass1",
        })
        assert resp.status_code == 422

    def test_register_weak_password(self, client: TestClient) -> None:
        """弱密码 (无数字) 返回 422。"""
        resp = client.post("/api/v1/auth/register", json={
            "email": "test@example.com",
            "username": "testuser",
            "password": "abcdefgh",
            "password_confirm": "abcdefgh",
        })
        assert resp.status_code == 422

    def test_register_short_password(self, client: TestClient) -> None:
        """过短密码返回 422。"""
        resp = client.post("/api/v1/auth/register", json={
            "email": "test@example.com",
            "username": "testuser",
            "password": "Ab1",
            "password_confirm": "Ab1",
        })
        assert resp.status_code == 422

    def test_register_invalid_email(self, client: TestClient) -> None:
        """无效邮箱格式返回 422。"""
        resp = client.post("/api/v1/auth/register", json={
            "email": "not-an-email",
            "username": "testuser",
            "password": "MyPass123",
            "password_confirm": "MyPass123",
        })
        assert resp.status_code == 422


# ═══════════════════════════════════════════════════════════════════════════════
# 登录端点
# ═══════════════════════════════════════════════════════════════════════════════


class TestLogin:
    """POST /api/v1/auth/login 测试。"""

    def _register_user(self, client: TestClient, email="login@example.com",
                       username="loginuser", password="MyPass123") -> None:
        client.post("/api/v1/auth/register", json={
            "email": email, "username": username,
            "password": password, "password_confirm": password,
        })

    def test_login_success(self, client: TestClient) -> None:
        """正常登录返回令牌对。"""
        self._register_user(client)
        resp = client.post("/api/v1/auth/login", json={
            "email": "login@example.com", "password": "MyPass123",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"
        assert data["expires_in"] > 0

    def test_login_with_username(self, client: TestClient) -> None:
        """使用用户名登录。"""
        self._register_user(client)
        resp = client.post("/api/v1/auth/login", json={
            "email": "loginuser", "password": "MyPass123",
        })
        assert resp.status_code == 200

    def test_login_wrong_password(self, client: TestClient) -> None:
        """错误密码返回 401。"""
        self._register_user(client)
        resp = client.post("/api/v1/auth/login", json={
            "email": "login@example.com", "password": "WrongPass1",
        })
        assert resp.status_code == 401

    def test_login_nonexistent_user(self, client: TestClient) -> None:
        """不存在的用户返回 401。"""
        resp = client.post("/api/v1/auth/login", json={
            "email": "nobody@example.com", "password": "MyPass123",
        })
        assert resp.status_code == 401

    def test_login_empty_password(self, client: TestClient) -> None:
        """空密码返回 422。"""
        resp = client.post("/api/v1/auth/login", json={
            "email": "test@example.com", "password": "",
        })
        assert resp.status_code == 422


# ═══════════════════════════════════════════════════════════════════════════════
# 获取当前用户
# ═══════════════════════════════════════════════════════════════════════════════


class TestMe:
    """GET /api/v1/auth/me 测试。"""

    def test_me_with_valid_token(self, client: TestClient) -> None:
        """有效令牌返回用户信息。"""
        client.post("/api/v1/auth/register", json={
            "email": "metest@example.com", "username": "metest",
            "password": "MyPass123", "password_confirm": "MyPass123",
        })
        login_resp = client.post("/api/v1/auth/login", json={
            "email": "metest@example.com", "password": "MyPass123",
        })
        token = login_resp.json()["access_token"]

        resp = client.get("/api/v1/auth/me", headers={
            "Authorization": f"Bearer {token}",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["email"] == "metest@example.com"
        assert data["username"] == "metest"

    def test_me_without_token(self, client: TestClient) -> None:
        """无令牌返回 422 (Header 缺失)。"""
        resp = client.get("/api/v1/auth/me")
        assert resp.status_code in (401, 422)

    def test_me_with_invalid_token(self, client: TestClient) -> None:
        """无效令牌返回 401。"""
        resp = client.get("/api/v1/auth/me", headers={
            "Authorization": "Bearer invalid.token.here",
        })
        assert resp.status_code == 401

    def test_me_with_malformed_header(self, client: TestClient) -> None:
        """错误的 Authorization header 格式返回 401。"""
        resp = client.get("/api/v1/auth/me", headers={
            "Authorization": "NotBearer token",
        })
        assert resp.status_code == 401


# ═══════════════════════════════════════════════════════════════════════════════
# 刷新令牌
# ═══════════════════════════════════════════════════════════════════════════════


class TestRefresh:
    """POST /api/v1/auth/refresh 测试。"""

    def test_refresh_success(self, client: TestClient) -> None:
        """正常刷新返回新令牌对。"""
        client.post("/api/v1/auth/register", json={
            "email": "refresh@example.com", "username": "refreshuser",
            "password": "MyPass123", "password_confirm": "MyPass123",
        })
        login_resp = client.post("/api/v1/auth/login", json={
            "email": "refresh@example.com", "password": "MyPass123",
        })
        refresh_token = login_resp.json()["refresh_token"]

        resp = client.post("/api/v1/auth/refresh", json={
            "refresh_token": refresh_token,
        })
        assert resp.status_code == 200
        data = resp.json()
        assert "access_token" in data
        assert "refresh_token" in data
        # 新 refresh token 不同于旧 token (令牌轮换)
        assert data["refresh_token"] != refresh_token

    def test_refresh_with_invalid_token(self, client: TestClient) -> None:
        """无效 Refresh Token 返回 401。"""
        resp = client.post("/api/v1/auth/refresh", json={
            "refresh_token": "invalid.token.here",
        })
        assert resp.status_code == 401

    def test_refresh_twice_same_token_fails(self, client: TestClient) -> None:
        """同一个 Refresh Token 不能用两次 (令牌轮换后旧令牌被吊销)。"""
        client.post("/api/v1/auth/register", json={
            "email": "double@example.com", "username": "doubleuser",
            "password": "MyPass123", "password_confirm": "MyPass123",
        })
        login_resp = client.post("/api/v1/auth/login", json={
            "email": "double@example.com", "password": "MyPass123",
        })
        rt = login_resp.json()["refresh_token"]

        # 第一次刷新
        resp1 = client.post("/api/v1/auth/refresh", json={"refresh_token": rt})
        assert resp1.status_code == 200

        # 第二次用同一个 token
        resp2 = client.post("/api/v1/auth/refresh", json={"refresh_token": rt})
        assert resp2.status_code == 401
