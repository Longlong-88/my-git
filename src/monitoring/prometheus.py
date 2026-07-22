"""Prometheus 指标采集模块 — HTTP 请求指标 + 自定义业务指标 + 系统指标。

指标命名规范: 所有指标以 ``cost_control_`` 为前缀。

暴露的指标:
    HTTP 层 (instrumentator 自动):
      - cost_control_http_requests_total        (Counter, 按 method/path/status 分组)
      - cost_control_http_request_duration_seconds_bucket  (Histogram)
      - cost_control_http_requests_inprogress   (Gauge)

    业务层 (自定义):
      - cost_control_active_users               (Gauge, 当前活跃用户数)
      - cost_control_sessions_total             (Counter, 按 model/provider 分组)
      - cost_control_cost_rmb_total             (Counter, 按 model/provider 分组)
      - cost_control_budget_alerts_total        (Counter, 按 level 分组)
      - cost_control_organizations_total        (Gauge, 组织总数)

    系统层 (prometheus_client 内置 + 自定义):
      - process_cpu_seconds_total, process_resident_memory_bytes,
        process_open_fds, python_gc_* 等
      - cost_control_system_cpu_percent, cost_control_system_memory_mb
      - cost_control_system_disk_usage_pct, cost_control_system_disk_free_mb
      - cost_control_db_pool_used, cost_control_db_pool_size
"""

from __future__ import annotations

import contextlib
import logging
import threading
from typing import Any

from fastapi import FastAPI

try:
    import psutil as _psutil

    _PSUTIL_AVAILABLE = True
except ImportError:
    psutil: Any = None
    _PSUTIL_AVAILABLE = False

logger = logging.getLogger("cost_control.monitoring.prometheus")

# ── 指标前缀 ──────────────────────────────────────────────────────────────
METRICS_PREFIX = "cost_control"

# ── 业务指标 (模块级单例) ──────────────────────────────────────────────────

try:
    from prometheus_client import (
        PLATFORM_COLLECTOR,
        PROCESS_COLLECTOR,
        REGISTRY,
        Counter,
        Gauge,
    )

    # 注册进程/平台指标采集器 (prometheus_client 0.20+ 不再自动注册)
    try:
        REGISTRY.register(PROCESS_COLLECTOR)
        REGISTRY.register(PLATFORM_COLLECTOR)
    except ValueError:
        pass  # 已注册

    # 当前活跃用户数
    cost_control_active_users = Gauge(
        f"{METRICS_PREFIX}_active_users",
        "当前活跃用户数 (已登录且持有有效 token)",
    )

    # 会话总数 (按模型和提供商分组)
    cost_control_sessions_total = Counter(
        f"{METRICS_PREFIX}_sessions_total",
        "AI 会话总数",
        ["model", "provider"],
    )

    # 累计花费 (按模型和提供商分组)
    cost_control_cost_rmb_total = Counter(
        f"{METRICS_PREFIX}_cost_rmb_total",
        "累计花费 (RMB)",
        ["model", "provider"],
    )

    # 预算告警总数 (按级别分组)
    cost_control_budget_alerts_total = Counter(
        f"{METRICS_PREFIX}_budget_alerts_total",
        "预算告警总数",
        ["level"],
    )

    # 组织总数
    cost_control_organizations_total = Gauge(
        f"{METRICS_PREFIX}_organizations_total",
        "组织总数",
    )

    # ── 系统资源指标 ──────────────────────────────────────────────────────

    cost_control_system_cpu_percent = Gauge(
        f"{METRICS_PREFIX}_system_cpu_percent",
        "系统 CPU 使用率 (%)",
        ["core"],
    )

    cost_control_system_memory_mb = Gauge(
        f"{METRICS_PREFIX}_system_memory_mb",
        "系统内存 (MB)",
        ["type"],  # total / used / available
    )

    cost_control_system_disk_usage_pct = Gauge(
        f"{METRICS_PREFIX}_system_disk_usage_pct",
        "磁盘使用率 (%)",
        ["mountpoint"],
    )

    cost_control_system_disk_free_mb = Gauge(
        f"{METRICS_PREFIX}_system_disk_free_mb",
        "磁盘剩余空间 (MB)",
        ["mountpoint"],
    )

    cost_control_system_open_fds = Gauge(
        f"{METRICS_PREFIX}_system_open_fds",
        "进程打开的文件描述符数",
    )

    # ── 连接池指标 ────────────────────────────────────────────────────────

    cost_control_db_pool_size = Gauge(
        f"{METRICS_PREFIX}_db_pool_size",
        "数据库连接池大小",
    )

    cost_control_db_pool_checked_out = Gauge(
        f"{METRICS_PREFIX}_db_pool_checked_out",
        "数据库已借出连接数",
    )

    cost_control_redis_connected = Gauge(
        f"{METRICS_PREFIX}_redis_connected",
        "Redis 连接状态 (1=可用, 0=不可用)",
    )

    # ── 缓存指标 ────────────────────────────────────────────────────────────

    cost_control_cache_hits_total = Counter(
        f"{METRICS_PREFIX}_cache_hits_total",
        "缓存命中总数",
        ["tier"],  # L1 / L2
    )

    cost_control_cache_misses_total = Counter(
        f"{METRICS_PREFIX}_cache_misses_total",
        "缓存未命中总数",
        ["tier"],
    )

    cost_control_cache_l1_size = Gauge(
        f"{METRICS_PREFIX}_cache_l1_size",
        "L1 内存缓存当前条目数",
    )

    cost_control_cache_circuit_breaker_state = Gauge(
        f"{METRICS_PREFIX}_cache_circuit_breaker_state",
        "缓存熔断器状态 (0=CLOSED, 1=OPEN, 2=HALF_OPEN)",
    )

    _METRICS_AVAILABLE = True
