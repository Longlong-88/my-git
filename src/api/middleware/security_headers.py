"""安全 Headers 中间件 — OWASP 推荐的安全响应头."""

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """为所有 HTTP 响应添加安全相关 Headers."""

    async def dispatch(self, request: Request, call_next):
        response: Response = await call_next(request)

        # HSTS — 强制 HTTPS (仅生产环境)
        if request.url.scheme == "https":
            response.headers["Strict-Transport-Security"] = (
                "max-age=31536000; includeSubDomains; preload"
            )

        # 禁止 MIME 类型嗅探
        response.headers["X-Content-Type-Options"] = "nosniff"

        # 禁止页面被嵌入 iframe (防点击劫持)
        response.headers["X-Frame-Options"] = "DENY"

        # 禁止 XSS 过滤器 (由 CSP 替代)
        response.headers["X-XSS-Protection"] = "0"

        # 引荐策略 — 同源发送完整 URL，跨域仅发送源
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

        # 权限策略 — 限制浏览器 API
        response.headers["Permissions-Policy"] = (
            "camera=(), microphone=(), geolocation=(), "
            "interest-cohort=()"
        )

        # 内容安全策略 — 严格模式（开发环境 HMR 需要 unsafe-inline，仅生产环境收紧）
        import os
        env = os.environ.get("COST_CONTROL_ENV", "production").lower()
        if env in ("dev", "development", "staging"):
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; "
                "script-src 'self' 'unsafe-inline' 'unsafe-eval'; "
                "style-src 'self' 'unsafe-inline'; "
                "img-src 'self' data: blob: https:; "
                "font-src 'self' https://fonts.gstatic.com; "
                "connect-src 'self' https: wss:; "
                "frame-ancestors 'none'; "
                "base-uri 'self'; "
                "form-action 'self';"
            )
        else:
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; "
                "script-src 'self'; "
                "style-src-elem 'self'; "
                "style-src-attr 'unsafe-inline'; "
                "img-src 'self' data: blob: https:; "
                "font-src 'self' https://fonts.gstatic.com; "
                "connect-src 'self' https: wss:; "
                "frame-ancestors 'none'; "
                "base-uri 'self'; "
                "form-action 'self';"
            )

        # 跨域隔离 (COOP/COEP — 需要时可启用)
        # response.headers["Cross-Origin-Opener-Policy"] = "same-origin"

        # 缓存控制 — API 响应默认不缓存
        if request.url.path.startswith("/api/") and "Cache-Control" not in response.headers:
            response.headers["Cache-Control"] = "no-store, max-age=0"

        return response
