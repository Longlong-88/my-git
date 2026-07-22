"""共享 pytest fixtures — 数据库、TestClient、认证头。

此处定义的 fixtures 自动对所有测试模块可用。
如需覆盖，在本地测试文件中重新定义同名 fixture 即可。
"""

from __future__ import annotations

import contextlib
import os
import tempfile
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

_AUTH_KEYS_DIR = os.path.join(tempfile.gettempdir(), "test_shared_keys")


# ═══════════════════════════════════════════════════════════════════════════════
# 自动清理 fixtures（防御性：确保每个测试都在干净状态下运行）
# ═══════════════════════════════════════════════════════════════════════════════


@pytest.fixture(autouse=True)
def _auto_clear_rate_limiter():
    """每个测试前后自动清空 rate limiter，防止测试间状态泄漏。

    这是一个防御性 fixture——即使测试模块覆盖了 client() 但忘记调用
    get_rate_limiter().clear()，此 fixture 也会确保桶被重置。
    """
    from src.core.rate_limiter import get_rate_limiter

    get_rate_limiter().clear()
    yield
    get_rate_limiter().clear()


# ═══════════════════════════════════════════════════════════════════════════════
# 数据库 fixtures
# ═══════════════════════════════════════════════════════════════════════════════


@pytest.fixture
def db():
    """临时 SQLite 数据库，自动创建+schema+清理。"""
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    db_path = tmp.name
    tmp.close()

    from src.core.database import Database, reset_db

    database = Database(db_path)
    yield database
    reset_db()
    with contextlib.suppress(OSError):
        os.unlink(db_path)


# ═══════════════════════════════════════════════════════════════════════════════
# API 客户端 fixtures
# ═══════════════════════════════════════════════════════════════════════════════


@pytest.fixture
def client():
    """FastAPI TestClient 绑定临时数据库，每次测试独立。

    自动完成：临时 DB 创建 → schema 初始化 → TestClient → 清理。
    """
    os.makedirs(_AUTH_KEYS_DIR, exist_ok=True)
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    db_path = tmp.name
    tmp.close()

    # 测试环境统一使用 dev 模式，确保 cookie 等安全机制在 HTTP 下可用
    _prev_env = os.environ.get("COST_CONTROL_ENV")
    os.environ["COST_CONTROL_ENV"] = "dev"
    _prev_db_path = os.environ.get("COST_CONTROL_DB_PATH")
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
    from src.core.settings_service import reset_settings_service
    reset_settings_service()
    from src.data.engine import reset_engine
    reset_db()
    with contextlib.suppress(Exception):
        reset_engine()
    if _prev_db_path is not None:
        os.environ["COST_CONTROL_DB_PATH"] = _prev_db_path
    else:
        os.environ.pop("COST_CONTROL_DB_PATH", None)
        # 恢复 COST_CONTROL_ENV
        if _prev_env is None:
            os.environ.pop("COST_CONTROL_ENV", None)
        else:
            os.environ["COST_CONTROL_ENV"] = _prev_env
    with contextlib.suppress(OSError):
        Path(db_path).unlink(missing_ok=True)


@pytest.fixture
def auth_headers(client):
    """注册随机用户并返回 Bearer token 的 Authorization header。"""
    s = uuid.uuid4().hex[:8]
    client.post("/api/v1/auth/register", json={
        "email": f"shared_{s}@test.com",
        "password": "TestShared123!",
        "password_confirm": "TestShared123!",
        "username": f"testuser_{s}",
    })
    resp = client.post("/api/v1/auth/login", json={
        "email": f"shared_{s}@test.com",
        "password": "TestShared123!",
    })
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
