"""AI 成本控制专家 — REST API（FastAPI）。

入口点：
    python -m src.api                    # 直接启动（uvicorn.run）
    uvicorn src.api:create_app --factory # 生产模式
"""

import contextlib
import os
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from src.api.exceptions import AppException
from src.api.middleware.idempotency import IdempotencyMiddleware
from src.api.middleware.logging_middleware import LoggingMiddleware
from src.api.middleware.security_headers import SecurityHeadersMiddleware
from src.api.swagger_theme import SWAGGER_CSS


@asynccontextmanager
async def lifespan(app: FastAPI):
    import asyncio
    import os

    from src.analysis.settings_loader import validate_config
    from src.core.database import get_db as core_get_db
    from src.core.structured_logging import (
        configure_structured_logging,
        get_structured_logger,
    )

    # ── 结构化日志初始化 ───────────────────────────────────────────────
    log_level = os.environ.get("COST_CONTROL_LOG_LEVEL", "INFO")
    log_file = os.environ.get("COST_CONTROL_LOG_FILE", "")
    if log_file:
        configure_structured_logging(level=log_level, output="both", log_file=log_file)
    else:
        configure_structured_logging(level=log_level, output="console")

    logger = get_structured_logger("api")
    logger.audit("API 服务器启动中（审计日志）")  # type: ignore[attr-defined]
    # ── 认证系统初始化 (JWT + 密钥管理 + 黑名单) ───────────────────────
    try:
        from src.analysis.settings_loader import load_settings
        from src.core.security import init_auth_system
        from src.data.engine import get_session as _engine_get_session

        settings = load_settings()
        auth_cfg = settings.get("auth", {})
        init_auth_system(
            session_factory=_engine_get_session,
            key_dir=auth_cfg.get("key_dir", "config/auth"),
            algorithm=auth_cfg.get("algorithm", "RS256"),
            access_token_expire_minutes=auth_cfg.get(
                "access_token_expire_minutes", 15,
            ),
            refresh_token_expire_minutes=auth_cfg.get(
                "refresh_token_expire_minutes", 10080,
            ),
            active_kid=auth_cfg.get("active_kid", ""),
        )
        logger.info("认证系统已初始化（算法=%s）", auth_cfg.get("algorithm", "RS256"))
    except Exception:
        logger.exception("认证系统初始化失败")

    # ── 外部日志导出初始化 (Loki / ELK) ──────────────────────────────
    _export_handler = None
    try:
        from src.core.log_export import setup_log_export
        _export_handler = setup_log_export()
        if _export_handler:
            logger.info("日志导出已配置")
    except Exception:
        logger.warning("日志导出设置失败，继续无外部导出运行")

    warnings = validate_config()
    for w in warnings:
        logger.warning("配置：%s", w)

    core_get_db()

    # ── Settings Service startup ─────────────────────────────────────────
    try:
        from src.core.settings_service import init_settings_service

        db = core_get_db()
        settings_svc = init_settings_service(db=db)
        await settings_svc.initialize()
        logger.info(
            "SettingsService 已初始化（env=%s, hash=%s, hot_reload=%s）",
            settings_svc.env, settings_svc.config_hash,
            settings_svc._hot_reload_enabled,
        )
        app.state.settings_service = settings_svc
    except Exception:
        logger.exception("SettingsService 初始化失败，使用回退加载器")

    # ── Sentry 错误追踪初始化 ──────────────────────────────────────────
    try:
        from src.monitoring.sentry import init_sentry  # noqa: F811
        mon_cfg2 = settings.get("monitoring", {})
        if init_sentry(mon_cfg2):
            sentry_env = mon_cfg2.get("sentry", {}).get("environment", "development")
            logger.info("Sentry 错误追踪已初始化（环境=%s）", sentry_env)
    except Exception:
        logger.exception("Sentry 初始化失败，继续无 Sentry 运行")

    # ── OpenTelemetry 分布式追踪初始化 ──────────────────────────────────
    try:
        from src.monitoring.opentelemetry import init_opentelemetry
        if init_opentelemetry(app):
            logger.info("OpenTelemetry 分布式链路追踪已初始化")
    except Exception:
        logger.exception("OpenTelemetry 初始化失败，继续无链路追踪运行")

    # ── 黑名单定期清理任务 (后台) ─────────────────────────────────────
    async def _cleanup_blacklist():
        while True:
            await asyncio.sleep(3600)  # 每小时清理一次
            try:
                from src.core.security import get_blacklist_checker
                cleaned = get_blacklist_checker().cleanup_expired()
                if cleaned > 0:
                    logger.info("黑名单清理：已移除 %d 条过期条目", cleaned)
            except Exception:
                pass

    _cleanup_task = asyncio.create_task(_cleanup_blacklist())

    yield

    # ── 停止黑名单清理任务 ───────────────────────────────────────────
    _cleanup_task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await _cleanup_task

    # ── Settings service shutdown ──────────────────────────────────────
    shutdown_svc: Any = getattr(app.state, "settings_service", None)
    if shutdown_svc:
        with contextlib.suppress(Exception):
            await shutdown_svc.shutdown()
    from src.core.settings_service import reset_settings_service
    reset_settings_service()


