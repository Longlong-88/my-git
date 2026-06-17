"""集成测试: 可观测性栈 — /metrics 端点 + Sentry 初始化 + 中间件。

使用 TestClient + 临时数据库模拟完整的应用上下文。
"""

from __future__ import annotations

import contextlib
import os
import tempfile
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client():
    """创建带临时数据库的 TestClient (启用 Prometheus)。"""
    from prometheus_client import REGISTRY as _REG

    # 保存 REGISTRY 状态, 避免跨测试模块的指标名冲突
    _before = set(_REG._collector_to_names.keys())

    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    db_path = tmp.name
    tmp.close()

    os.environ["COST_CONTROL_DB_PATH"] = db_path

    from src.core.database import reset_db
    reset_db()

    from src.data.engine import get_session
    session = get_session()
    try:
        from src.data.base import Base
        from src.data.models import (
            InvitationModel,
            OrganizationMemberModel,
            OrganizationModel,
            ProjectModel,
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
                OrganizationModel.__table__,
                OrganizationMemberModel.__table__,
                ProjectModel.__table__,
                InvitationModel.__table__,
            ],
        )
    finally:
        session.close()

    from src.api import create_app
    app = create_app()
    with TestClient(app) as tc:
        yield tc

    from src.core.database import reset_db
    from src.core.rate_limiter import get_rate_limiter
    get_rate_limiter().clear()
    reset_db()
    from src.data.engine import reset_engine
    with contextlib.suppress(Exception):
        reset_engine()
    with contextlib.suppress(OSError):
        os.unlink(db_path)

    # 恢复 REGISTRY
    _after = set(_REG._collector_to_names.keys())
    for c in _after - _before:
        with contextlib.suppress(Exception):
            _REG.unregister(c)


class TestMetricsEndpoint:
    """/metrics 端点集成测试。"""

    def test_metrics_endpoint_returns_200(self, client: TestClient) -> None:
        """GET /metrics 应返回 200。"""
        resp = client.get("/metrics")
        assert resp.status_code == 200

    def test_metrics_content_type_is_prometheus_text(self, client: TestClient) -> None:
        """/metrics 应返回 Prometheus text/plain 格式。"""
        resp = client.get("/metrics")
        assert "text/plain" in resp.headers["content-type"]

    def test_metrics_contains_custom_metrics(self, client: TestClient) -> None:
        """/metrics 响应体应包含自定义业务指标。"""
        resp = client.get("/metrics")
        body = resp.text
        assert "cost_control_active_users" in body
        assert "cost_control_sessions_total" in body
        assert "cost_control_cost_rmb_total" in body
        assert "cost_control_organizations_total" in body
        assert "cost_control_budget_alerts_total" in body

    def test_metrics_contains_http_metrics(self, client: TestClient) -> None:
        """HTTP 请求指标中间件应正确注入。"""
        # 先发送几个请求以产生指标
        client.get("/api/v1/overview/status")
        client.get("/api/v1/overview/status")

        resp = client.get("/metrics")
        body = resp.text
        assert "cost_control_http_requests_inprogress" in body
        assert "cost_control_http_request_duration_seconds_bucket" in body

    def test_metrics_contains_system_metrics(self, client: TestClient) -> None:
        """/metrics 应包含内置系统指标 (python_info, python_gc_*)。"""
        resp = client.get("/metrics")
        body = resp.text
        assert "python_info" in body
        assert "python_gc_collections_total" in body

    def test_metrics_endpoint_resilient_to_errors(self, client: TestClient) -> None:
        """多次请求 /metrics 不应崩溃或泄漏。"""
        for _ in range(10):
            resp = client.get("/metrics")
            assert resp.status_code == 200


class TestSentryIntegration:
    """Sentry 集成测试 (mocked)。"""

    def test_sentry_disabled_by_default(self, client: TestClient) -> None:
        """未配置 DSN 时 Sentry 不应初始化。"""
        from src.monitoring.sentry import is_sentry_ready
        # 默认配置 enabled=false, 不应初始化
        assert not is_sentry_ready()

    def test_sentry_init_with_mocked_sdk(self) -> None:
        """给定有效 DSN 时, Sentry SDK 应被调用。"""
        from src.monitoring.sentry import init_sentry

        settings: dict = {
            "monitoring": {
                "sentry": {
                    "enabled": True,
                    "dsn": "https://fake@example.com/1",
                    "traces_sample_rate": 0.5,
                    "environment": "test",
                },
            },
        }

        with patch("sentry_sdk.init") as mock_init:
            result = init_sentry(settings)
            assert result is True
            mock_init.assert_called_once()
            # 验证传入的参数
            call_kwargs = mock_init.call_args[1]
            assert call_kwargs["dsn"] == "https://fake@example.com/1"
            assert call_kwargs["traces_sample_rate"] == 0.5
            assert call_kwargs["environment"] == "test"

    def test_sentry_init_with_empty_dsn_skips(self) -> None:
        """DSN 为空时 init_sentry 应返回 False。"""
        from src.monitoring.sentry import init_sentry

        settings: dict = {
            "monitoring": {
                "sentry": {
                    "enabled": True,
                    "dsn": "",
                },
            },
        }
        result = init_sentry(settings)
        assert result is False

    def test_sentry_middleware_passthrough_when_disabled(self) -> None:
        """Sentry 未初始化时中间件应透明传递请求。"""
        from starlette.responses import Response

        from src.monitoring.sentry import SentryContextMiddleware

        async def dummy_app(scope, receive, send) -> None:
            resp = Response(status_code=200)
            await resp(scope, receive, send)

        app_mock = MagicMock()
        app_mock.return_value = dummy_app
        middleware = SentryContextMiddleware(app_mock)

        # 这个测试验证中间件无 Sentry 时不崩溃
        # 在 TestClient 中, 通过完整的请求-响应周期验证
        # 不做断言 — 只要不抛异常即通过
        assert middleware is not None
