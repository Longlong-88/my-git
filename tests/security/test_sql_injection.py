"""安全测试: SQL 注入防护 — OWASP A03:2021 Injection.

验证所有 API 端点对 SQL 注入攻击的防护能力。
对公开端点 (登录/注册) 和认证端点 (带 auth header) 均需测试。

测试覆盖的攻击向量:
  - 经典 SQL 注入 (OR 1=1, UNION SELECT)
  - 盲注 (Boolean-based, Time-based)
  - 堆叠查询 (Stacked queries)
  - 注释绕过
  - URL 编码绕过
"""

from __future__ import annotations

import pytest

from tests.security.conftest import SQL_INJECTION_PAYLOADS

# ═══════════════════════════════════════════════════════════════════════════════
# GET 端点 — 查询参数注入
# ═══════════════════════════════════════════════════════════════════════════════


class TestSQLInjectionGetEndpoints:
    """GET 端点对查询参数 SQL 注入的防护。"""

    @pytest.mark.parametrize("payload", [
        "' OR '1'='1",
        "1 OR 1=1",
        "'; DROP TABLE users; --",
        "1 UNION SELECT NULL--",
    ])
    def test_login_with_sql_injection_in_email(self, security_client, payload):
        """SQL 注入 payload 作为登录邮箱参数不应改变查询逻辑。

        预期：返回 401 AuthenticationError (而非绕过认证或数据库错误)。
        """
        resp = security_client.post(
            "/api/v1/auth/login",
            json={"email": payload, "password": "doesntmatter"},
        )
        # 应返回认证错误 (401)，而非 200 或 500
        assert resp.status_code in (401, 422), (
            f"SQL 注入 payload '{payload}' 导致意外状态码 {resp.status_code}"
        )

    def test_overview_days_param_sql_injection(self, security_client, auth_headers):
        """GET /api/v1/overview 的 days 参数不应被注入。

        预期：422 参数验证失败 (days 应为整数)，或安全返回数据。
        """
        resp = security_client.get(
            "/api/v1/overview?days=' OR '1'='1",
            headers=auth_headers,
        )
        # 参数验证应拒绝非整数字符串，或端点正确忽略
        assert resp.status_code != 500, (
            f"SQL 注入在 days 参数中导致内部服务器错误 {resp.status_code}"
        )

    def test_sessions_list_with_injection_in_days(self, security_client, auth_headers):
        """GET /api/v1/sessions 的查询参数不应接受 SQL 注入。

        预期：422 或正常响应，不应返回数据库错误。
        """
        resp = security_client.get(
            "/api/v1/sessions?days=30%20OR%201=1",
            headers=auth_headers,
        )
        assert resp.status_code != 500, (
            f"SQL 注入触发服务器内部错误 {resp.status_code}: {resp.text[:200]}"
        )

    def test_budgets_list_with_injection_in_params(self, security_client, auth_headers):
        """GET /api/v1/budgets 的查询参数应防护注入。

        预期：422 或正常过滤响应。
        """
        for payload in ["'; SELECT 1--", "1' AND '1'='1"]:
            resp = security_client.get(
                f"/api/v1/budgets?limit={payload}",
                headers=auth_headers,
            )
            assert resp.status_code != 500, (
                f"SQL 注入 payload '{payload}' 导致 500 错误"
            )


# ═══════════════════════════════════════════════════════════════════════════════
# POST/PUT 端点 — 请求体注入
# ═══════════════════════════════════════════════════════════════════════════════


