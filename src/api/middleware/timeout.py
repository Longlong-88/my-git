"""请求超时中间件 — 超时请求返回 504 Gateway Timeout。

配置（config/settings.yaml）：

.. code-block:: yaml

    api:
      request_timeout_seconds: 30  # 全局默认值（0 = 禁用）
      path_timeouts:
        /api/v1/analysis/anomalies: 60
        /api/v1/analysis/run-cycle: 120
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware


class TimeoutMiddleware(BaseHTTPMiddleware):
    """Abort requests that exceed a configurable per-path timeout.

    Adds ``X-Request-Timeout-Ms`` header to every response so clients can
    adapt their own timeouts.
    """

    def __init__(
        self,
        app,
        *,
        default_timeout: float = 0,
        path_timeouts: dict[str, float] | None = None,
    ) -> None:
        super().__init__(app)
        self._default = default_timeout
        self._path_timeouts = path_timeouts or {}

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        timeout = self._default
        # Check path-specific overrides (longest prefix match)
        for prefix, t in self._path_timeouts.items():
            if request.url.path.startswith(prefix):
                timeout = t
                break

        if timeout <= 0:
            return await call_next(request)

        try:
            response = await asyncio.wait_for(call_next(request), timeout=timeout)
            response.headers["X-Request-Timeout-Ms"] = str(int(timeout * 1000))
            return response
        except TimeoutError:
            return JSONResponse(
                status_code=504,
                content={
                    "code": 504,
                    "message": f"请求超时（{timeout:.0f}s）",
                    "detail": None,
                },
                headers={"X-Request-Timeout-Ms": str(int(timeout * 1000))},
            )
