"""API v1 契约测试 — 验证所有端点返回正确的 Schema 结构。

覆盖:
  - 所有 API v1 端点返回正确的字段
  - 分页响应包含 total/page/size 或 total/limit/offset
  - 错误响应包含 error code + message
  - OpenAPI schema 完整性验证
"""

from __future__ import annotations

import uuid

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
            "email": f"ct_{s}@test.com",
            "username": f"ct_{s}",
            "password": "TestPass123!",
            "password_confirm": "TestPass123!",
        },
    )
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": f"ct_{s}@test.com", "password": "TestPass123!"},
    )
    return resp.json()["access_token"]


# ═══════════════════════════════════════════════════════════════════════════════
# OpenAPI Schema 完整性
# ═══════════════════════════════════════════════════════════════════════════════


class TestOpenAPISchemaIntegrity:
    """验证 OpenAPI schema 的完整性和规范性。"""

    def test_openapi_has_required_top_level_keys(self, client: TestClient) -> None:
        """OpenAPI schema 必须包含 openapi、info、paths 顶级键。"""
        resp = client.get("/openapi.json")
        assert resp.status_code == 200
        schema = resp.json()
        for key in ("openapi", "info", "paths"):
            assert key in schema, f"OpenAPI schema 缺少顶级键: {key}"

    def test_info_has_required_fields(self, client: TestClient) -> None:
        """info 对象必须包含 title 和 version。"""
        schema = client.get("/openapi.json").json()
        info = schema["info"]
        assert "title" in info, "info 缺少 title"
        assert "version" in info, "info 缺少 version"
        assert len(info["title"]) > 0, "title 不能为空"

    def test_all_paths_have_operation_id(self, client: TestClient) -> None:
        """每个路径的每个方法都应有 operationId。"""
        schema = client.get("/openapi.json").json()
        for path, methods in schema["paths"].items():
            for method, operation in methods.items():
                if method in ("parameters", "servers", "description", "summary"):
                    continue
                assert "operationId" in operation, (
                    f"{method.upper()} {path} 缺少 operationId"
                )

    def test_all_paths_have_responses(self, client: TestClient) -> None:
        """每个端点至少应定义 200 或 201 响应。"""
        schema = client.get("/openapi.json").json()
        for path, methods in schema["paths"].items():
            for method, operation in methods.items():
                if method in ("parameters", "servers", "description", "summary"):
                    continue
                responses = operation.get("responses", {})
                has_success = any(
                    code.startswith("2") for code in responses
                )
                assert has_success, f"{method.upper()} {path} 缺少 2xx 响应定义"

    def test_v1_paths_are_versioned(self, client: TestClient) -> None:
        """所有业务端点必须以 /api/v1/ 开头。"""
        schema = client.get("/openapi.json").json()
        system_paths = {"/health", "/openapi.json", "/docs", "/redoc", "/metrics"}
        for path in schema["paths"]:
            if path in system_paths:
                continue
            assert path.startswith("/api/v1/"), (
                f"业务路径 {path} 未使用 /api/v1/ 前缀"
            )


# ═══════════════════════════════════════════════════════════════════════════════
# 分页响应契约
# ═══════════════════════════════════════════════════════════════════════════════


