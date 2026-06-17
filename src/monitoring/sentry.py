"""Sentry 错误追踪模块 — SDK 初始化 + 用户上下文中间件。

功能:
  - ``init_sentry(settings)``: 从配置中读取 Sentry DSN 并初始化 SDK。
  - ``SentryContextMiddleware``: 在每个请求中自动设置 Sentry 用户上下文
    (user_id, org_id, username) 和标签 (org_id), 便于 Sentry 按用户/组织过滤错误。

配置来源 (优先级: 环境变量 > settings.yaml):
  - ``COST_CONTROL_SENTRY_DSN`` → ``monitoring.sentry.dsn``
  - ``monitoring.sentry.enabled`` → 是否启用
  - ``monitoring.sentry.traces_sample_rate`` → 链路追踪采样率
  - ``monitoring.sentry.environment`` → 部署环境标识

优雅降级: Sentry SDK 未安装或 DSN 为空时, 所有操作静默 no-op。
"""

from __future__ import annotations

import logging
from typing import Any

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

logger = logging.getLogger("cost_control.monitoring.sentry")

_sentry_initialized: bool = False

# 尝试读取应用版本 — 用于 Sentry release 字段
_APP_VERSION = "1.0.0"
try:
    from importlib.metadata import PackageNotFoundError, version
    _APP_VERSION = version("ai-cost-control-expert")
except (ImportError, PackageNotFoundError):
    pass


def init_sentry(settings: dict[str, Any]) -> bool:
    """初始化 Sentry SDK。

    从 ``monitoring.sentry`` 配置段读取 DSN 和采样率。
    若 ``enabled`` 为 False 或 DSN 为空则跳过。

    Args:
        settings: 完整 settings 字典或 monitoring 子树。

    Returns:
        ``True`` 表示 Sentry 已成功初始化, ``False`` 表示跳过。
    """
    global _sentry_initialized

    mon_cfg: dict[str, Any] = settings.get("monitoring", settings)
    sentry_cfg: dict[str, Any] = mon_cfg.get("sentry", {})
    if not sentry_cfg.get("enabled"):
        logger.debug("Sentry 未启用 (monitoring.sentry.enabled=false)")
        return False

    dsn: str = sentry_cfg.get("dsn", "")
    if not dsn:
        logger.warning("Sentry 已启用但 DSN 为空，跳过初始化")
        return False

    try:
        import sentry_sdk
        from sentry_sdk.integrations.fastapi import FastApiIntegration
        from sentry_sdk.integrations.starlette import StarletteIntegration

        traces_rate: float = float(sentry_cfg.get("traces_sample_rate", 0.1))
        profiles_rate: float = float(sentry_cfg.get("profiles_sample_rate", 0.1))
        environment: str = str(sentry_cfg.get("environment", "development"))

        sentry_sdk.init(
            dsn=dsn,
            integrations=[
                StarletteIntegration(transaction_style="url"),
                FastApiIntegration(transaction_style="url"),
            ],
            traces_sample_rate=traces_rate,
            profiles_sample_rate=profiles_rate,
            environment=environment,
            release=_APP_VERSION,
            # 启用性能监测
            enable_tracing=True,
            # 附加服务器信息
            send_default_pii=False,  # 默认不发送 PII, 由中间件控制
        )

        _sentry_initialized = True
        logger.info(
            "Sentry 错误追踪已启用 (env=%s, traces=%.2f, profiles=%.2f)",
            environment, traces_rate, profiles_rate,
        )
        return True
    except ImportError:
        logger.warning("sentry-sdk 未安装，跳过 Sentry 初始化")
        return False
    except Exception:
        logger.exception("Sentry 初始化失败，继续无 Sentry 运行")
        return False


def is_sentry_ready() -> bool:
    """检查 Sentry 是否已成功初始化。"""
    return _sentry_initialized


class SentryContextMiddleware(BaseHTTPMiddleware):
    """在每个 HTTP 请求中向 Sentry 附加用户和租户上下文。

    从请求 state 中提取认证信息 (由 Auth 依赖设置):
      - ``request.state.user_id`` → Sentry user.id
      - ``request.state.username`` → Sentry user.username
      - ``request.state.org_id`` → Sentry tag org_id

    如果 Sentry 未初始化, 中间件为透明 passthrough。
    """

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint,
    ) -> Response:
        if not _sentry_initialized:
            return await call_next(request)

        try:
            import sentry_sdk

            # 从请求状态中提取用户信息 (由 get_current_user 依赖设置)
            user_id: int | None = getattr(request.state, "user_id", None)
            username: str | None = getattr(request.state, "username", None)
            org_id: int | None = getattr(request.state, "org_id", None)

            if user_id is not None:
                sentry_sdk.set_user({
                    "id": str(user_id),
                    "username": username or "",
                })
            if org_id is not None:
                sentry_sdk.set_tag("org_id", str(org_id))
        except Exception:
            pass

        return await call_next(request)
