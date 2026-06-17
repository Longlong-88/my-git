"""单元测试: Prometheus 指标模块 — 指标注册、前缀检查、Gauge/Counter 操作。"""

from __future__ import annotations

import contextlib

import pytest
from fastapi import FastAPI

from src.monitoring.prometheus import (
    METRICS_PREFIX,
    cost_control_active_users,
    cost_control_budget_alerts_total,
    cost_control_cost_rmb_total,
    cost_control_organizations_total,
    cost_control_sessions_total,
    setup_prometheus,
)


class TestMetricsRegistration:
    """自定义业务指标注册验证。"""

    def test_custom_metrics_exist(self) -> None:
        """验证 5 个自定义指标均已创建。"""
        assert cost_control_active_users is not None
        assert cost_control_sessions_total is not None
        assert cost_control_cost_rmb_total is not None
        assert cost_control_budget_alerts_total is not None
        assert cost_control_organizations_total is not None

    def test_metrics_have_correct_prefix(self) -> None:
        """验证所有自定义指标以 ``cost_control_`` 开头。"""
        metrics = [
            cost_control_active_users,
            cost_control_sessions_total,
            cost_control_cost_rmb_total,
            cost_control_budget_alerts_total,
            cost_control_organizations_total,
        ]
        for m in metrics:
            assert m._name.startswith(METRICS_PREFIX), f"{m._name} 缺少前缀"

    def test_active_users_is_gauge(self) -> None:
        """cost_control_active_users 应为 Gauge 类型。"""
        from prometheus_client import Gauge
        assert isinstance(cost_control_active_users, Gauge)

    def test_sessions_total_is_counter(self) -> None:
        """cost_control_sessions_total 应为 Counter 类型。"""
        from prometheus_client import Counter
        assert isinstance(cost_control_sessions_total, Counter)

    def test_budget_alerts_total_is_counter(self) -> None:
        """cost_control_budget_alerts_total 应为 Counter 类型。"""
        from prometheus_client import Counter
        assert isinstance(cost_control_budget_alerts_total, Counter)


class TestCounterLabels:
    """带标签的 Counter 操作验证。"""

    def test_record_session_increments_counter(self) -> None:
        """直接操作 Counter 应正确递增带标签的会话和费用。"""

        before_sessions = cost_control_sessions_total.labels(
            model="deepseek-v3", provider="deepseek",
        )._value.get()
        before_cost = cost_control_cost_rmb_total.labels(
            model="deepseek-v3", provider="deepseek",
        )._value.get()

        cost_control_sessions_total.labels(model="deepseek-v3", provider="deepseek").inc()
        cost_control_cost_rmb_total.labels(model="deepseek-v3", provider="deepseek").inc(2.5)
        cost_control_sessions_total.labels(model="deepseek-v3", provider="deepseek").inc()
        cost_control_cost_rmb_total.labels(model="deepseek-v3", provider="deepseek").inc(1.5)

        current = cost_control_sessions_total.labels(
            model="deepseek-v3", provider="deepseek",
        )._value.get()
        assert current == before_sessions + 2

        current_cost = cost_control_cost_rmb_total.labels(
            model="deepseek-v3", provider="deepseek",
        )._value.get()
        assert current_cost == before_cost + 4.0

    def test_record_session_different_labels(self) -> None:
        """不同 label 值的 Counter 应独立计数。"""
        before_gpt = cost_control_sessions_total.labels(
            model="gpt-4o", provider="openai",
        )._value.get()
        before_deep = cost_control_sessions_total.labels(
            model="deepseek-v3", provider="deepseek",
        )._value.get()

        cost_control_sessions_total.labels(model="gpt-4o", provider="openai").inc()
        cost_control_cost_rmb_total.labels(model="gpt-4o", provider="openai").inc(1.0)
        cost_control_sessions_total.labels(model="deepseek-v3", provider="deepseek").inc()
        cost_control_cost_rmb_total.labels(model="deepseek-v3", provider="deepseek").inc(2.0)

        gpt_val = cost_control_sessions_total.labels(model="gpt-4o", provider="openai")._value.get()
        deep_val = cost_control_sessions_total.labels(model="deepseek-v3", provider="deepseek")._value.get()

        assert gpt_val == before_gpt + 1
        assert deep_val == before_deep + 1

    def test_record_budget_alert_by_level(self) -> None:
        """预算告警应按 level 标签分别计数。"""
        before_w = cost_control_budget_alerts_total.labels(level="warning")._value.get()
        before_c = cost_control_budget_alerts_total.labels(level="critical")._value.get()

        cost_control_budget_alerts_total.labels(level="warning").inc()
        cost_control_budget_alerts_total.labels(level="warning").inc()
        cost_control_budget_alerts_total.labels(level="critical").inc()

        assert cost_control_budget_alerts_total.labels(level="warning")._value.get() == before_w + 2
        assert cost_control_budget_alerts_total.labels(level="critical")._value.get() == before_c + 1


