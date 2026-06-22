"""监控端点 — 健康检查、Prometheus/Sentry/Grafana 状态、SLO 指标。"""

import os
import time
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Query

from src.analysis.settings_loader import get_monitoring_config
from src.api.dependencies import get_current_user
from src.core.database import get_db
from src.core.rate_limiter import rate_limit
from src.core.structured_logging import get_structured_logger
from src.data.queries import (
    get_latency_stats_by_model,
    get_slo_freshness,
    get_slo_latency_durations,
    get_slo_session_counts,
    get_slow_sessions,
)
from src.monitoring.prometheus import _METRICS_AVAILABLE
from src.monitoring.sentry import is_sentry_ready
from src.schemas.monitoring import (
    DeepHealthResponse,
    DependencyCheck,
    GrafanaInfo,
    HealthResponse,
    MonitoringStatusResponse,
    PrometheusInfo,
    SentryInfo,
)

router = APIRouter()
logger = get_structured_logger("monitoring")

_START_TIME = datetime.now(UTC)


@router.get("/monitoring/status", response_model=MonitoringStatusResponse)
def monitoring_status(db=Depends(get_db), current_user=Depends(get_current_user), _rate: None = Depends(rate_limit("monitoring"))):
    """Return aggregated monitoring subsystem status.

    Used by the dashboard monitoring page to show system health,
    Prometheus metrics availability, Sentry status, and Grafana links.
    """
    uptime_s = (datetime.now(UTC) - _START_TIME).total_seconds()

    # Health
    try:
        db.execute("SELECT 1")
        db_connected = True
    except Exception:
        db_connected = False

    health = HealthResponse(
        status="ok" if db_connected else "degraded",
        db_connected=db_connected,
        uptime_hours=round(uptime_s / 3600, 2),
    )

    # Prometheus
    mon_cfg = get_monitoring_config()
    prom_cfg = mon_cfg.get("prometheus", {})
    prometheus = PrometheusInfo(
        status="connected" if _METRICS_AVAILABLE else "not_configured",
        enabled=prom_cfg.get("enabled", True),
        metrics_available=_METRICS_AVAILABLE,
        metrics_port=prom_cfg.get("metrics_port", 9090),
        metrics_path="/metrics",
    )

    # Sentry
    sentry_cfg = mon_cfg.get("sentry", {})
    sentry_ready = is_sentry_ready()
    sentry = SentryInfo(
        status="connected" if sentry_ready else ("not_configured" if not sentry_cfg.get("enabled") else "disconnected"),
        enabled=sentry_cfg.get("enabled", False),
        initialized=sentry_ready,
        environment=str(sentry_cfg.get("environment", "development")),
        dsn_configured=bool(sentry_cfg.get("dsn", "")),
    )

    # Grafana
    grafana_cfg = mon_cfg.get("grafana", {})
    dashboard_dir = str(grafana_cfg.get("dashboard_dir", "config/grafana/dashboards/"))
    dashboards_count = 0
    if os.path.isdir(dashboard_dir):
        dashboards_count = len(
            [f for f in os.listdir(dashboard_dir) if f.endswith(".json")]
        )
    grafana = GrafanaInfo(
        status="connected" if dashboards_count > 0 else "not_configured",
        dashboard_dir=dashboard_dir,
        dashboards_count=dashboards_count,
    )

    return MonitoringStatusResponse(
        health=health,
        prometheus=prometheus,
        sentry=sentry,
        grafana=grafana,
    )


@router.get("/monitoring/health", response_model=DeepHealthResponse)
def deep_health(db=Depends(get_db), _rate: None = Depends(rate_limit("monitoring"))):
    """Deep health check — all dependencies, migrations, disk space."""
    deps: list[DependencyCheck] = []
    uptime_s = (datetime.now(UTC) - _START_TIME).total_seconds()

    # Database check with latency
    db_ok = True
    db_latency = None
    try:
        t0 = time.perf_counter()
        db.execute("SELECT 1")
        db_latency = round((time.perf_counter() - t0) * 1000, 2)
    except Exception:
        db_ok = False
    deps.append(DependencyCheck(
        name="database",
        healthy=db_ok,
        latency_ms=db_latency,
        detail="connected" if db_ok else "unreachable",
    ))

    # Redis check (optional)
    redis_ok = False
    redis_latency = None
    try:
        mon_cfg = get_monitoring_config()
        cache_cfg = mon_cfg.get("cache", {})
        l2 = cache_cfg.get("l2", {})
        if l2.get("enabled") and l2.get("url"):
            import redis
            t0 = time.perf_counter()
            r = redis.Redis.from_url(l2["url"], socket_connect_timeout=2)
            r.ping()
            redis_latency = round((time.perf_counter() - t0) * 1000, 2)
            redis_ok = True
            r.close()
        else:
            deps.append(DependencyCheck(name="redis", healthy=True, detail="not configured"))
    except Exception:
        pass
    if redis_latency is not None or not any(d.name == "redis" for d in deps):
        deps.append(DependencyCheck(
            name="redis",
            healthy=redis_ok,
            latency_ms=redis_latency,
            detail="connected" if redis_ok else "not configured",
        ))

    # Migrations check
    migrations_pending = 0
    try:
        from pathlib import Path

        from alembic.config import Config
        from alembic.runtime.migration import MigrationContext
        from alembic.script import ScriptDirectory

        _project_root = Path(__file__).resolve().parent.parent.parent.parent
        alembic_cfg = Config(str(_project_root / "alembic.ini"))
        script = ScriptDirectory.from_config(alembic_cfg)
        heads = script.get_heads()
        conn = db._engine.connect()
        ctx = MigrationContext.configure(conn)
        current = ctx.get_current_heads()
        conn.close()
        migrations_pending = len([h for h in heads if h not in current])
    except Exception:
        migrations_pending = -1

    # Disk space
    disk_free = None
    try:
        import shutil
        usage = shutil.disk_usage(os.getcwd())
        disk_free = round(usage.free / (1024 * 1024), 1)
    except Exception:
        pass

    # Overall status
    critical_deps = [d for d in deps if d.name == "database"]
    if all(d.healthy for d in critical_deps) and migrations_pending == 0:
        overall = "ok"
    elif all(d.healthy for d in critical_deps):
        overall = "degraded"
        logger.warning("健康检查降级（migrations_pending=%d）", migrations_pending)
    else:
        overall = "down"
        logger.error("健康检查宕机（db_healthy=%s）", all(d.healthy for d in critical_deps))

    return DeepHealthResponse(
        status=overall,
        uptime_seconds=round(uptime_s, 1),
        dependencies=deps,
        migrations_pending=migrations_pending,
        disk_free_mb=disk_free,
        environment=os.environ.get("COST_CONTROL_ENV", "production"),
    )


