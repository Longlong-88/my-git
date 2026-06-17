"""请求日志中间件 — Request ID 注入、Trace ID 传播、访问日志、性能计时。

特性:
  - 从 HTTP Header 提取或自动生成 Request ID (X-Request-ID)
  - W3C Trace Context 兼容的 Trace ID / Span ID 传播 (traceparent / tracestate)
  - 请求/响应计时 (± 0.1ms 精度)
  - 敏感请求头自动脱敏 (Authorization, Cookie, X-API-Key 等)
  - 请求体/响应体摘要记录 (可配置开关)
  - 通过 contextvars 注入结构化日志上下文, 下游模块自动继承

用法::

    from fastapi import FastAPI
    from src.api.middleware.logging_middleware import LoggingMiddleware

    app = FastAPI()
    app.add_middleware(LoggingMiddleware, log_request_body=True)
"""

from __future__ import annotations

import time
from typing import Any

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from src.core.structured_logging import (
    generate_request_id,
    generate_span_id,
    generate_trace_id,
    get_structured_logger,
    set_request_id,
    set_span_id,
    set_trace_id,
)

logger = get_structured_logger("api.middleware")

# ── W3C Trace Context 常量 ────────────────────────────────────────────────────

_W3C_TRACEPARENT = "traceparent"
_W3C_TRACESTATE = "tracestate"
_X_REQUEST_ID = "X-Request-ID"
_X_TRACE_ID = "X-Trace-Id"

# 需要脱敏的请求头 — 值为 "***REDACTED***" 而非原值
_REDACT_HEADERS = frozenset({
    "authorization", "cookie", "set-cookie", "x-api-key",
    "x-auth-token", "x-csrf-token", "proxy-authorization",
    "x-forwarded-for", "x-real-ip",
})

# 不记录其值的请求头 (仅记录键名)
_REDACT_VALUE = "***REDACTED***"

# 请求体最大记录长度 (字符)
_MAX_BODY_LOG_LENGTH = 2048


def _redact_headers(headers: dict[str, str]) -> dict[str, str]:
    """脱敏 HTTP 请求头 — 敏感字段替换为 ***。"""
    result: dict[str, str] = {}
    for key, value in headers.items():
        if key.lower() in _REDACT_HEADERS:
            result[key] = _REDACT_VALUE
        else:
            result[key] = value
    return result


def _truncate_body(body: str, max_length: int = _MAX_BODY_LOG_LENGTH) -> str:
    """截断过长的请求/响应体, 避免日志膨胀。"""
    if len(body) <= max_length:
        return body
    return body[:max_length] + f"... [truncated at {max_length}, total {len(body)} chars]"


def _parse_w3c_traceparent(traceparent: str) -> tuple[str, str] | None:
    """解析 W3C traceparent header → (trace_id, span_id)。

    格式: ``00-{trace_id}-{span_id}-{trace_flags}``
    返回 (trace_id, span_id) 或 None (解析失败时)。
    """
    try:
        parts = traceparent.strip().split("-")
        if len(parts) == 4 and parts[0] == "00":
            return parts[1], parts[2]
    except (ValueError, IndexError):
        pass
    return None