class TestGaugeOperations:
    """Gauge 指标操作验证。"""

    def test_update_active_users(self) -> None:
        """cost_control_active_users Gauge 应正确设置值。"""
        cost_control_active_users.set(42)
        assert cost_control_active_users._value.get() == 42
        cost_control_active_users.set(0)
        assert cost_control_active_users._value.get() == 0

    def test_update_organizations_count(self) -> None:
        """cost_control_organizations_total Gauge 应正确设置值。"""
        cost_control_organizations_total.set(10)
        assert cost_control_organizations_total._value.get() == 10


class TestPrometheusSetup:
    """setup_prometheus 函数验证。"""

    @pytest.fixture(scope="class")
    def app_with_metrics(self) -> FastAPI:
        """创建一个已启用 Prometheus 指标的 FastAPI 应用 (class 级别单例)。

        保存并恢复 REGISTRY 状态, 避免跨测试模块的指标名冲突。
        """
        from prometheus_client import REGISTRY as _REG

        _before = set(_REG._collector_to_names.keys())

        app = FastAPI()
        settings: dict = {
            "monitoring": {
                "prometheus": {"enabled": True, "metrics_port": 9090},
            },
        }
        setup_prometheus(app, settings)

        yield app

        # 恢复 REGISTRY: 移除此 fixture 期间注册的所有 collector
        _after = set(_REG._collector_to_names.keys())
        for c in _after - _before:
            with contextlib.suppress(Exception):
                _REG.unregister(c)

    def test_setup_prometheus_enabled(self, app_with_metrics: FastAPI) -> None:
        """enabled=true 时应成功注册 /metrics 端点。"""
        routes = [r.path for r in app_with_metrics.routes]
        assert "/metrics" in routes

    def test_setup_prometheus_disabled(self) -> None:
        """enabled=false 时应跳过并返回 False。"""
        app = FastAPI()
        settings: dict = {
            "monitoring": {
                "prometheus": {"enabled": False},
            },
        }
        result = setup_prometheus(app, settings)
        assert result is False

    def test_metrics_endpoint_returns_prometheus_text(
        self, app_with_metrics: FastAPI,
    ) -> None:
        """/metrics 端点应返回 Prometheus 文本格式。"""
        from fastapi.testclient import TestClient

        client = TestClient(app_with_metrics)
        resp = client.get("/metrics")
        assert resp.status_code == 200
        assert "text/plain" in resp.headers["content-type"]

    def test_system_metrics_present(self, app_with_metrics: FastAPI) -> None:
        """/metrics 输出应包含内置系统指标 (python_*, gc_*)。"""
        from fastapi.testclient import TestClient

        client = TestClient(app_with_metrics)
        resp = client.get("/metrics")
        body = resp.text

        # 验证 Prometheus 内置 Python/GC 指标存在
        assert "python_info" in body
        assert "python_gc_collections_total" in body

    def test_custom_metrics_exposed_in_endpoint(
        self, app_with_metrics: FastAPI,
    ) -> None:
        """自定义业务指标应出现在 /metrics 输出中。"""
        from fastapi.testclient import TestClient

        # 先写入一些数据
        cost_control_active_users.set(99)
        cost_control_organizations_total.set(5)
        cost_control_sessions_total.labels(model="test-model", provider="test-provider").inc()
        cost_control_cost_rmb_total.labels(model="test-model", provider="test-provider").inc(10.0)

        client = TestClient(app_with_metrics)
        resp = client.get("/metrics")
        body = resp.text

        assert "cost_control_active_users" in body
        assert "cost_control_sessions_total" in body
        assert "cost_control_organizations_total" in body
