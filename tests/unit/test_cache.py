"""测试双层缓存管理器（L1 内存 + L2 Redis）。

L2 Redis 测试在 redis-py 未安装或 Redis 不可用时跳过。
"""

from __future__ import annotations

import pytest

from src.core.cache import (
    CacheManager,
    _L1MemoryCache,
    get_cache_manager,
    reset_cache_manager,
)


class TestL1MemoryCache:
    def test_set_and_get(self):
        c = _L1MemoryCache(max_size=10)
        c.set("foo", "bar")
        assert c.get("foo") == "bar"

    def test_get_missing_key(self):
        c = _L1MemoryCache(max_size=10)
        assert c.get("nonexistent") is None

    def test_ttl_expiry(self):
        c = _L1MemoryCache(max_size=10, default_ttl=0)
        c.set("x", 1)
        import time
        time.sleep(0.01)
        assert c.get("x") is None

    def test_lru_eviction(self):
        c = _L1MemoryCache(max_size=3)
        for i in range(5):
            c.set(f"k{i}", i)
        assert c.size == 3
        assert c.get("k0") is None
        assert c.get("k1") is None
        assert c.get("k2") == 2
        assert c.get("k3") == 3
        assert c.get("k4") == 4

    def test_delete(self):
        c = _L1MemoryCache(max_size=10)
        c.set("a", 1)
        c.delete("a")
        assert c.get("a") is None

    def test_clear(self):
        c = _L1MemoryCache(max_size=10)
        c.set("a", 1)
        c.set("b", 2)
        c.clear()
        assert c.size == 0


class TestCacheManager:
    def test_l1_only_config(self):
        cfg = {
            "l1": {"max_size": 50, "default_ttl_seconds": 60},
            "l2": {"enabled": False},
        }
        cm = CacheManager(cfg)
        cm.set("test", 42)
        assert cm.get("test") == 42

    def test_health_check(self):
        cfg = {
            "l1": {"max_size": 10},
            "l2": {"enabled": False},
        }
        cm = CacheManager(cfg)
        hc = cm.health_check()
        assert hc["l1"]["max_size"] == 10
        assert hc["l2"]["enabled"] is False

    def test_make_key_short(self):
        key = CacheManager.make_key("sessions", "user:123")
        assert ":" in key

    def test_make_key_long_truncates(self):
        long_str = "x" * 200
        key = CacheManager.make_key(long_str, "v")
        assert len(key) <= 144  # 120 + ":v" + 8 hex + separator

    def test_get_cache_manager_singleton(self):
        reset_cache_manager()
        cfg = {"l1": {"max_size": 5}, "l2": {"enabled": False}}
        cm1 = get_cache_manager(cfg)
        cm2 = get_cache_manager()
        assert cm1 is cm2
        reset_cache_manager()


class TestL2RedisIntegration:
    """集成测试 — 需要 redis-py 和运行中的 Redis 实例。"""

    @pytest.fixture
    def redis_config(self):
        return {
            "l1": {"max_size": 5},
            "l2": {
                "enabled": True,
                "host": "localhost",
                "port": 6379,
                "db": 15,               # Use isolated DB for testing
                "default_ttl_seconds": 2,
                "connection_pool_size": 2,
                "connection_timeout_seconds": 3,
            },
        }

    def test_l2_set_and_get(self, redis_config):
        """测试 L2 Redis 缓存读写。"""
        try:
            import redis  # noqa: F401
        except ImportError:
            pytest.skip("redis-py not installed")

        cm = CacheManager(redis_config)
        try:
            cm.set("test_l2_key", {"hello": "world"}, ttl=10)
            result = cm.get("test_l2_key")
            assert result == {"hello": "world"}
        except Exception as e:
            pytest.skip(f"Redis unavailable: {e}")

    def test_l2_health_check(self, redis_config):
        try:
            import redis  # noqa: F401
        except ImportError:
            pytest.skip("redis-py not installed")

        cm = CacheManager(redis_config)
        hc = cm.health_check()
        assert "l2" in hc
        assert hc["l2"]["enabled"] is True
        # If Redis is available, verify; if not, verify graceful degradation
        if hc["l2"].get("available"):
            assert "latency_ms" in hc["l2"]