except ImportError:
    _METRICS_AVAILABLE = False
    # 占位对象 — 当 prometheus_client 未安装时, 所有操作静默 no-op
    cost_control_active_users: Any = None  # type: ignore[no-redef]
    cost_control_sessions_total: Any = None  # type: ignore[no-redef]
    cost_control_cost_rmb_total: Any = None  # type: ignore[no-redef]
    cost_control_budget_alerts_total: Any = None  # type: ignore[no-redef]
    cost_control_organizations_total: Any = None  # type: ignore[no-redef]
    cost_control_system_cpu_percent: Any = None  # type: ignore[no-redef]
    cost_control_system_memory_mb: Any = None  # type: ignore[no-redef]
    cost_control_system_disk_usage_pct: Any = None  # type: ignore[no-redef]
    cost_control_system_disk_free_mb: Any = None  # type: ignore[no-redef]
    cost_control_system_open_fds: Any = None  # type: ignore[no-redef]
    cost_control_db_pool_size: Any = None  # type: ignore[no-redef]
    cost_control_db_pool_checked_out: Any = None  # type: ignore[no-redef]
    cost_control_redis_connected: Any = None  # type: ignore[no-redef]
    cost_control_cache_hits_total: Any = None  # type: ignore[no-redef]
    cost_control_cache_misses_total: Any = None  # type: ignore[no-redef]
    cost_control_cache_l1_size: Any = None  # type: ignore[no-redef]
    cost_control_cache_circuit_breaker_state: Any = None  # type: ignore[no-redef]
    REGISTRY: Any = None  # type: ignore[no-redef]
# ── Instrumentator 全局单例 ──────────────────────────────────────────────

_instrumentator: Any = None
_system_collector_started: bool = False
_system_collector_lock = threading.Lock()


