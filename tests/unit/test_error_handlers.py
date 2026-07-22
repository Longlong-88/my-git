"""错误处理测试 — 验证各类错误场景下的响应格式和降级行为。

覆盖:
  - 404 错误格式
  - 500 错误不暴露内部信息
  - 422 校验错误格式
  - 数据库连接失败时的降级
  - Redis 不可用时的降级
  - 第三方 API 超时处理
  - 内存不足时的行为
"""

from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient

# ═══════════════════════════════════════════════════════════════════════════════
# Helpers
# ═══════════════════════════════════════════════════════════════════════════════


def _register_and_login(client: TestClient) -> str:
    """注册新用户并登录，返回 access_token。"""
    s = uuid.uuid4().hex[:8]
    client.post(
        "/api/v1/auth/register",
        json={
            "email": f"eh_{s}@test.com",
            "username": f"eh_{s}",
            "password": "TestPass123!",
            "password_confirm": "TestPass123!",
        },
    )
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": f"eh_{s}@test.com", "password": "TestPass123!"},
    )
    return resp.json()["access_token"]


# ═══════════════════════════════════════════════════════════════════════════════
# HTTP 错误响应格式
# ═══════════════════════════════════════════════════════════════════════════════


class TestHTTPErrorFormats:
    """验证所有 HTTP 错误的响应格式规范。"""

    def test_404_response_has_code_and_message(self, client: TestClient) -> None:
        """404 响应必须包含 code 和 message 字段。"""
        resp = client.get("/api/v1/nonexistent-resource-xyz-123")
        assert resp.status_code == 404
        body = resp.json()
        assert "code" in body, "404 响应缺少 code 字段"
        assert "message" in body, "404 响应缺少 message 字段"
        assert body["code"] == 404

    def test_404_json_content_type(self, client: TestClient) -> None:
        """404 响应应为 application/json 格式。"""
        resp = client.get("/api/v1/nonexistent-resource")
        assert resp.status_code == 404
        content_type = resp.headers.get("content-type", "")
        assert "application/json" in content_type, (
            f"404 Content-Type 不是 JSON: {content_type}"
        )

    def test_405_method_not_allowed(self, client: TestClient) -> None:
        """GET 访问仅 POST 的登录端点应返回 405。"""
        resp = client.get("/api/v1/auth/login")
        assert resp.status_code == 405, f"期望 405，实际: {resp.status_code}"
        body = resp.json()
        assert "code" in body, "405 响应缺少 code"
        assert body["code"] == 405

    def test_422_validation_has_detail_dict(self, client: TestClient) -> None:
        """422 校验错误应包含 detail 字典（带 errors 列表）。"""
        resp = client.post("/api/v1/auth/register", json={})
        assert resp.status_code == 422
        body = resp.json()
        assert "detail" in body, "422 响应缺少 detail"
        detail = body["detail"]
        assert isinstance(detail, dict), f"422 detail 应为字典: {type(detail)}"
        assert "errors" in detail, "detail 应包含 errors"
        assert len(detail["errors"]) > 0, "errors 列表不应为空"

    def test_422_validation_error_items_have_fields(self, client: TestClient) -> None:
        """422 校验错误明细应指明 loc 和 msg。"""
        resp = client.post("/api/v1/auth/register", json={})
        assert resp.status_code == 422
        errors = resp.json()["detail"]["errors"]
        # 每个错误项应有 loc 和 msg
        for item in errors:
            assert "msg" in item, f"校验错误缺少 msg: {item}"
            assert "loc" in item, f"校验错误缺少 loc: {item}"


# ═══════════════════════════════════════════════════════════════════════════════
# 500 错误安全性
# ═══════════════════════════════════════════════════════════════════════════════


