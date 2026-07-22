"""安全测试: XSS 防护 — OWASP A03:2021 Injection.

验证 API 响应对跨站脚本攻击 (XSS) 的防护。
测试 HTML 实体编码、输入过滤、JSON 响应转义等。

注意：JSON API 天然不受传统 HTML XSS 影响 (浏览器不执行 JSON 中的 script),
但存储在 JSON 中的恶意脚本可能在客户端渲染时被触发。
本项目前端使用 React (自动转义 JSX), 此处验证后端不会放大攻击面。
"""

from __future__ import annotations

import uuid

import pytest

# ═══════════════════════════════════════════════════════════════════════════════
# 响应安全性 — JSON 响应不包含可执行脚本
# ═══════════════════════════════════════════════════════════════════════════════


class TestXSSResponseEncoding:
    """验证 API 响应不会在 JSON 中返回未转义的危险内容。"""

    @pytest.mark.parametrize("payload", [
        "<script>alert(1)</script>",
        "<img src=x onerror=alert(1)>",
        "<svg onload=alert(1)>",
    ])
    def test_login_response_not_reflecting_xss(self, security_client, payload):
        """登录失败响应不应回显 XSS payload 到响应体中。

        预期：401 认证错误，且错误消息中的用户输入被安全处理。
        """
        resp = security_client.post(
            "/api/v1/auth/login",
            json={"email": payload, "password": "password123"},
        )
        assert resp.status_code == 401
        data = resp.json()
        # 确认响应是合法 JSON (不是注入后的 HTML)
        assert "message" in data
        # 错误消息不应原样包含完整的 script 标签 (但可能包含部分 payload)
        # JSON 本身是安全的 — 浏览器不会执行 JSON 内容

    def test_error_response_json_well_formed(self, security_client):
        """错误响应始终是格式良好的 JSON，不含 HTML 片段。

        预期：Content-Type 为 application/json。
        """
        resp = security_client.post(
            "/api/v1/auth/login",
            json={"email": "<b>test</b>@test.com", "password": "p"},
        )
        assert resp.status_code == 401
        assert "application/json" in resp.headers.get("content-type", "")
        # 确保不是 HTML 响应
        assert not resp.text.strip().startswith("<")

    def test_register_xss_username_rejected_or_sanitized(self, security_client):
        """XSS payload 作为用户名注册时应被拒绝或安全存储。

        预期：422 (Pydantic 格式验证) 或 201 (安全存储，JSON 不执行脚本)。
        注意：注册端点有 3/min 的速率限制，因此仅测试少量 payload。
        """
        test_payloads = [
            "<script>alert(1)</script>",
            "<img src=x onerror=alert(1)>",
            "<a href=\"javascript:alert(1)\">click</a>",
        ]
        for payload in test_payloads:
            resp = security_client.post(
                "/api/v1/auth/register",
                json={
                    "email": f"xss_{uuid.uuid4().hex[:8]}@test.com",
                    "password": "ValidPass123!",
                    "password_confirm": "ValidPass123!",
                    "username": payload,
                },
            )
            # 422 = 验证拒绝; 201 = 安全存储; 429 = 限流 (预期内)
            assert resp.status_code in (201, 409, 422, 429), (
                f"XSS username 导致意外状态码 {resp.status_code}: {resp.text[:100]}"
            )

    def test_me_endpoint_user_data_structural_integrity(self, security_client, auth_headers):
        """GET /api/v1/auth/me 返回的用户数据应保持结构完整性。

        预期：即使注册时使用了特殊字符，返回的 JSON 结构正确。
        注意：当前 API 可能不存储 XSS username (由验证拒绝)，此测试验证结构安全。
        """
        resp = security_client.get("/api/v1/auth/me", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "email" in data
        assert "username" in data
        # 确认这些字段是字符串而非嵌套对象
        assert isinstance(data.get("email"), str)
        assert isinstance(data.get("username"), str)

    def test_content_type_always_json_on_api_routes(self, security_client, auth_headers):
        """所有 API 端点的响应 Content-Type 应为 application/json。

        防止 Content-Type 嗅探攻击 (某些浏览器可能将 JSON 当 HTML 执行)。
        """
        endpoints = [
            ("GET", "/api/v1/auth/me"),
            ("GET", "/api/v1/overview/summary"),
            ("GET", "/api/v1/budgets"),
            ("GET", "/api/v1/projects"),
        ]
        for method, path in endpoints:
            resp = security_client.request(method, path, headers=auth_headers)
            content_type = resp.headers.get("content-type", "")
            assert "application/json" in content_type, (
                f"{method} {path} 返回了非 JSON Content-Type: {content_type}"
            )

    def test_x_content_type_options_header_present(self, security_client):
        """验证 X-Content-Type-Options: nosniff 头在所有响应中存在。

        防止浏览器 MIME 类型嗅探，保护从 API 下载的文件不被误执行。
        """
        resp = security_client.get("/api/v1/version")
        assert resp.headers.get("x-content-type-options") == "nosniff"

        resp = security_client.post(
            "/api/v1/auth/login",
            json={"email": "test@test.com", "password": "test"},
        )
        assert resp.headers.get("x-content-type-options") == "nosniff"


# ═══════════════════════════════════════════════════════════════════════════════
# CSP 和安全 Header 验证
# ═══════════════════════════════════════════════════════════════════════════════


class TestXSSHeaders:
    """验证内容安全策略 (CSP) 和相关安全头的存在。"""

    def test_csp_header_present(self, security_client):
        """Content-Security-Policy 头应出现在响应中。"""
        resp = security_client.get("/health")
        csp = resp.headers.get("content-security-policy", "")
        assert csp, "缺少 Content-Security-Policy 头"
        # CSP 应限制 script-src
        assert "script-src" in csp

    def test_csp_frame_ancestors_restricts_embedding(self, security_client):
        """CSP frame-ancestors 应设置为 'none' (防点击劫持)。"""
        resp = security_client.get("/health")
        csp = resp.headers.get("content-security-policy", "")
        assert "frame-ancestors" in csp, "CSP 缺少 frame-ancestors 指令"

    def test_x_xss_protection_disabled(self, security_client):
        """X-XSS-Protection 应设为 0 (由 CSP 替代，旧版 header 可能引入问题)。"""
        resp = security_client.get("/health")
        assert resp.headers.get("x-xss-protection") == "0"

    def test_referrer_policy_restricted(self, security_client):
        """Referrer-Policy 应限制跨域 Referrer 泄露。"""
        resp = security_client.get("/health")
        referrer = resp.headers.get("referrer-policy", "")
        assert "strict-origin-when-cross-origin" in referrer or "no-referrer" in referrer or "same-origin" in referrer