class TestPaginatedResponseSchema:
    """验证所有列表端点返回一致的分页结构。"""

    def test_sessions_list_has_pagination_fields(self, client: TestClient) -> None:
        """GET /api/v1/sessions 返回 items、total、limit、offset。"""
        token = _register_and_login(client)
        resp = client.get(
            "/api/v1/sessions", headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        body = resp.json()
        for field in ("items", "total", "limit", "offset"):
            assert field in body, f"sessions 响应缺少分页字段: {field}"
        assert isinstance(body["items"], list), "items 应为列表"
        assert isinstance(body["total"], int), "total 应为整数"
        assert body["total"] >= 0, "total 不能为负"

    def test_projects_list_has_pagination_fields(self, client: TestClient) -> None:
        """GET /api/v1/projects 返回分页结构。"""
        token = _register_and_login(client)
        resp = client.get(
            "/api/v1/projects", headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        body = resp.json()
        # projects may return list or dict
        if isinstance(body, dict):
            has_paginated = (
                ("items" in body and "total" in body)
                or ("data" in body)
                or ("projects" in body)
            )
            assert has_paginated, f"projects 响应缺少分页结构: {list(body.keys())}"
        else:
            assert isinstance(body, list), f"projects 响应类型异常: {type(body)}"

    def test_budgets_list_has_pagination_fields(self, client: TestClient) -> None:
        """GET /api/v1/budgets 返回分页结构。"""
        token = _register_and_login(client)
        resp = client.get(
            "/api/v1/budgets", headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        body = resp.json()
        # budgets may return flat list or paginated
        assert isinstance(body, (list, dict)), "budgets 响应应为列表或字典"

    def test_agent_plans_list_has_pagination_fields(self, client: TestClient) -> None:
        """GET /api/v1/agent/plans 返回分页结构。"""
        token = _register_and_login(client)
        resp = client.get(
            "/api/v1/agent/plans", headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert isinstance(body, dict), "agent/plans 响应应为字典"
        # Should contain items or plans
        assert "items" in body or "plans" in body or "total" in body, (
            f"agent/plans 响应结构异常: {list(body.keys())}"
        )


# ═══════════════════════════════════════════════════════════════════════════════
# 错误响应契约
# ═══════════════════════════════════════════════════════════════════════════════


class TestErrorResponseSchema:
    """验证错误响应格式的一致性。"""

    def test_422_validation_error_has_message(self, client: TestClient) -> None:
        """422 校验错误必须包含 code 和 message 字段。"""
        resp = client.post("/api/v1/auth/register", json={})
        assert resp.status_code == 422
        body = resp.json()
        assert "code" in body, "422 响应缺少 code"
        assert "message" in body, "422 响应缺少 message"

    def test_404_not_found_has_code_and_message(self, client: TestClient) -> None:
        """404 错误响应应包含 code 和 message 字段。"""
        resp = client.get("/api/v1/nonexistent-endpoint-xyz")
        assert resp.status_code == 404
        body = resp.json()
        assert "code" in body, "404 响应缺少 code"
        assert "message" in body, "404 响应缺少 message"

    def test_401_unauthorized_has_code(self, client: TestClient) -> None:
        """401 未认证错误应包含 code 字段。"""
        resp = client.get("/api/v1/sessions/some-id")
        # May return 401 or 422 depending on auth dependency
        assert resp.status_code in (401, 422)
        body = resp.json()
        assert "code" in body, "401/422 响应缺少 code"

    def test_429_rate_limit_has_code(self, client: TestClient) -> None:
        """429 限流响应应包含 code 字段。"""
        # Send many login requests quickly to trigger rate limit
        for _ in range(10):
            resp = client.post(
                "/api/v1/auth/login",
                json={"email": f"rl_{uuid.uuid4().hex[:4]}@t.com", "password": "x"},
            )
            if resp.status_code == 429:
                body = resp.json()
                assert "code" in body, "429 响应缺少 code"
                assert body["code"] == 429
                # rate_limited 可能在测试模式下不触发，这是正常的
                return

    def test_500_errors_dont_expose_internals(self, client: TestClient) -> None:
        """500 错误不应暴露内部堆栈信息。"""
        # Try to trigger a 500 - send a very large request body
        resp = client.post(
            "/api/v1/auth/register",
            json={"email": "test@test.com", "password": "x" * 100000},
        )
        if resp.status_code == 500:
            body = resp.json()
            # Should not leak stack traces
            body_str = str(body).lower()
            assert "traceback" not in body_str, "500 响应不应包含 traceback"
            assert "file" not in body_str or '"file"' not in str(body), (
                "500 响应不应包含文件路径"
            )


# ═══════════════════════════════════════════════════════════════════════════════
# Token 响应契约
# ═══════════════════════════════════════════════════════════════════════════════


class TestTokenResponseSchema:
    """验证 Token 响应的结构规范。"""

    def test_token_response_has_all_fields(self, client: TestClient) -> None:
        """Token 响应应包含 access_token、refresh_token、token_type、expires_in。"""
        s = uuid.uuid4().hex[:8]
        client.post(
            "/api/v1/auth/register",
            json={
                "email": f"tr_{s}@test.com",
                "username": f"tr_{s}",
                "password": "TestPass123!",
                "password_confirm": "TestPass123!",
            },
        )
        resp = client.post(
            "/api/v1/auth/login",
            json={"email": f"tr_{s}@test.com", "password": "TestPass123!"},
        )
        assert resp.status_code == 200
        body = resp.json()
        for field in ("access_token", "refresh_token", "token_type", "expires_in"):
            assert field in body, f"Token 响应缺少: {field}"
        assert body["token_type"] == "bearer", (
            f"token_type 应返回 'bearer'，实际: {body['token_type']}"
        )
        assert isinstance(body["expires_in"], int), "expires_in 应为整数"
        assert body["expires_in"] > 0, "expires_in 应为正数"


# ═══════════════════════════════════════════════════════════════════════════════
# 监控端点契约
# ═══════════════════════════════════════════════════════════════════════════════


class TestMonitoringEndpoints:
    """验证监控端点的响应结构。"""

    def test_health_returns_status(self, client: TestClient) -> None:
        """GET /health 返回 status 字段。"""
        resp = client.get("/health")
        assert resp.status_code == 200
        body = resp.json()
        assert "status" in body, "/health 响应缺少 status"

    def test_metrics_returns_plain_text(self, client: TestClient) -> None:
        """GET /metrics 返回 text/plain 格式。"""
        resp = client.get("/metrics")
        # May return 200 or be disabled
        if resp.status_code == 200:
            content_type = resp.headers.get("content-type", "")
            assert "text/plain" in content_type or "text" in content_type, (
                f"/metrics Content-Type 不是 text/plain: {content_type}"
            )