def _collect_system_metrics() -> None:
    """Collect system resource metrics and update Prometheus gauges.

    Uses psutil for CPU, memory, disk, and open file descriptor metrics.
    Called periodically by a background thread. Silently skips if psutil
    is not installed.
    """
    if not _METRICS_AVAILABLE or not _PSUTIL_AVAILABLE:
        return

    try:
        # CPU
        cpu_percents = _psutil.cpu_percent(interval=0.5, percpu=True)
        for i, pct in enumerate(cpu_percents):
            cost_control_system_cpu_percent.labels(core=str(i)).set(pct)

        # Memory
        mem = _psutil.virtual_memory()
        cost_control_system_memory_mb.labels(type="total").set(mem.total / 1024 / 1024)
        cost_control_system_memory_mb.labels(type="used").set(mem.used / 1024 / 1024)
        cost_control_system_memory_mb.labels(type="available").set(mem.available / 1024 / 1024)

        # Disk
        for part in _psutil.disk_partitions():
            try:
                usage = _psutil.disk_usage(part.mountpoint)
                mp = part.mountpoint
                cost_control_system_disk_usage_pct.labels(mountpoint=mp).set(usage.percent)
                cost_control_system_disk_free_mb.labels(mountpoint=mp).set(usage.free / 1024 / 1024)
            except (PermissionError, OSError):
                pass

        # Open FDs (Unix only)
        try:
            proc = _psutil.Process()
            cost_control_system_open_fds.set(proc.num_fds())
        except AttributeError:
            pass
    except Exception:
        logger.debug("系统指标采集失败", exc_info=True)


def _update_db_pool_metrics(db_pool: Any) -> None:
    """Update database connection pool gauges from a SQLAlchemy pool."""
    if not _METRICS_AVAILABLE or db_pool is None:
        return
    try:
        cost_control_db_pool_size.set(getattr(db_pool, "size", lambda: 0)())
        cost_control_db_pool_checked_out.set(getattr(db_pool, "checkedout", lambda: 0)())
    except Exception:
        pass


def _start_system_collector(interval: float = 15.0) -> None:
    """Start a background thread that periodically updates system metrics."""
    global _system_collector_started
    with _system_collector_lock:
        if _system_collector_started:
            return
        _system_collector_started = True

    def _loop() -> None:
        import time
        while True:
            time.sleep(interval)
            with contextlib.suppress(Exception):
                _collect_system_metrics()

    t = threading.Thread(target=_loop, daemon=True, name="prometheus-sys-collector")
    t.start()
    logger.info("系统指标采集器已启动（间隔=%.1fs）", interval)


def _http_metrics_registered() -> bool:
    """检查全局 REGISTRY 中是否已存在 HTTP 层指标 (由 instrumentator 创建)。"""
    try:
        from prometheus_client import REGISTRY as _REG
        inprogress_name = f"{METRICS_PREFIX}_http_requests_inprogress"
        return any(inprogress_name in names for names in _REG._collector_to_names.values())
    except Exception:
        return False



def _expose_metrics_from_global_registry(app: FastAPI) -> None:
    """手动向当前 app 注册 /metrics 端点, 读取全局 REGISTRY。

    当 instrumentator 因指标名冲突无法注册时使用此回退方案。
    HTTP 中间件不会添加到新 app, 但历史指标仍可通过 /metrics 访问。
    """
    from fastapi.responses import PlainTextResponse

    @app.get("/metrics", include_in_schema=False)
    async def _metrics_fallback():
        from prometheus_client import REGISTRY, generate_latest
        return PlainTextResponse(generate_latest(REGISTRY), media_type="text/plain")


def _patch_instrumentator_routing() -> None:
    """修复 prometheus_fastapi_instrumentator 与 FastAPI >=0.136 的兼容性。

    FastAPI 内部路由列表包含 ``_IncludedRouter`` 对象 (路由挂载代理),
    它没有 ``path`` 属性。原版 routing._get_route_name 直接访问
    ``route.path`` 导致 AttributeError。

    用加强版 _get_route_name 替换 — 遇到 _IncludedRouter 对象时安全跳过。
    """
    try:
        from prometheus_fastapi_instrumentator import routing

        _original_get_route_name = routing._get_route_name

        def _safe_get_route_name(scope, routes, root_path=""):
            nonlocal _original_get_route_name
            try:
                return _original_get_route_name(scope, routes, root_path)
            except AttributeError:
                # _IncludedRouter 没有 path 属性 — 手动搜索匹配的 Route
                path_with_params = scope.get("path", "")
                for route in routes:
                    # 跳过 _IncludedRouter 等特殊对象
                    if not hasattr(route, "path"):
                        continue
                    match, child_scope = route.matches(scope)
                    if match == 2:  # Match.FULL
                        return route.path if route.path else root_path
                # 如果找不到匹配的 Route, 回退到原始路径
                return path_with_params

        routing._get_route_name = _safe_get_route_name
        logger.debug("prometheus_fastapi_instrumentator 路由已打补丁以兼容 FastAPI 0.136+")
    except Exception:
        logger.debug("跳过 instrumentator routing monkeypatch", exc_info=True)


