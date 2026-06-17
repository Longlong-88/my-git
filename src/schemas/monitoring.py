"""监控/健康检查端点的 Pydantic v2 模型。"""

from pydantic import BaseModel, Field


class DependencyCheck(BaseModel):
    """Status of an individual dependency."""
    name: str = Field(description="Dependency name (e.g. database, redis)")
    healthy: bool
    latency_ms: float | None = Field(default=None, description="Check latency in ms")
    detail: str | None = Field(default=None)


class DeepHealthResponse(BaseModel):
    """Detailed health check with dependency status and uptime."""
    status: str = Field("ok", description="'ok' or 'degraded' or 'down'")
    version: str = Field(default="1.0.0")
    uptime_seconds: float | None = Field(default=None)
    dependencies: list[DependencyCheck] = Field(default_factory=list)
    migrations_pending: int = Field(default=0, description="Number of pending migrations")
    disk_free_mb: float | None = Field(default=None)
    environment: str = Field(default="production")


class HealthResponse(BaseModel):
    """Root-level health check response."""
    status: str = Field("ok", description="'ok' or 'degraded'")
    version: str = Field(default="1.0.0")
    db_connected: bool = Field(default=True)
    uptime_hours: float | None = Field(default=None)


class PrometheusInfo(BaseModel):
    """Prometheus metrics subsystem status."""
    status: str = "not_configured"
    enabled: bool
    metrics_available: bool
    metrics_port: int = 9090
    metrics_path: str = "/metrics"


class SentryInfo(BaseModel):
    """Sentry error tracking subsystem status."""
    status: str = "not_configured"
    enabled: bool
    initialized: bool
    environment: str = "development"
    dsn_configured: bool = False


class GrafanaInfo(BaseModel):
    """Grafana dashboard subsystem status."""
    status: str = "not_configured"
    dashboard_dir: str = "config/grafana/dashboards/"
    dashboards_count: int = 0


class MonitoringStatusResponse(BaseModel):
    """Aggregated monitoring subsystem status for the dashboard."""
    health: HealthResponse = Field(serialization_alias="database")
    prometheus: PrometheusInfo
    sentry: SentryInfo
    grafana: GrafanaInfo
    api_version: str = "1.0.0"