class LoggingMiddleware(BaseHTTPMiddleware):
    """FastAPI 请求日志中间件 — 全链路追踪、性能计时、访问审计。

    每个请求的处理流程:
      1. 提取/生成 Request ID → 设置到 contextvars + 响应头 X-Request-ID
      2. 提取/生成 Trace ID / Span ID (优先 W3C traceparent)
      3. 记录请求开始日志 (method, path, client_ip, user_agent)
      4. 执行业务逻辑 (dispatch 下游)
      5. 记录请求完成日志 (status_code, duration_ms, response_size)

    :param log_request_body:  是否记录请求体 (POST/PUT/PATCH, 默认 False)
    :param log_response_body: 是否记录响应体 (默认 False, 影响流式响应性能)
    :param redact_headers:    是否脱敏敏感请求头 (默认 True)
    :param slow_request_ms:   慢请求阈值 (超过此值记录 WARNING, 默认 1000ms)
    """

    def __init__(
        self,
        app,
        *,
        log_request_body: bool = False,
        log_response_body: bool = False,
        redact_headers: bool = True,
        slow_request_ms: int = 1000,
    ) -> None:
        super().__init__(app)
        self.log_request_body = log_request_body
        self.log_response_body = log_response_body
        self.redact_headers = redact_headers
        self.slow_request_ms = slow_request_ms

    async def dispatch(self, request: Request, call_next: Any) -> Response:
        """ASGI dispatch — 拦截每个请求, 注入追踪上下文并记录日志。"""

        # ── 1. 提取/生成 Request ID ──────────────────────────────────────────
        request_id = request.headers.get(_X_REQUEST_ID) or generate_request_id()
        set_request_id(request_id)

        # ── 2. 提取/生成 Trace ID 和 Span ID ─────────────────────────────────
        trace_id: str = ""
        span_id: str = ""
        parent_span_id: str = ""

        traceparent = request.headers.get(_W3C_TRACEPARENT)
        if traceparent:
            parsed = _parse_w3c_traceparent(traceparent)
            if parsed:
                trace_id, parent_span_id = parsed
                span_id = generate_span_id()
        else:
            # 降级: 检查 X-Trace-Id 自定义头
            trace_id = request.headers.get(_X_TRACE_ID, "") or generate_trace_id()
            span_id = generate_span_id()

        set_trace_id(trace_id)
        set_span_id(span_id)

        # ── 3. 请求开始日志 ──────────────────────────────────────────────────
        start_time = time.perf_counter()
        client_ip = _get_client_ip(request)
        user_agent = request.headers.get("user-agent", "")

        log_extra: dict[str, Any] = {
            "method": request.method,
            "path": request.url.path,
            "query_string": request.url.query or "",
            "client_ip": client_ip,
            "user_agent": user_agent[:256] if user_agent else "",
            "http_version": request.scope.get("http_version", "1.1"),
        }

        if self.log_request_body and request.method in ("POST", "PUT", "PATCH"):
            try:
                body_bytes = await request.body()
                # 重新构造 request 以便下游读取 (FastAPI 内部处理)
                request._body = body_bytes
                body_str = body_bytes.decode("utf-8", errors="replace")
                log_extra["request_body"] = _truncate_body(body_str)
            except Exception:
                log_extra["request_body"] = "<unable to read body>"

        logger.info(
            "%s %s — request started",
            request.method, request.url.path,
            extra=log_extra,
        )

        # ── 4. 执行业务逻辑 ──────────────────────────────────────────────────
        response: Response | None = None
        status_code = 500
        try:
            response = await call_next(request)
            status_code = response.status_code
        except Exception:
            duration_ms = (time.perf_counter() - start_time) * 1000
            logger.error(
                "Unhandled exception during request processing",
                extra={
                    "method": request.method,
                    "path": request.url.path,
                    "duration_ms": round(duration_ms, 2),
                },
                exc_info=True,
            )
            raise
        finally:
            duration_ms = (time.perf_counter() - start_time) * 1000
            duration_rounded = round(duration_ms, 2)

            # ── 5. 请求完成日志 ──────────────────────────────────────────────
            complete_extra: dict[str, Any] = {
                "method": request.method,
                "path": request.url.path,
                "status_code": status_code,
                "duration_ms": duration_rounded,
                "request_id": request_id,
            }
            if trace_id:
                complete_extra["trace_id"] = trace_id

            if response is not None:
                complete_extra["response_size"] = _get_response_size(response)

                if self.log_response_body and status_code >= 400:
                    try:
                        body = _get_response_body(response)
                        if body:
                            complete_extra["response_body"] = _truncate_body(body)
                    except Exception:
                        pass

            # 根据结果选择日志级别
            if status_code >= 500:
                logger.error(
                    "%s %s → %d (%.1fms)",
                    request.method, request.url.path, status_code, duration_rounded,
                    extra=complete_extra,
                )
            elif status_code >= 400:
                logger.warning(
                    "%s %s → %d (%.1fms)",
                    request.method, request.url.path, status_code, duration_rounded,
                    extra=complete_extra,
                )
            elif duration_ms >= self.slow_request_ms:
                logger.warning(
                    "%s %s → %d (%.1fms) — slow request",
                    request.method, request.url.path, status_code, duration_rounded,
                    extra=complete_extra,
                )
            else:
                logger.info(
                    "%s %s → %d (%.1fms)",
                    request.method, request.url.path, status_code, duration_rounded,
                    extra=complete_extra,
                )

        # ── 6. 注入追踪响应头 ────────────────────────────────────────────────
        if response is not None:
            response.headers[_X_REQUEST_ID] = request_id
            if trace_id:
                response.headers[_X_TRACE_ID] = trace_id
                # 回传 W3C traceparent: 00-{trace_id}-{span_id}-01
                response.headers[_W3C_TRACEPARENT] = f"00-{trace_id}-{span_id}-01"

        return response


# ── 辅助函数 ─────────────────────────────────────────────────────────────────


def _get_client_ip(request: Request) -> str:
    """提取客户端真实 IP — 优先级: X-Forwarded-For > X-Real-IP > client host。"""
    xff = request.headers.get("x-forwarded-for")
    if xff:
        return xff.split(",")[0].strip()
    xri = request.headers.get("x-real-ip")
    if xri:
        return xri.strip()
    client = request.client
    if client:
        return client.host
    return "unknown"


def _get_response_size(response: Response) -> int:
    """获取响应体大小 (bytes), 无法获取时返回 -1。"""
    content_length = response.headers.get("content-length")
    if content_length and content_length.isdigit():
        return int(content_length)
    body = getattr(response, "body", None)
    if body is not None:
        return len(body)
    raw = getattr(response, "raw_headers", None)
    if raw:
        for name, value in raw:
            if name.lower() == b"content-length":
                return int(value.decode())
    return -1


def _get_response_body(response: Response) -> str:
    """安全提取响应体文本 (失败时返回空字符串)。"""
    try:
        body = getattr(response, "body", None)
        if body is not None:
            return body.decode("utf-8", errors="replace")  # type: ignore[no-any-return]
    except Exception:
        pass
    return ""
