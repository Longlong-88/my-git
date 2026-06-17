"""缓存监控、健康检查和失效端点的 Pydantic v2 模型。"""

from __future__ import annotations

from pydantic import BaseModel, Field


class TagStats(BaseModel):
    """Per-tag cache statistics."""

    tag: str
    hit_count: int = 0
    miss_count: int = 0
    entry_count: int = 0
    hit_rate: float = 0.0


class CacheStats(BaseModel):
    """Aggregated cache metrics for the monitoring dashboard."""

    l1_size: int = Field(0, description="Current L1 (in-process) entry count")
    l1_max_size: int = Field(1024, description="L1 capacity ceiling")
    l1_hit_rate: float = Field(0.0, ge=0.0, le=1.0)
    l2_available: bool = Field(False, description="Redis connection is healthy")
    l2_hit_rate: float = Field(0.0, ge=0.0, le=1.0)
    redis_connected: bool = False
    redis_pool_size: int = 0
    redis_pool_idle: int = 0
    overall_hit_rate: float = Field(0.0, ge=0.0, le=1.0)
    total_hits: int = 0
    total_misses: int = 0
    avg_latency_ms: float = 0.0
    p50_latency_ms: float = 0.0
    p95_latency_ms: float = 0.0
    p99_latency_ms: float = 0.0
    per_tag: list[TagStats] = Field(default_factory=list)


class InvalidationRequest(BaseModel):
    """Request payload for targeted cache invalidation."""

    tag: str | None = Field(None, description="Tag to invalidate (all tagged entries)")
    pattern: str | None = Field(None, description="Key pattern to invalidate (fnmatch glob)")


class InvalidationResult(BaseModel):
    """Result of a cache invalidation operation."""

    tag: str | None = None
    pattern: str | None = None
    l1_removed: int = 0
    l2_removed: int = 0
    total_removed: int = 0


class CacheHealthResponse(BaseModel):
    """Health check response for the cache subsystem."""

    status: str = Field(..., description="One of: healthy, degraded, unavailable")
    l1_healthy: bool = True
    l2_healthy: bool | None = None
    l2_enabled: bool = False
    message: str = ""
