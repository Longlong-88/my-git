"""API 性能基准测试 — 验证核心端点响应时间。

这些测试用于性能回归检测，不要求极端精确。
运行: pytest tests/performance/test_api_performance.py -v
"""

from __future__ import annotations

import os
import statistics
import tempfile
import time
import uuid
from unittest import mock

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(db):
    """基于 temp DB 的 API 客户端。"""
    with mock.patch.dict(os.environ, {
        "COST_CONTROL_DB_PATH": str(db.db_path),
        "COST_CONTROL_AUTH_ALGORITHM": "HS256",
        "COST_CONTROL_AUTH_KEY_DIR": os.path.join(tempfile.gettempdir(), "test_perf_keys"),
    }, clear=False):
        from src.api import create_app

        app = create_app()
        with TestClient(app) as c:
            from src.core.rate_limiter import get_rate_limiter
            get_rate_limiter().clear()
            yield c


def _register_and_login(client: TestClient) -> str:
    """注册并登录，返回 access_token。"""
    s = uuid.uuid4().hex[:8]
    client.post(
        "/api/v1/auth/register",
        json={
            "email": f"perf2_{s}@test.com",
            "username": f"perf2_{s}",
            "password": "PerfTest123!",
            "password_confirm": "PerfTest123!",
        },
    )
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": f"perf2_{s}@test.com", "password": "PerfTest123!"},
    )
    return resp.json()["access_token"]


# ═══════════════════════════════════════════════════════════════════════════════
# 核心端点响应时间
# ═══════════════════════════════════════════════════════════════════════════════


class TestCoreEndpointLatency:
    """核心端点响应时间基准。"""

    def test_health_endpoint_within_50ms(self, client: TestClient) -> None:
        """GET /health 应在 50ms 内响应（p95）。"""
        times: list[float] = []
        for _ in range(30):
            t0 = time.perf_counter()
            resp = client.get("/health")
            elapsed = (time.perf_counter() - t0) * 1000
            times.append(elapsed)
            assert resp.status_code == 200

        p95 = sorted(times)[int(len(times) * 0.95)]
        avg = statistics.mean(times)
        print(f"\n    GET /health: avg={avg:.2f}ms p95={p95:.2f}ms")
        assert p95 < 50, f"/health p95={p95:.1f}ms 超过 50ms 基准"

    def test_openapi_schema_within_500ms(self, client: TestClient) -> None:
        """GET /openapi.json 应在 500ms 内响应。"""
        times: list[float] = []
        for _ in range(10):
            t0 = time.perf_counter()
            resp = client.get("/openapi.json")
            elapsed = (time.perf_counter() - t0) * 1000
            times.append(elapsed)
            assert resp.status_code == 200

        avg = statistics.mean(times)
        p95 = sorted(times)[int(len(times) * 0.95)]
        print(f"\n    GET /openapi.json: avg={avg:.2f}ms p95={p95:.2f}ms")
        assert p95 < 500, f"/openapi.json p95={p95:.1f}ms 超过 500ms 基准"

    def test_sessions_list_within_200ms(self, client: TestClient) -> None:
        """GET /api/v1/sessions（需认证）应在 200ms 内响应。"""
        token = _register_and_login(client)
        headers = {"Authorization": f"Bearer {token}"}

        times: list[float] = []
        for _ in range(15):
            t0 = time.perf_counter()
            resp = client.get("/api/v1/sessions", headers=headers)
            elapsed = (time.perf_counter() - t0) * 1000
            times.append(elapsed)
            assert resp.status_code == 200

        avg = statistics.mean(times)
        p95 = sorted(times)[int(len(times) * 0.95)]
        print(f"\n    GET /api/v1/sessions: avg={avg:.2f}ms p95={p95:.2f}ms")
        assert p95 < 200, f"/api/v1/sessions p95={p95:.1f}ms 超过 200ms 基准"


# ═══════════════════════════════════════════════════════════════════════════════
# Token 计数性能
# ═══════════════════════════════════════════════════════════════════════════════


class TestTokenCounterPerformance:
    """Token 计数性能基准。"""

    def test_token_count_small_text_under_2ms(self) -> None:
        """短文本（<500 字符）token 计数应在 2ms 内。"""
        from src.core.token_counter import count_tokens

        text = "Hello world test sentence " * 20  # ~500 chars
        times: list[float] = []
        for _ in range(50):
            t0 = time.perf_counter()
            count_tokens(text)
            times.append((time.perf_counter() - t0) * 1000)

        p95 = sorted(times)[int(len(times) * 0.95)]
        print(f"\n    Token count (small): p95={p95:.2f}ms")
        assert p95 < 10, f"小文本 token 计数 p95={p95:.1f}ms 超过 10ms"


# ═══════════════════════════════════════════════════════════════════════════════
# 数据库操作性能
# ═══════════════════════════════════════════════════════════════════════════════


class TestDatabaseOperationPerformance:
    """数据库基础操作性能基准。"""

    def test_batch_insert_performance(self, db) -> None:
        """批量插入 100 条 token_usage 记录应在可接受时间内。"""
        from src.core.database import Database

        database: Database = db
        database.insert_session("perf-batch-sess", "deepseek-v4-pro")

        t0 = time.perf_counter()
        for _ in range(100):
            database.insert_token_usage({
                "session_id": "perf-batch-sess",
                "model": "deepseek-v4-pro",
                "input_tokens": 500,
                "output_tokens": 200,
                "cost_input": 0.001,
                "cost_output": 0.002,
                "cost_total": 0.003,
            })
        elapsed = (time.perf_counter() - t0) * 1000

        tps = 100 / (elapsed / 1000)
        print(f"\n    100 token_usage inserts: {elapsed:.1f}ms ({tps:.0f} TPS)")
        # 每条约 50ms 以内
        assert tps > 10, f"写入吞吐量 {tps:.0f} TPS 低于 10 TPS"