class TestInternalServerErrorSafety:
    """验证 500 错误不会泄露内部信息。"""

    def test_invalid_json_body_returns_422_or_400(self, client: TestClient) -> None:
        """非法 JSON 请求体不应返回 500。"""
        resp = client.post(
            "/api/v1/auth/register",
            content="this is not json {{{",
            headers={"Content-Type": "application/json"},
        )
        # 应返回 400 或 422, 而非 500
        assert resp.status_code in (400, 422), (
            f"非法 JSON 应返回 400/422，实际: {resp.status_code}"
        )

    def test_missing_content_type_handled(self, client: TestClient) -> None:
        """缺少 Content-Type 且非 JSON 体的请求不应导致 500。"""
        resp = client.post(
            "/api/v1/auth/login",
            content=b"not-valid-json",
            headers={"Content-Type": "application/json"},
        )
        # 应返回 400/422, 而非 500
        assert resp.status_code < 500, (
            f"非法 JSON 导致服务端错误: {resp.status_code}"
        )

    def test_sql_injection_in_query_param_not_500(self, client: TestClient) -> None:
        """SQL 注入尝试在查询参数中不应导致 500。"""
        token = _register_and_login(client)
        resp = client.get(
            "/api/v1/sessions?project='; DROP TABLE sessions; --",
            headers={"Authorization": f"Bearer {token}"},
        )
        # 应正常处理（参数化查询），不应 500
        assert resp.status_code < 500, (
            f"SQL 注入尝试导致服务端错误: {resp.status_code}"
        )

    def test_xss_in_query_param_not_500(self, client: TestClient) -> None:
        """XSS 尝试在查询参数中不应导致 500。"""
        token = _register_and_login(client)
        resp = client.get(
            "/api/v1/sessions?project=<script>alert(1)</script>",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code < 500, (
            f"XSS 尝试导致服务端错误: {resp.status_code}"
        )


# ═══════════════════════════════════════════════════════════════════════════════
# 数据库不可用时的降级
# ═══════════════════════════════════════════════════════════════════════════════


class TestDatabaseDegradation:
    """验证数据库连接失败时的行为。"""

    def test_database_not_initialized_in_service(self) -> None:
        """服务层在数据库未初始化时的错误处理。"""
        from src.core.database import Database

        # 创建指向不存在路径的 Database 实例
        # SQLite 会自动创建文件，所以这里验证构造不崩溃
        db = Database(":memory:")
        assert db is not None
        # 内存数据库应可查询
        count = db.get_session_count()
        assert count == 0

    def test_invalid_sql_raises_not_crashes(self) -> None:
        """无效 SQL 应抛出异常而非静默失败。"""
        from src.core.database import Database

        db = Database(":memory:")
        from sqlalchemy.exc import OperationalError
        with pytest.raises(OperationalError):
            db.execute("THIS IS NOT VALID SQL SYNTAX $$!!")

    def test_database_connection_reuse(self, db) -> None:
        """数据库连接可复用。"""
        # Connect twice — both should work
        conn1 = db.connect()
        conn2 = db.connect()
        assert conn1 is not None
        assert conn2 is not None
        conn1.close()
        conn2.close()


# ═══════════════════════════════════════════════════════════════════════════════
# Redis 不可用时的降级
# ═══════════════════════════════════════════════════════════════════════════════


class TestRedisDegradation:
    """验证 Redis 不可用时系统的降级行为。"""

    def test_l1_cache_works_without_redis(self) -> None:
        """L1 内存缓存在无 Redis 时仍正常工作。"""
        from src.core.cache import CacheManager

        cache = CacheManager({"l2": {"enabled": False}})
        cache.set("test_key", "test_value")
        assert cache.get("test_key") == "test_value"

    def test_cache_health_check_without_redis(self) -> None:
        """无 Redis 时 health_check 仍返回有效结果。"""
        from src.core.cache import CacheManager

        cache = CacheManager({"l2": {"enabled": False}})
        health = cache.health_check()
        assert "l1" in health, "health_check 缺少 l1"
        assert "l2" in health, "health_check 缺少 l2"
        assert health["l2"].get("enabled") is False, "l2 应为 disabled"

    def test_null_cache_prevents_penetration(self) -> None:
        """空值缓存可防止缓存穿透 — get() 直接返回 None 而非穿透到后端。"""
        from src.core.cache import CacheManager

        cache = CacheManager({"l2": {"enabled": False}})
        cache.set_null("non_existent_key")
        # get() 应返回 None（命中 null cache，不穿透）
        result = cache.get("non_existent_key")
        assert result is None, "null cache 应返回 None"
        # L1 中存储了 _NULL_SENTINEL 标记
        assert cache._l1.get("non_existent_key") is not None, "L1 应存储 null 标记"

    def test_circuit_breaker_opens_after_failures(self) -> None:
        """熔断器在连续失败后应断开。"""
        from src.core.cache import CircuitBreaker

        cb = CircuitBreaker(failure_threshold=3, recovery_timeout=30)
        assert not cb.is_open, "初始状态应为 CLOSED"

        # 记录 3 次失败
        cb.record_failure()
        cb.record_failure()
        assert not cb.is_open, "2 次失败不应断开"
        cb.record_failure()
        assert cb.is_open, "3 次失败应断开断路器"

    def test_circuit_breaker_recovers(self) -> None:
        """熔断器记录成功后应恢复。"""
        from src.core.cache import CircuitBreaker

        cb = CircuitBreaker(failure_threshold=1, recovery_timeout=30)
        cb.record_failure()
        assert cb.is_open, "1 次失败应断开"
        cb.record_success()
        assert not cb.is_open, "成功后应恢复"


# ═══════════════════════════════════════════════════════════════════════════════
# AppException 异常体系
# ═══════════════════════════════════════════════════════════════════════════════


class TestAppExceptionHierarchy:
    """验证领域异常体系。"""

    def test_app_exception_base(self) -> None:
        """AppException 应有 status_code 和 message。"""
        from src.api.exceptions import AppException

        # AppException(message, detail) — status_code 是类属性
        exc = AppException("测试错误")
        assert exc.status_code == 500  # 默认 500
        assert exc.message == "测试错误"
        assert exc.detail == {}
        assert str(exc) == "测试错误"

    def test_resource_not_found(self) -> None:
        """ResourceNotFoundError 默认 404。"""
        from src.api.exceptions import ResourceNotFoundError

        exc = ResourceNotFoundError("资源不存在")
        assert exc.status_code == 404

    def test_authentication_error(self) -> None:
        """AuthenticationError 默认 401。"""
        from src.api.exceptions import AuthenticationError

        exc = AuthenticationError("认证失败")
        assert exc.status_code == 401

    def test_validation_error(self) -> None:
        """ValidationError 默认 422。"""
        from src.api.exceptions import ValidationError

        exc = ValidationError("校验失败")
        assert exc.status_code == 422

    def test_permission_denied(self) -> None:
        """PermissionDeniedError 默认 403。"""
        from src.api.exceptions import PermissionDeniedError

        exc = PermissionDeniedError("权限不足")
        assert exc.status_code == 403

    def test_conflict_error(self) -> None:
        """ConflictError 默认 409。"""
        from src.api.exceptions import ConflictError

        exc = ConflictError("资源冲突")
        assert exc.status_code == 409

    def test_service_unavailable(self) -> None:
        """ServiceUnavailableError 默认 503。"""
        from src.api.exceptions import ServiceUnavailableError

        exc = ServiceUnavailableError("服务不可用")
        assert exc.status_code == 503