# ═══════════════════════════════════════════════════════════════════════════════
# SLO / SLI Endpoint
# ═══════════════════════════════════════════════════════════════════════════════


@router.get("/monitoring/slo")
def api_slo_status(
    window_days: int = Query(7, ge=1, le=30, description="Evaluation window in days"),
    db=Depends(get_db),
    current_user=Depends(get_current_user),
    _rate: None = Depends(rate_limit("monitoring")),
):
    """Return SLO attainment for defined service-level indicators.

    SLIs tracked:
    - **availability**: ratio of non-5xx responses (target: 99.9%)
    - **latency_p95**: p95 request latency in ms (target: < 1000ms)
    - **freshness**: ratio of sessions with data within last 24h (target: 99%)
    """
    mon_cfg = get_monitoring_config()
    slo_cfg = mon_cfg.get("slo", {})

    targets = {
        "availability": slo_cfg.get("availability_target", 0.999),
        "latency_p95_ms": slo_cfg.get("latency_p95_target_ms", 1000),
        "freshness": slo_cfg.get("freshness_target", 0.99),
    }

    # ── Availability: error rate ──
    counts = get_slo_session_counts(db, window_days)
    total, errors = counts["total"], counts["errors"]
    availability = 1.0 if total == 0 else round(1 - errors / total, 5)

    # ── Latency p95: from cost summaries ──
    durations = get_slo_latency_durations(db, window_days)
    p95_latency = None
    if durations:
        idx = int(len(durations) * 0.95)
        p95_latency = round(durations[min(idx, len(durations) - 1)] * 60 * 1000, 0)

    # ── Freshness: sessions with cost data within 24h ──
    freshness_counts = get_slo_freshness(db, window_days)
    fresh_cnt = freshness_counts["fresh"]
    total_active_cnt = freshness_counts["total_active"]
    freshness = (
        1.0 if not total_active_cnt
        else round(fresh_cnt / total_active_cnt, 5)
    )

    # ── SLO attainment ──
    slos = [
        {
            "indicator": "availability",
            "current": availability,
            "target": targets["availability"],
            "met": availability >= targets["availability"],
            "unit": "ratio",
        },
        {
            "indicator": "latency_p95",
            "current": p95_latency or 0,
            "target": targets["latency_p95_ms"],
            "met": (p95_latency or 0) <= targets["latency_p95_ms"],
            "unit": "ms",
        },
        {
            "indicator": "freshness",
            "current": freshness,
            "target": targets["freshness"],
            "met": freshness >= targets["freshness"],
            "unit": "ratio",
        },
    ]

    all_met = all(s["met"] for s in slos)
    worst = min(slos, key=lambda s: s["current"] / max(s["target"], 0.001))

    return {
        "overall": "compliant" if all_met else "violation",
        "worst_indicator": worst["indicator"],
        "slos": slos,
        "window_days": window_days,
        "error_budget_remaining": format(
            max(0, (1 - targets["availability"]) * total - errors), ".0f",
        ),
    }


# ═══════════════════════════════════════════════════════════════════════════════
# Slow Query / Latency Analysis
# ═══════════════════════════════════════════════════════════════════════════════


@router.get("/monitoring/slow-sessions")
def api_slow_sessions(
    min_duration_minutes: float = Query(5.0, ge=0.5, description="Minimum session duration (minutes)"),
    limit: int = Query(20, ge=1, le=100),
    db=Depends(get_db),
    current_user=Depends(get_current_user),
    _rate: None = Depends(rate_limit("monitoring")),
):
    """List sessions with unusually long duration, ordered by duration descending."""
    rows = get_slow_sessions(db, min_duration_minutes, limit)
    return {
        "data": rows,
        "threshold_minutes": min_duration_minutes,
        "count": len(rows),
    }


@router.get("/monitoring/latency-stats")
def api_latency_stats(
    days: int = Query(7, ge=1, le=90),
    db=Depends(get_db),
    current_user=Depends(get_current_user),
    _rate: None = Depends(rate_limit("monitoring")),
):
    """Return duration percentile statistics grouped by model."""
    model_stats = get_latency_stats_by_model(db, days)
    return {"data": model_stats, "days": days}
