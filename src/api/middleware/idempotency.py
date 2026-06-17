"""幂等性中间件 — 支持 Idempotency-Key 头的安全重试。

确保带有 ``Idempotency-Key`` 头的 POST/PUT/PATCH 请求只被处理一次。
在 TTL 窗口内使用相同 Key 的重复请求将返回原始缓存的响应。

用法::

    from src.api.middleware.idempotency import IdempotencyMiddleware
    app.add_middleware(IdempotencyMiddleware, ttl_seconds=86400)
"""

from __future__ import annotations

import hashlib
import json
import logging
import time
from collections import OrderedDict
from typing import Any

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

logger = logging.getLogger("cost_control.idempotency")

_IDEMPOTENCY_HEADER = "Idempotency-Key"
_IDEMPOTENT_METHODS = frozenset({"POST", "PUT", "PATCH"})

# Max stored response body length (characters) for memory efficiency
_MAX_STORED_BODY = 50_000


class _LRUIdempotencyStore:
    """In-memory LRU store mapping idempotency keys → cached responses."""

    def __init__(self, max_entries: int = 1024):
        self._max_entries = max_entries
        self._store: OrderedDict[str, tuple[float, dict]] = OrderedDict()

    def get(self, key: str) -> dict | None:
        entry = self._store.get(key)
        if entry is None:
            return None
        expires_at, response_dict = entry
        if time.monotonic() > expires_at:
            del self._store[key]
            return None
        self._store.move_to_end(key)
        return response_dict

    def set(self, key: str, response_dict: dict, ttl: int) -> None:
        expires_at = time.monotonic() + ttl
        self._store[key] = (expires_at, response_dict)
        self._store.move_to_end(key)
        while len(self._store) > self._max_entries:
            self._store.popitem(last=False)

    def delete(self, key: str) -> None:
        self._store.pop(key, None)

    @property
    def size(self) -> int:
        return len(self._store)


def _hash_key(raw_key: str) -> str:
    """Hash the idempotency key to a fixed-length string."""
    return hashlib.sha256(raw_key.encode()).hexdigest()


class IdempotencyMiddleware(BaseHTTPMiddleware):
    """Middleware that processes Idempotency-Key header for safe retry semantics.

    Flow:
      1. On incoming POST/PUT/PATCH with Idempotency-Key:
         a. Check store for existing response → return it as-is (including status code)
         b. Process request normally
         c. Store the response body + status → return response
      2. GET/DELETE/HEAD requests pass through unchanged.
      3. Repeated requests with the same key return the cached response.

    :param ttl_seconds: How long idempotency keys remain valid (default 24 hours)
    :param max_entries: Max cached responses before LRU eviction
    """

    def __init__(
        self,
        app,
        *,
        ttl_seconds: int = 86400,
        max_entries: int = 1024,
    ) -> None:
        super().__init__(app)
        self._ttl = ttl_seconds
        self._store = _LRUIdempotencyStore(max_entries=max_entries)

    async def dispatch(self, request: Request, call_next: Any) -> Response:
        idempotency_key = request.headers.get(_IDEMPOTENCY_HEADER)

        # Passthrough for non-idempotent methods or missing key
        if not idempotency_key or request.method not in _IDEMPOTENT_METHODS:
            return await call_next(request)  # type: ignore[no-any-return]

        hashed_key = _hash_key(idempotency_key)

        # Check for previously cached response
        cached = self._store.get(hashed_key)
        if cached is not None:
            logger.debug(
                "Idempotency key hit: %s… (%s %s)",
                idempotency_key[:12], request.method, request.url.path,
            )
            return self._build_response(cached)

        # Process request normally
        response = await call_next(request)

        # Only cache successful responses (2xx) to allow retries on failures
        if 200 <= response.status_code < 300:
            body = self._extract_body(response)
            if len(body) <= _MAX_STORED_BODY:
                cached = {
                    "status_code": response.status_code,
                    "body": body,
                    "headers": dict(response.headers),
                    "media_type": response.headers.get("content-type", "application/json"),
                }
                self._store.set(hashed_key, cached, self._ttl)

        response.headers["Idempotency-Key-Processed"] = hashed_key[:16]
        return response  # type: ignore[no-any-return]

    def _extract_body(self, response: Response) -> str:
        """Safely extract response body as a string."""
        try:
            raw = getattr(response, "body", None)
            if raw is not None:
                return raw.decode("utf-8", errors="replace")  # type: ignore[no-any-return]
        except Exception:
            pass
        return ""

    def _build_response(self, cached: dict) -> Response:
        """Reconstruct a Response from a cached response dictionary."""
        content = cached["body"]
        status = cached["status_code"]
        media_type = cached.get("media_type", "application/json")

        if media_type.startswith("application/json"):
            return JSONResponse(
                content=json.loads(content) if content else {},
                status_code=status,
            )
        return Response(
            content=content,
            status_code=status,
            media_type=media_type,
        )
