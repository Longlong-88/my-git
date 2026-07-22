"""安全测试共享 fixtures — 提供安全测试客户端、认证工具、攻击 payload 库。"""

from __future__ import annotations

import contextlib
import os
import tempfile
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import jwt
import pytest
from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient

# 共享的临时认证密钥目录
_AUTH_KEYS_DIR = os.path.join(tempfile.gettempdir(), "test_security_keys")


# ═══════════════════════════════════════════════════════════════════════════════
# 数据库 / API 客户端 fixtures
# ═══════════════════════════════════════════════════════════════════════════════


@pytest.fixture
def security_client():
    """专门的安全测试客户端 — 独立临时数据库，与其他测试隔离。

    与 tests/conftest.py 的 client fixture 相同逻辑，
    但使用独立的 DB 路径和密钥目录，避免并发冲突。
    """
    os.makedirs(_AUTH_KEYS_DIR, exist_ok=True)
    tmp = tempfile.NamedTemporaryFile(suffix="_sec.db", delete=False)
    db_path = tmp.name
    tmp.close()

    prev_db = os.environ.get("COST_CONTROL_DB_PATH")
    os.environ["COST_CONTROL_DB_PATH"] = db_path
    os.environ["COST_CONTROL_AUTH_KEY_DIR"] = _AUTH_KEYS_DIR

    from src.core.database import reset_db

    reset_db()

    from src.data.engine import get_session

    session = get_session()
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
    if prev_db is not None:
        os.environ["COST_CONTROL_DB_PATH"] = prev_db
    else:
        os.environ.pop("COST_CONTROL_DB_PATH", None)
    with contextlib.suppress(OSError):
        Path(db_path).unlink(missing_ok=True)


@pytest.fixture
async def security_async_client():
    """异步安全测试客户端 (httpx.AsyncClient + ASGITransport)。

    用于需要异步请求的测试场景 (并发速率限制测试等)。
    """
    os.makedirs(_AUTH_KEYS_DIR, exist_ok=True)
    tmp = tempfile.NamedTemporaryFile(suffix="_sec_async.db", delete=False)
    db_path = tmp.name
    tmp.close()

    prev_db = os.environ.get("COST_CONTROL_DB_PATH")
    os.environ["COST_CONTROL_DB_PATH"] = db_path
    os.environ["COST_CONTROL_AUTH_KEY_DIR"] = _AUTH_KEYS_DIR

    from src.core.database import reset_db

    reset_db()

    from src.data.engine import get_session

    session = get_session()
    try:
        from src.data.base import Base

        Base.metadata.create_all(session.get_bind())
    finally:
        session.close()

    from src.api import create_app
    from src.core.rate_limiter import get_rate_limiter

    app = create_app()
    get_rate_limiter().clear()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    from src.core.rate_limiter import get_rate_limiter

    get_rate_limiter().clear()
    from src.core.cache import reset_cache_manager

    reset_cache_manager()
    from src.data.engine import reset_engine

    reset_db()
    with contextlib.suppress(Exception):
        reset_engine()
    if prev_db is not None:
        os.environ["COST_CONTROL_DB_PATH"] = prev_db
    else:
        os.environ.pop("COST_CONTROL_DB_PATH", None)
    with contextlib.suppress(OSError):
        Path(db_path).unlink(missing_ok=True)


# ═══════════════════════════════════════════════════════════════════════════════
# 认证辅助 fixtures
# ═══════════════════════════════════════════════════════════════════════════════


@pytest.fixture
def auth_headers(security_client):
    """注册普通用户并返回 Bearer token header。"""
    s = uuid.uuid4().hex[:8]
    resp = security_client.post(
        "/api/v1/auth/register",
        json={
            "email": f"secuser_{s}@test.com",
            "password": "SecurePass123!",
            "password_confirm": "SecurePass123!",
            "username": f"secuser_{s}",
        },
    )
    assert resp.status_code == 201, f"注册失败: {resp.json()}"
    resp = security_client.post(
        "/api/v1/auth/login",
        json={
            "email": f"secuser_{s}@test.com",
            "password": "SecurePass123!",
        },
    )
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def normal_user_token(security_client):
    """注册普通用户并返回 access_token 字符串。"""
    s = uuid.uuid4().hex[:8]
    security_client.post(
        "/api/v1/auth/register",
        json={
            "email": f"normal_{s}@test.com",
            "password": "NormalPass123!",
            "password_confirm": "NormalPass123!",
            "username": f"normaluser_{s}",
        },
    )
    resp = security_client.post(
        "/api/v1/auth/login",
        json={
            "email": f"normal_{s}@test.com",
            "password": "NormalPass123!",
        },
    )
    return resp.json()["access_token"]


