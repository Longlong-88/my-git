"""API v2 子应用 — 新一代 API 面层。

与 v1 的关系：
    - v1 保持稳定，不做破坏性变更，继续挂载在 /api/v1
    - v2 独立演进，统一查询语法，挂载在 /api/v2
    - v1 和 v2 共享底层 services / core，仅在 API 面层有差异

v2 核心改进：
    - 统一 ?filter[field]=value 过滤语法
    - 统一 ?sort=-created_at 排序语法
    - 同时支持 offset 和 cursor 分页
    - 稀疏字段集 ?fields=id,name
    - HATEOAS _links 导航
    - 批量操作 POST /api/v2/{resource}/batch
    - 所有错误使用 RFC 9457 Problem Detail 格式
"""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from src.api.v2.response import V2Response


def create_v2_app() -> FastAPI:
    """创建 API v2 子应用。

    用法 (在 create_app 中):
        v2 = create_v2_app()
        app.mount("/api/v2", v2)
    """
    v2 = FastAPI(
        title="AI Cost Control Expert API v2",
        description="统一查询语法 · 游标分页 · HATEOAS · 批量操作",
        version="2.0.0",
        docs_url="/docs",
    )

    # ── v2 全局异常处理 ──────────────────────────────────────────────────
    @v2.exception_handler(Exception)
    async def v2_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        """v2 统一异常处理 — RFC 9457 Problem Detail 格式。"""
        from fastapi.exceptions import RequestValidationError
        from starlette.exceptions import HTTPException as StarletteHTTPException

        from src.api.exceptions import AppException

        if isinstance(exc, AppException):
            return JSONResponse(
                status_code=exc.status_code,
                content=V2Response.error(exc.status_code, exc.message, exc.detail),
            )
        if isinstance(exc, StarletteHTTPException):
            return JSONResponse(
                status_code=exc.status_code,
                content=V2Response.error(
                    exc.status_code,
                    exc.detail if isinstance(exc.detail, str) else "HTTP error",
                ),
            )
        if isinstance(exc, RequestValidationError):
            return JSONResponse(
                status_code=422,
                content=V2Response.error(422, "请求参数校验失败", exc.errors()),
            )
        # 未处理异常
        import logging
        logger = logging.getLogger("cost_control.api.v2")
        logger.exception("v2 未处理异常: %s %s", request.method, request.url)
        return JSONResponse(
            status_code=500,
            content=V2Response.error(500, "服务器内部错误"),
        )

    # ── 注册 v2 路由 ─────────────────────────────────────────────────────
    from src.api.v2.routers import alerts, budgets, overview, sessions

    v2.include_router(sessions.router, prefix="/sessions", tags=["v2 Sessions"])
    v2.include_router(budgets.router, prefix="/budgets", tags=["v2 Budgets"])
    v2.include_router(overview.router, prefix="/overview", tags=["v2 Overview"])
    v2.include_router(alerts.router, prefix="/alerts", tags=["v2 Alerts"])

    return v2