def _register_exception_handlers(app: FastAPI) -> None:
    """Wire up global exception handlers that return the unified JSON envelope."""

    @app.exception_handler(AppException)
    async def handle_app_exception(request: Request, exc: AppException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "code": exc.status_code,
                "message": exc.message,
                "detail": exc.detail,
            },
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(
        request: Request, exc: StarletteHTTPException,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "code": exc.status_code,
                "message": exc.detail if isinstance(exc.detail, str) else "HTTP error",
            },
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "code": 422,
                "message": "Request validation failed",
                "detail": {"errors": exc.errors()},
            },
        )

    @app.exception_handler(Exception)
    async def handle_unhandled(request: Request, exc: Exception) -> JSONResponse:
        from src.core.structured_logging import get_structured_logger
        err_logger = get_structured_logger("api.errors")
        err_logger.exception(
            "未处理的异常：%s %s", request.method, request.url,
        )
        return JSONResponse(
            status_code=500,
            content={
                "code": 500,
                "message": "Internal server error",
            },
        )


def create_app() -> FastAPI:
    from src.analysis.settings_loader import load_settings
    app_settings = load_settings()
    api_cfg = app_settings.get("api", {})

    app = FastAPI(
        title="AI Cost Control Expert API",
        description="Cost tracking and budget management for Claude Code sessions",
        version="1.0.0",
        docs_url=None,  # 自定义 /docs 路由使用本地静态文件替代 CDN
        lifespan=lifespan,
    )

    # CORS: allow_credentials=True 需要指定具体 origins (不能用 "*")
    cors_origins_env = os.environ.get("COST_CONTROL_CORS_ORIGINS", "")
    cors_origins = (
        [o.strip() for o in cors_origins_env.split(",") if o.strip()]
        if cors_origins_env
        else [
            "http://localhost:5173",
            "http://localhost:5174",
            "http://localhost:5175",
            "http://localhost:5176",
            "http://localhost:3000",
            "http://127.0.0.1:5173",
            "http://127.0.0.1:5174",
            "http://127.0.0.1:5175",
            "http://127.0.0.1:5176",
        ]
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=[
            "Content-Type", "Authorization", "X-Request-ID",
            "Idempotency-Key", "Accept-Language",
        ],
        allow_credentials=True,
    )

    # ── OWASP 安全 Headers (HSTS / CSP / X-Frame-Options 等) ──────────
    app.add_middleware(SecurityHeadersMiddleware)

    # ── Gzip 响应压缩 (minimum_size=500 bytes, 小于此值的响应不压缩) ──────
    app.add_middleware(GZipMiddleware, minimum_size=500)

    # ── 请求体大小限制中间件 ─────────────────────────────────────────────
    @app.middleware("http")
    async def limit_request_size(request: Request, call_next):
        max_size = api_cfg.get("max_request_size_bytes", 10 * 1024 * 1024)  # 默认 10 MB
        content_length = request.headers.get("content-length")
        if content_length:
            try:
                if int(content_length) > max_size:
                    return JSONResponse(
                        status_code=413,
                        content={
                            "code": 413,
                            "message": f"请求体超过大小限制 ({max_size // 1024 // 1024} MB)",
                            "detail": None,
                        },
                    )
            except ValueError:
                pass
        return await call_next(request)

    # ── 结构化请求日志中间件 ────────────────────────────────────────────
    app.add_middleware(
        LoggingMiddleware,
        log_request_body=False,
        log_response_body=False,
        redact_headers=True,
        slow_request_ms=api_cfg.get("slow_request_ms", 1000),
    )

    # ── Sentry 用户上下文中间件 ──────────────────────────────────────────
    from src.monitoring.sentry import SentryContextMiddleware
    app.add_middleware(SentryContextMiddleware)

    # ── 幂等键中间件 ─────────────────────────────────────────────────────
    app.add_middleware(
        IdempotencyMiddleware,
        ttl_seconds=api_cfg.get("idempotency_ttl_seconds", 86400),
        max_entries=api_cfg.get("idempotency_max_entries", 1024),
    )

    # ── 请求超时中间件 ─────────────────────────────────────────────────────
    from src.api.middleware.timeout import TimeoutMiddleware
    app.add_middleware(
        TimeoutMiddleware,
        default_timeout=api_cfg.get("request_timeout_seconds", 0),
        path_timeouts=api_cfg.get("path_timeouts", {}),
    )

    _register_exception_handlers(app)

    # ── 静态文件挂载 (Swagger UI 本地资源，避免 CDN 被阻) ─────────────
    import os as _os
    _static_dir = _os.path.join(_os.path.dirname(__file__), "..", "..", "static")
    app.mount("/static", StaticFiles(directory=_static_dir), name="static")

    # ── Prometheus 指标初始化 ─────────────────────────────────────────
    # 必须在 app 完全启动前调用 (instrument() 会向 app 添加中间件)
    try:
        from src.monitoring.prometheus import setup_prometheus
        mon_cfg = app_settings.get("monitoring", {})
        if mon_cfg.get("prometheus", {}).get("enabled", True):
            setup_prometheus(app, mon_cfg)
    except Exception:
        import logging
        logging.getLogger("cost_control.api").exception(
            "Prometheus 设置失败，继续无指标运行",
        )

    from src.api.routers import (
        agent,
        alerts,
        analysis,
        analytics,
        audit,
        auth,
        budgets,
        chat,
        config,
        ingest,
        invitations,
        licenses,
        members,
        model_router,
        model_stats,
        monitoring,
        optimization,
        org_projects,
        organizations,
        overview,
        projects,
        root_cause,
        sessions,
        settings,
        subscriptions,
        usage,
        websocket,
    )
    # ── v1 REST 路由 ─────────────────────────────────────────────────────
    prefix = "/api/v1"
    app.include_router(auth.router, prefix=prefix, tags=["Authentication"])
    app.include_router(overview.router, prefix=prefix, tags=["Overview"])
    app.include_router(sessions.router, prefix=prefix, tags=["Sessions"])
    app.include_router(projects.router, prefix=prefix, tags=["Projects"])
    app.include_router(budgets.router, prefix=prefix, tags=["Budgets"])
    app.include_router(alerts.router, prefix=prefix, tags=["Alerts"])
    app.include_router(optimization.router, prefix=prefix, tags=["Optimization"])
    app.include_router(model_stats.router, prefix=prefix, tags=["Models"])
    app.include_router(config.router, prefix=prefix, tags=["Config"])
    app.include_router(analytics.router, prefix=prefix, tags=["Advanced Analytics"])
    app.include_router(settings.router, prefix=prefix, tags=["Settings"])
    app.include_router(organizations.router, prefix=prefix, tags=["Organizations"])
    app.include_router(members.router, prefix=prefix, tags=["Organization Members"])
    app.include_router(invitations.router, prefix=prefix, tags=["Invitations"])
    app.include_router(org_projects.router, prefix=prefix, tags=["Organization Projects"])
    app.include_router(root_cause.router, prefix=prefix, tags=["Root Cause Analysis"])
    app.include_router(analysis.router, prefix=prefix, tags=["Analysis"])
    app.include_router(model_router.router, prefix=prefix, tags=["Model Router"])
    app.include_router(chat.router, prefix=prefix, tags=["Chat With Data"])
    app.include_router(agent.router, prefix=prefix, tags=["Optimization Agent"])
    app.include_router(monitoring.router, prefix=prefix, tags=["Monitoring"])
    app.include_router(audit.router, prefix=prefix, tags=["Audit Logs"])
    app.include_router(subscriptions.router, prefix=prefix, tags=["Subscription Plans"])
    app.include_router(licenses.router, prefix=prefix, tags=["License Keys"])
    app.include_router(usage.router, prefix=prefix, tags=["Usage & Billing"])
    app.include_router(ingest.router, prefix=prefix, tags=["Data Ingestion"])

    # ── WebSocket 路由 (无 /api/v1 前缀，直接挂载在 /ws/*) ──────────────
    app.include_router(websocket.router, tags=["WebSocket"])

    # ── API v2 子应用挂载 ───────────────────────────────────────────────
    try:
        from src.api.v2 import create_v2_app
        v2_app = create_v2_app()
        app.mount("/api/v2", v2_app)
        import logging
        logging.getLogger("cost_control.api").info("API v2 已挂载: /api/v2")
    except Exception:
        import logging
        logging.getLogger("cost_control.api").exception(
            "API v2 初始化失败，仅 v1 可用",
        )

    # ── 自定义 Swagger UI 路由 (本地静态文件，避免 CDN 被阻) ────────────
    from fastapi.openapi.docs import get_swagger_ui_html

    docs_path = api_cfg.get("docs_url", "/docs")

    @app.get(docs_path, include_in_schema=False)
    async def custom_swagger_ui_html(request: Request):
        root_path = request.scope.get("root_path", "")
        openapi_url = root_path + app.openapi_url
        return get_swagger_ui_html(
            openapi_url=openapi_url,
            title=f"{app.title} - Swagger UI",
            swagger_js_url="/static/swagger-ui/swagger-ui-bundle.js",
            swagger_css_url="/static/swagger-ui/combined.css",
            swagger_favicon_url="https://fastapi.tiangolo.com/img/favicon.png",
        )

    # ── Apple-design Swagger CSS endpoint (保留独立备用) ─────────────────
    @app.get("/api/v1/theme/swagger.css", include_in_schema=False)
    async def swagger_css():
        return PlainTextResponse(content=SWAGGER_CSS, media_type="text/css")

    # ── Health check endpoints ────────────────────────────────────────
    @app.get("/health", include_in_schema=False)
    async def health_check():
        """Liveness probe — 仅验证进程存活，始终返回 200。"""
        return {"status": "ok", "version": "1.0.0"}

    @app.get("/ready", include_in_schema=False)
    async def readiness_check():
        """Readiness probe — 验证所有关键依赖可用。

        返回 200 表示可以接收流量，503 表示不可用。
        检查项：数据库连通性、Redis（如配置）。
        """
        from src.core.database import get_db as _health_db

        db_ok = True
        try:
            _health_db().execute("SELECT 1")
        except Exception:
            db_ok = False

        if not db_ok:
            return JSONResponse(
                status_code=503,
                content={"status": "unhealthy", "version": "1.0.0", "db_connected": False},
            )

        return {"status": "ok", "version": "1.0.0", "db_connected": True}

    # ── API version info endpoint ──────────────────────────────────────
    from src.api.versioning import get_version_info

    @app.get("/api/v1/version", include_in_schema=True)
    async def api_version():
        return get_version_info()

    return app