@pytest.fixture
def superuser_token(security_client):
    """注册超级管理员用户并返回 access_token 字符串。

    直接通过数据库设置 is_superuser 标志（绕过 API 限制）。
    """
    from src.data.engine import get_session

    s = uuid.uuid4().hex[:8]
    security_client.post(
        "/api/v1/auth/register",
        json={
            "email": f"admin_{s}@test.com",
            "password": "AdminPass123!",
            "password_confirm": "AdminPass123!",
            "username": f"adminuser_{s}",
        },
    )
    # 通过数据库提升为超级用户
    session = get_session()
    from src.data.models.user import UserModel

    user = (
        session.query(UserModel)
        .filter(UserModel.email == f"admin_{s}@test.com")
        .first()
    )
    user.is_superuser = True
    session.commit()
    session.close()

    resp = security_client.post(
        "/api/v1/auth/login",
        json={
            "email": f"admin_{s}@test.com",
            "password": "AdminPass123!",
        },
    )
    return resp.json()["access_token"]


# ═══════════════════════════════════════════════════════════════════════════════
# 攻击 Payload 库
# ═══════════════════════════════════════════════════════════════════════════════


SQL_INJECTION_PAYLOADS = [
    # 经典注入
    "' OR '1'='1",
    "' OR 1=1 --",
    "\" OR \"1\"=\"1",
    # Union-based
    "' UNION SELECT NULL--",
    "' UNION SELECT NULL,NULL,NULL--",
    # Boolean-based blind
    "' AND '1'='1",
    "' AND '1'='2",
    # Time-based blind (SQLite)
    "' OR (SELECT 1 FROM sqlite_master WHERE 1=1 AND randomblob(100000000));--",
    # 堆叠查询
    "'; DROP TABLE users; --",
    "'; DELETE FROM sessions; --",
    # 注释变种
    "admin'--",
    "admin'#",
    "1 OR 1=1",
    # 格式化字符串注入
    "'; SELECT * FROM users WHERE '%'='",
    # 编码绕过
    "%27%20OR%20%271%27%3D%271",
    "\\' OR \\'1\\'=\\'1",
]

XSS_PAYLOADS = [
    # 标准 script 标签
    "<script>alert(1)</script>",
    "<script>alert('XSS')</script>",
    # 事件处理器
    "<img src=x onerror=alert(1)>",
    "<body onload=alert(1)>",
    "<svg onload=alert(1)>",
    # 编码绕过
    "javascript:alert(1)",
    "&#x3C;script&#x3E;alert(1)&#x3C;/script&#x3E;",
    # IMG 变种
    "<IMG SRC=\"javascript:alert('XSS');\">",
    "<IMG SRC=javascript:alert('XSS')>",
    # Iframe
    "<iframe src=\"javascript:alert(1)\">",
    # DATA URI
    "<a href=\"data:text/html;base64,PHNjcmlwdD5hbGVydCgxKTwvc2NyaXB0Pg==\">click</a>",
    # 事件处理器变种
    "<div onmouseover=\"alert(1)\">hover me</div>",
    "<input onfocus=alert(1) autofocus>",
]

PATH_TRAVERSAL_PAYLOADS = [
    "../../../etc/passwd",
    "..\\..\\..\\windows\\system32",
    "/etc/passwd",
    "C:\\Windows\\System32\\config\\SAM",
    "....//....//....//etc/passwd",
    "%2e%2e%2f%2e%2e%2f%2e%2e%2fetc/passwd",
    "..;/..;/..;/etc/passwd",
]

# ═══════════════════════════════════════════════════════════════════════════════
# 工具函数
# ═══════════════════════════════════════════════════════════════════════════════


def forge_token(user_id: int = 99999, secret: str = "wrong-secret-key") -> str:
    """使用错误密钥生成伪造的 JWT Token (用于测试伪造 Token 检测)。"""
    payload = {
        "sub": str(user_id),
        "jti": str(uuid.uuid4()),
        "iat": datetime.now(UTC),
        "exp": datetime.now(UTC) + timedelta(hours=1),
        "type": "access",
    }
    # 使用 HS256 + 错误密钥 (正常系统使用 RS256)
    return jwt.encode(payload, secret, algorithm="HS256", headers={"kid": "fake-kid"})


def create_expired_token(security_client) -> str:
    """创建一个已过期的 JWT Token (用于测试过期 Token 检测)。

    需要先获取正常 Token 来提取密钥信息。实际上我们通过 JWT Handler
    直接签名一个过期 Token。
    """
    from src.core.security import get_jwt_handler

    handler = get_jwt_handler()
    # 临时修改过期时间为负数
    original_expire = handler._access_expire
    handler._access_expire = -1  # 立即过期
    token = handler.create_access_token(user_id=1)
    handler._access_expire = original_expire
    return token


def assert_cors_headers_present(response, expected_origin: str | None = None) -> None:
    """验证响应包含正确的 CORS 头。"""
    if expected_origin:
        assert response.headers.get("access-control-allow-origin") == expected_origin


def assert_cors_headers_absent(response) -> None:
    """验证响应不含 CORS 头 (不允许的 Origin 不返回 CORS 头)。"""
    assert "access-control-allow-origin" not in response.headers


def assert_security_headers_present(response) -> None:
    """验证响应包含 OWASP 推荐的安全 Header。"""
    headers = response.headers
    assert "x-content-type-options" in headers
    assert headers["x-content-type-options"] == "nosniff"
    assert "x-frame-options" in headers
    assert headers["x-frame-options"] == "DENY"
    assert "x-xss-protection" in headers
    assert headers["x-xss-protection"] == "0"
    assert "referrer-policy" in headers
    assert "content-security-policy" in headers