def setup_prometheus(app: FastAPI, settings: dict[str, Any]) -> bool:
    """在 FastAPI 应用上安装 Prometheus 指标采集。

    使用 ``prometheus-fastapi-instrumentator`` 自动注册:
      - HTTP 请求计数器 + 延迟直方图 + 进行中请求 Gauge
      - ``/metrics`` 端点 (Prometheus 文本格式)

    Args:
        app: FastAPI 应用实例。
        settings: 完整或 monitoring 子树配置。

    Returns:
        ``True`` 表示安装成功, ``False`` 表示跳过或失败。
    """
    global _instrumentator

    if not _METRICS_AVAILABLE:
        logger.warning("prometheus_client 未安装，跳过 Prometheus 初始化")
        return False

    mon_cfg: dict[str, Any] = settings.get("monitoring", settings)
    prom_cfg: dict[str, Any] = mon_cfg.get("prometheus", {})
    if not prom_cfg.get("enabled", True):
        logger.info("Prometheus 指标采集已禁用 (monitoring.prometheus.enabled=false)")
        return False

    # 修复 prometheus_fastapi_instrumentator 与 FastAPI >=0.136 的兼容性问题
    _patch_instrumentator_routing()

    try:
        from prometheus_fastapi_instrumentator import Instrumentator

        # 如果全局 REGISTRY 中已有 HTTP 指标 (另一 app 实例已注册), 跳过 instrument()
        # 直接使用回退方案 — 避免 middleware 实例化时 Gauge 重复注册
        if _http_metrics_registered():
            logger.info(
                "HTTP 指标已存在于全局 REGISTRY, 使用 /metrics 回退方案"
            )
            _expose_metrics_from_global_registry(app)
            return True

        _instrumentator = Instrumentator(
            should_group_status_codes=True,
            should_ignore_untemplated=True,
            should_instrument_requests_inprogress=True,
            excluded_handlers=[
                r".*admin.*",
                r"/health",
                r"/api/v1/theme/.*",
            ],
            inprogress_name=f"{METRICS_PREFIX}_http_requests_inprogress",
            inprogress_labels=True,
        )

        # 添加自定义延迟分桶 (覆盖默认桶, 更适合 API 场景)
        from prometheus_fastapi_instrumentator.metrics import latency
        _instrumentator.add(
            latency(
                buckets=(
                    0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5,
                    1, 2.5, 5, 10, 30, 60, float("inf"),
                ),
                metric_name=f"{METRICS_PREFIX}_http_request_duration_seconds",
            )
        )

        # 注册到 FastAPI 应用 — 自动添加 /metrics 端点 + HTTP 中间件
        _instrumentator.instrument(app).expose(app)

        logger.info(
            "Prometheus 指标已启用 (路径=/metrics, HTTP 指标前缀=%s)",
            METRICS_PREFIX,
        )
        _start_system_collector()
        return True
    except ValueError as exc:
        # 指标重复注册 — 使用全局 REGISTRY 手动暴露 /metrics 端点
        logger.warning(
            "Prometheus 指标重复注册, 使用全局 REGISTRY 暴露 /metrics: %s", exc,
        )
        _expose_metrics_from_global_registry(app)
        return True
    except Exception:
        logger.exception("Prometheus 初始化失败，继续无指标运行")
        return False

def get_instrumentator() -> Any:
    """获取 Prometheus instrumentator 单例 (可能为 None)。"""
    return _instrumentator
