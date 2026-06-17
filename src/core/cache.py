"""双层缓存：L1（内存 LRU）+ L2（Redis），配置驱动。

读取 config/settings.yaml（合并环境变量覆盖）。
开发环境：L2 默认禁用（settings.dev.yaml）。
预发/生产环境：L2 Redis 启用。

Usage::

    from src.core.cache import get_cache_manager

    cache = get_cache_manager()
    cache.set("key", value, ttl=300)
    value = cache.get("key")
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import logging
import random
import threading
import time
from collections import OrderedDict
from collections.abc import Callable
from typing import Any

logger = logging.getLogger("cost_control.cache")

# ── Sentinel value for null caching (penetration prevention) ──────────────
_NULL_SENTINEL = "__CACHE_NULL__"


class _L1MemoryCache:
    """LRU in-memory cache with TTL."""

    def __init__(self, max_size: int = 1024, default_ttl: int = 300):
        self._max_size = max_size
        self._default_ttl = default_ttl
        self._store: OrderedDict[str, tuple[float, Any]] = OrderedDict()

    def get(self, key: str) -> Any | None:
        entry = self._store.get(key)
        if entry is None:
            return None
        expires_at, value = entry
        if time.monotonic() > expires_at:
            del self._store[key]
            return None
        self._store.move_to_end(key)
        return value

    def set(self, key: str, value: Any, ttl: int | None = None) -> None:
        ttl = ttl or self._default_ttl
        expires_at = time.monotonic() + ttl
        self._store[key] = (expires_at, value)
        self._store.move_to_end(key)
        self._evict()

    def delete(self, key: str) -> None:
        self._store.pop(key, None)

    def clear(self) -> None:
        self._store.clear()

    def _evict(self) -> None:
        while len(self._store) > self._max_size:
            self._store.popitem(last=False)

    @property
    def size(self) -> int:
        return len(self._store)

    @property
    def max_size(self) -> int:
        return self._max_size


class _L2RedisCache:
    """Redis-backed cache with connection pooling and fallback."""

    def __init__(
        self,
        url: str = "",
        host: str = "localhost",
        port: int = 6379,
        db: int = 0,
        password: str = "",
        ssl: bool = False,
        default_ttl: int = 3600,
        pool_size: int = 10,
        timeout: int = 5,
        retry_max: int = 3,
    ):
        self._url = url
        self._host = host
        self._port = port
        self._db_num = db
        self._password = password
        self._ssl = ssl
        self._default_ttl = default_ttl
        self._pool_size = pool_size
        self._timeout = timeout
        self._retry_max = retry_max
        self._client: Any = None
        self._available = False

    def _ensure_client(self):
        if self._client is not None:
            return
        try:
            import redis as _redis

            if self._url:
                self._client = _redis.from_url(
                    self._url,
                    socket_connect_timeout=self._timeout,
                    socket_keepalive=True,
                    max_connections=self._pool_size,
                    retry_on_error=[ConnectionError, TimeoutError],
                )
            else:
                self._client = _redis.Redis(
                    host=self._host,
                    port=self._port,
                    db=self._db_num,
                    password=self._password or None,
                    ssl=self._ssl,
                    socket_connect_timeout=self._timeout,
                    socket_keepalive=True,
                    max_connections=self._pool_size,
                    retry_on_error=[ConnectionError, TimeoutError],
                )
            self._client.ping()
            self._available = True
            logger.info(
                "Redis 已连接：%s:%d/%d",
                self._host, self._port, self._db_num,
            )
        except ImportError:
            logger.warning("redis-py 未安装，L2 缓存已禁用")
        except Exception as exc:
            logger.warning("Redis 不可用（%s:%d）：%s", self._host, self._port, exc)
            self._client = None
            self._available = False

    def get(self, key: str) -> Any | None:
        if not self._client:
            self._ensure_client()
        if not self._available or self._client is None:
            return None
        for attempt in range(self._retry_max):
            try:
                raw = self._client.get(key)
                if raw is None:
                    return None
                return json.loads(raw)
            except Exception:
                if attempt == self._retry_max - 1:
                    logger.debug("Redis GET 在 %d 次重试后失败", self._retry_max)
                    return None
        return None

    def set(self, key: str, value: Any, ttl: int | None = None) -> None:
        if not self._client:
            self._ensure_client()
        if not self._available or self._client is None:
            return
        ttl = ttl or self._default_ttl
        try:
            self._client.setex(key, ttl, json.dumps(value))
        except Exception:
            logger.debug("Redis SET 失败", exc_info=True)

    def delete(self, key: str) -> None:
        if not self._available or self._client is None:
            return
        with contextlib.suppress(Exception):
            self._client.delete(key)

    @property
    def available(self) -> bool:
        if self._client is None:
            self._ensure_client()
        return self._available

    def health_check(self) -> dict:
        if self._client is None:
            self._ensure_client()
        result = {
            "available": self._available,
            "host": f"{self._host}:{self._port}",
            "db": self._db_num,
        }
        if self._available and self._client:
            try:
                result["latency_ms"] = round(self._client.ping() * 1000, 2)
                result["connected_clients"] = self._client.info().get("connected_clients", "N/A")
            except Exception:
                result["available"] = False
        return result


class CircuitBreaker:
    """Circuit breaker for Redis — prevents cascading failures when Redis is down.

    States: CLOSED (normal) → OPEN (failing) → HALF_OPEN (testing recovery)
    After ``failure_threshold`` consecutive failures, the breaker opens for
    ``recovery_timeout`` seconds before trying a single probe request.
    """

    def __init__(
        self,
        failure_threshold: int = 5,
        recovery_timeout: float = 30.0,
    ):
        self._failure_threshold = failure_threshold
        self._recovery_timeout = recovery_timeout
        self._failure_count = 0
        self._last_failure_time: float = 0.0
        self._state = "CLOSED"  # CLOSED | OPEN | HALF_OPEN

    @property
    def is_open(self) -> bool:
        if self._state == "CLOSED":
            return False
        if self._state == "OPEN":
            if time.monotonic() - self._last_failure_time >= self._recovery_timeout:
                self._state = "HALF_OPEN"
                logger.debug("熔断器 -> 半开（探测中）")
                return False
            return True
        # HALF_OPEN — allow one probe
        return False

    def record_success(self) -> None:
        if self._state != "CLOSED":
            logger.info("熔断器 -> 已关闭（已恢复）")
        self._state = "CLOSED"
        self._failure_count = 0

    def record_failure(self) -> None:
        self._failure_count += 1
        self._last_failure_time = time.monotonic()
        if self._failure_count >= self._failure_threshold:
            if self._state != "OPEN":
                logger.warning(
                    "熔断器 -> 已断开（%d 次连续失败）",
                    self._failure_count,
                )
            self._state = "OPEN"


class CacheManager:
    """Two-tier cache: L1 (fast, local) → L2 (shared, Redis).

    Protection mechanisms:
      - Penetration: null-value caching with short TTL (30s default)
      - Avalanche: TTL random jitter (±20% spread)
      - Breakdown: per-key mutex lock prevents stampede on hot key misses
    """

    def __init__(self, config: dict | None = None):
        cfg = config or {}
        l1_cfg = cfg.get("l1", {})
        l2_cfg = cfg.get("l2", {})

        self._l1 = _L1MemoryCache(
            max_size=l1_cfg.get("max_size", 1024),
            default_ttl=l1_cfg.get("default_ttl_seconds", 300),
        )
        self._l2_enabled = l2_cfg.get("enabled", False)
        self._l2: _L2RedisCache | None
        if self._l2_enabled:
            self._l2 = _L2RedisCache(
                url=l2_cfg.get("url", ""),
                host=l2_cfg.get("host", "localhost"),
                port=l2_cfg.get("port", 6379),
                db=l2_cfg.get("db", 0),
                password=l2_cfg.get("password", ""),
                ssl=l2_cfg.get("ssl", False),
                default_ttl=l2_cfg.get("default_ttl_seconds", 3600),
                pool_size=l2_cfg.get("connection_pool_size", 10),
                timeout=l2_cfg.get("connection_timeout_seconds", 5),
                retry_max=l2_cfg.get("retry_max_attempts", 3),
            )
        else:
            self._l2 = None

        # ── Circuit breaker for Redis degradation ──────────────────────
        cb_cfg = cfg.get("circuit_breaker", {})
        self._breaker = CircuitBreaker(
            failure_threshold=cb_cfg.get("failure_threshold", 5),
            recovery_timeout=cb_cfg.get("recovery_timeout_seconds", 30),
        )

        # ── Breakdown protection: per-key locks ──────────────────────────
        self._locks: dict[str, threading.Lock] = {}
        self._locks_lock = threading.Lock()
        self._null_ttl = cfg.get("null_cache_ttl_seconds", 30)
        self._jitter_pct = cfg.get("ttl_jitter_pct", 0.2)

    def _get_lock(self, key: str) -> threading.Lock:
        """Get or create a per-key mutex for breakdown protection."""
        with self._locks_lock:
            if key not in self._locks:
                self._locks[key] = threading.Lock()
            return self._locks[key]

    def _with_jitter(self, ttl: int) -> int:
        """Add random jitter to TTL to prevent cache avalanche."""
        if self._jitter_pct <= 0:
            return ttl
        offset = int(ttl * self._jitter_pct * (random.random() * 2 - 1))
        return max(1, ttl + offset)

    def get(self, key: str) -> Any | None:
        value = self._l1.get(key)
        if value is not None:
            if value == _NULL_SENTINEL:
                return None
            return value
        if self._l2 is not None and not self._breaker.is_open:
            try:
                value = self._l2.get(key)
                self._breaker.record_success()
            except Exception:
                self._breaker.record_failure()
                value = None
            if value is not None:
                if value == _NULL_SENTINEL:
                    self._l1.set(key, _NULL_SENTINEL, self._null_ttl)
                    return None
                self._l1.set(key, value)
        return value

    def set(self, key: str, value: Any, ttl: int | None = None) -> None:
        if ttl is not None:
            ttl = self._with_jitter(ttl)
        self._l1.set(key, value, ttl)
        if self._l2 is not None and not self._breaker.is_open:
            try:
                self._l2.set(key, value, ttl)
                self._breaker.record_success()
            except Exception:
                self._breaker.record_failure()

    def set_null(self, key: str, ttl: int | None = None) -> None:
        """Cache a null/empty result to prevent cache penetration."""
        null_ttl = ttl or self._null_ttl
        self._l1.set(key, _NULL_SENTINEL, null_ttl)
        if self._l2 is not None:
            self._l2.set(key, _NULL_SENTINEL, null_ttl)

    def get_or_set(
        self, key: str, factory: Callable[[], Any], ttl: int | None = None,
    ) -> Any | None:
        """Get from cache, or compute via factory with breakdown protection.

        Uses per-key mutex to ensure only one thread computes the value
        on a cache miss (breakdown/stampede protection).
        """
        value = self.get(key)
        if value is not None:
            return value

        lock = self._get_lock(key)
        with lock:
            # Double-check after acquiring lock
            value = self.get(key)
            if value is not None:
                return value
            try:
                value = factory()
            except Exception:
                logger.exception("缓存工厂对键 %s 失败", key)
                self.set_null(key)
                return None

            if value is None:
                self.set_null(key)
            else:
                self.set(key, value, ttl)
        return value

    def delete(self, key: str) -> None:
        self._l1.delete(key)
        if self._l2 is not None:
            self._l2.delete(key)

    def warmup(self, keys: list[str]) -> int:
        loaded = 0
        for key in keys:
            try:
                value = self._l1.get(key)
                if value is not None:
                    loaded += 1
                    continue
                if self._l2 is not None and not self._breaker.is_open:
                    value = self._l2.get(key)
                    if value is not None:
                        self._l1.set(key, value)
                        loaded += 1
            except Exception:
                logger.debug("缓存预热对键 %s 失败", key, exc_info=True)
        if loaded > 0:
            logger.info("缓存预热：%d/%d 个键已加载", loaded, len(keys))
        return loaded

    def health_check(self) -> dict:
        result = {
            "l1": {"size": self._l1.size, "max_size": self._l1.max_size},
            "l2": {"enabled": self._l2_enabled},
        }
        if self._l2 is not None:
            result["l2"].update(self._l2.health_check())
        result["protections"] = {
            "null_cache_ttl_s": self._null_ttl,
            "ttl_jitter_pct": self._jitter_pct,
            "active_locks": len(self._locks),
        }
        return result

    @staticmethod
    def make_key(*parts: str) -> str:
        raw = ":".join(parts)
        if len(raw) <= 128:
            return raw
        return raw[:120] + hashlib.sha256(raw.encode()).hexdigest()[:8]


# ── Module-level singleton ────────────────────────────────────────────────
_cache_manager: CacheManager | None = None


def get_cache_manager(config: dict | None = None) -> CacheManager:
    global _cache_manager
    if _cache_manager is None:
        if config is None:
            from src.analysis.settings_loader import load_settings
            settings = load_settings()
            config = settings.get("cache", {})
        _cache_manager = CacheManager(config)
    return _cache_manager


def reset_cache_manager() -> None:
    global _cache_manager
    _cache_manager = None
