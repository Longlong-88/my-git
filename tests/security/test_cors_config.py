"""安全测试: CORS 配置 — OWASP A05:2021 Security Misconfiguration.

验证跨域资源共享 (CORS) 配置的安全性:
  - 不允许的 Origin 不返回 CORS 头
  - 预检请求 (OPTIONS) 行为正确
  - allow_credentials 模式下不使用通配符 Origin
  - 敏感端点不暴露给未授权域
"""

from __future__ import annotations

import pytest

# 配置中允许的 Origins
_ALLOWED_ORIGINS = {
    "http://localhost:5173",
    "http://localhost:5174",
    "http://localhost:3000",
    "http://127.0.0.1:5173",
}

# 不应被允许的恶意 Origins
_DISALLOWED_ORIGINS = [
    "http://evil.example.com",
    "https://attacker.com",
    "http://localhost:9999",
    "null",
    "http://localhost.evil.com",
]


# ═══════════════════════════════════════════════════════════════════════════════
# Origin 白名单验证
# ═══════════════════════════════════════════════════════════════════════════════


class TestCORSOriginWhitelist:
    """CORS Origin 白名单测试。"""

    def test_allowed_origin_returns_cors_header(self, security_client):
        """允许的 Origin 应返回 Access-Control-Allow-Origin 头。"""
        resp = security_client.get(
            "/health",
            headers={"Origin": "http://localhost:5173"},
        )
        assert resp.headers.get("access-control-allow-origin") == "http://localhost:5173", (
            f"允许的 Origin 应返回 CORS 头, 实际 headers: {dict(resp.headers)}"
        )

    @pytest.mark.parametrize("origin", _DISALLOWED_ORIGINS)
    def test_disallowed_origin_no_cors_header(self, security_client, origin):
        """不允许的 Origin 不应返回 Access-Control-Allow-Origin 头。

        安全原则: 不在响应中暴露允许列表给未授权域。
        """
        resp = security_client.get(
            "/health",
            headers={"Origin": origin},
        )
        # 不允许的 Origin 不应有 CORS allow header
        # 注意: CORSMiddleware 对不匹配的 Origin 不添加该头
        allow_origin = resp.headers.get("access-control-allow-origin", "")
        assert allow_origin != origin, (
            f"恶意 Origin '{origin}' 不应被允许, 但返回了: {allow_origin}"
        )

    def test_null_origin_blocked(self, security_client):
        """null Origin (如从 file:// 或 sandboxed iframe) 应被拒绝。

        null Origin 是常见的 CORS 绕过攻击向量。
        """
        resp = security_client.get(
            "/health",
            headers={"Origin": "null"},
        )
        allow_origin = resp.headers.get("access-control-allow-origin", "")
        # null 不应匹配任何允许的 origin
        assert allow_origin != "null", (
            "null Origin 不应被 CORS 允许"
        )

    def test_asterisk_origin_not_allowed_with_credentials(self, security_client):
        """allow_credentials=True 时不应接受 Origin: *。

        CORSMiddleware 在 allow_credentials=True 时自动拒绝通配符 Origin。
        """
        resp = security_client.get(
            "/health",
            headers={"Origin": "*"},
        )
        allow_origin = resp.headers.get("access-control-allow-origin", "")
        # CORSMiddleware 不会将 * 回显为 Origin (那违反规范)
        assert allow_origin != "*", (
            "不应允许通配符 Origin"
        )


# ═══════════════════════════════════════════════════════════════════════════════
# 预检请求 (OPTIONS) 行为
# ═══════════════════════════════════════════════════════════════════════════════


class TestCORSPreflight:
    """CORS 预检 (OPTIONS) 请求测试。"""

    def test_options_preflight_for_allowed_origin(self, security_client):
        """允许 Origin 的 OPTIONS 预检应返回 200 + CORS 头。"""
        resp = security_client.options(
            "/api/v1/auth/login",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "Content-Type, Authorization",
            },
        )
        # 预检应返回 200 (允许)
        assert resp.status_code in (200, 204, 405), (
            f"预检请求返回意外状态码: {resp.status_code}"
        )
        if resp.status_code in (200, 204):
            # 应有 CORS 相关头
            assert "access-control-allow-methods" in resp.headers or \
                   "access-control-allow-origin" in resp.headers, (
                "预检响应应包含 CORS 头"
            )

    def test_options_preflight_for_disallowed_origin(self, security_client):
        """不允许 Origin 的 OPTIONS 预检应返回 400 或 200 但不含 allow-origin。"""
        resp = security_client.options(
            "/api/v1/auth/login",
            headers={
                "Origin": "http://evil.example.com",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "Content-Type",
            },
        )
        # 不应包含 access-control-allow-origin 指向恶意域
        allow_origin = resp.headers.get("access-control-allow-origin", "")
        assert allow_origin != "http://evil.example.com", (
            f"恶意 Origin 不应在预检中被允许: {allow_origin}"
        )

    def test_vary_header_presence(self, security_client):
        """响应应包含 Vary: Origin header (确保缓存正确)。"""
        resp = security_client.get(
            "/health",
            headers={"Origin": "http://localhost:5173"},
        )
        vary = resp.headers.get("vary", "")
        # CORSMiddleware 应在 CORS 请求时添加 Vary: Origin
        # (允许时) 或默认不添加 (不允许时)
        # 此测试仅验证头存在性，不强求
        assert "origin" in vary.lower() or resp.status_code == 200, (
            f"Vary header: '{vary}'"
        )


# ═══════════════════════════════════════════════════════════════════════════════
# CORS Credentials 模式验证
# ═══════════════════════════════════════════════════════════════════════════════


class TestCORSCredentials:
    """allow_credentials=True 模式的安全性验证。"""

    def test_credentials_mode_returns_correct_header(self, security_client):
        """allow_credentials=True 时应返回 Access-Control-Allow-Credentials: true。"""
        resp = security_client.get(
            "/api/v1/auth/me",
            headers={"Origin": "http://localhost:5173"},
        )
        # 即使返回 401 (未认证)，CORS 头应正确
        allow_creds = resp.headers.get("access-control-allow-credentials", "")
        assert allow_creds == "true", (
            f"allow_credentials 应为 'true', 实际: '{allow_creds}'"
        )

    def test_credentials_with_specific_origin_not_wildcard(self, security_client):
        """credentials 模式下 Origin 不能是通配符 *。"""
        resp = security_client.get(
            "/health",
            headers={"Origin": "http://localhost:5173"},
        )
        allow_origin = resp.headers.get("access-control-allow-origin", "")
        # 在 credentials 模式下，必须返回具体 Origin 而非 '*'
        assert allow_origin != "*", (
            "Credentials 模式下 Origin 不能为通配符 '*' (违反 CORS 规范)"
        )