class TestSQLInjectionPostEndpoints:
    """POST/PUT 端点对请求体 SQL 注入的防护。"""

    @pytest.mark.parametrize("payload", SQL_INJECTION_PAYLOADS[:8])
    def test_register_with_sql_injection_in_username(self, security_client, payload):
        """注册接口的用户名字段不应被注入到 SQL 查询中。

        预期：422 (用户名格式验证失败) 或 201 (ORM 参数化查询自动转义)。
        绝不应返回 500 或导致数据损坏。
        """
        s = payload[:8].replace("'", "").replace("-", "").replace(" ", "") or "x"
        resp = security_client.post(
            "/api/v1/auth/register",
            json={
                "email": f"sqli_{s}@test.com",
                "password": "ValidPass123!",
                "password_confirm": "ValidPass123!",
                "username": payload,
            },
        )
        # 422 = Pydantic 验证拒绝; 201 = ORM 安全参数化; 409 = 重复
        assert resp.status_code in (201, 409, 422), (
            f"SQL 注入 username='{payload[:30]}' 导致意外状态码 {resp.status_code}: {resp.text[:200]}"
        )

    @pytest.mark.parametrize("payload", [
        "' OR 1=1 --",
        "'; DROP TABLE users; --",
        "admin'--",
    ])
    def test_login_password_field_injection(self, security_client, payload):
        """登录接口的密码字段包含 SQL 注入 payload。

        预期：401 (认证失败)，密码被哈希后与数据库比对，不可能被注入。
        """
        resp = security_client.post(
            "/api/v1/auth/login",
            json={"email": "nonexistent@test.com", "password": payload},
        )
        assert resp.status_code == 401, (
            f"密码注入 payload 导致非预期状态码 {resp.status_code}"
        )
        data = resp.json()
        # 确认返回的是认证错误而非数据库错误
        assert "错误" in str(data.get("message", "")) or data.get("code") == 401

    def test_create_budget_with_sql_injection_in_name(self, security_client, auth_headers):
        """POST /api/v1/budgets 的名称字段应防护 SQL 注入。

        预期：422 (验证失败) 或 201 (ORM 安全处理)。
        """
        for payload in ["test'; DROP TABLE budgets; --", "budget' OR '1'='1"]:
            resp = security_client.post(
                "/api/v1/budgets",
                json={
                    "name": payload,
                    "monthly_limit_rmb": 100.0,
                    "warning_pct": 80.0,
                    "critical_pct": 100.0,
                },
                headers=auth_headers,
            )
            assert resp.status_code != 500, (
                f"SQL 注入创建预算失败 payload='{payload}': {resp.status_code}"
            )

    def test_chat_ask_with_sql_injection(self, security_client, auth_headers):
        """POST /api/v1/chat/ask 的消息字段应防护 SQL 注入。

        预期：422 (验证失败) 或 200 (安全处理)。
        """
        for payload in ["'; SELECT * FROM users--", "question' OR 1=1--"]:
            resp = security_client.post(
                "/api/v1/chat/ask",
                json={"question": payload},
                headers=auth_headers,
            )
            assert resp.status_code != 500, (
                f"Chat SQL 注入导致服务器错误: {resp.status_code}"
            )


# ═══════════════════════════════════════════════════════════════════════════════
# 路径参数注入
# ═══════════════════════════════════════════════════════════════════════════════


class TestSQLInjectionPathParameters:
    """路径参数 SQL 注入防护。"""

    def test_session_detail_with_injection_in_id(self, security_client, auth_headers):
        """GET /api/v1/sessions/{id} 的路径参数应为整数，拒绝注入。

        预期：422 (FastAPI 类型校验拒绝非整数字符串)。
        """
        payloads = ["1 OR 1=1", "1'; DROP TABLE sessions; --"]
        for payload in payloads:
            resp = security_client.get(
                f"/api/v1/sessions/{payload}",
                headers=auth_headers,
            )
            # FastAPI 的路由匹配会尝试将参数转换为整数，非整数返回 422
            assert resp.status_code != 500, (
                f"路径参数注入 '{payload}' 导致 500 错误: {resp.status_code}"
            )

    def test_project_detail_with_injection_in_id(self, security_client, auth_headers):
        """GET /api/v1/projects/{id} 路径参数防护。"""
        resp = security_client.get(
            "/api/v1/projects/1%20UNION%20SELECT%20NULL--",
            headers=auth_headers,
        )
        assert resp.status_code != 500, (
            f"路径参数注入导致服务器错误: {resp.status_code}"
        )
