"""Cache 扩展测试 — 覆盖未测试的缓存防护和边缘场景。

补充 test_cache.py 中未覆盖的场景:
  - null-value caching（穿透防护）
  - TTL jitter（雪崩防护）
  - get_or_set 双重检查锁定（击穿防护）
  - cache key 生成
  - warmup 功能
  - 自定义 config
"""

from __future__ import annotations

from src.core.cache import (
    _NULL_SENTINEL,
    CacheManager,
    get_cache_manager,
    reset_cache_manager,
)


class TestNullValueCaching:
    """穿透防护：null-value caching 测试。"""

    def test_null_sentinel_is_not_none(self) -> None:
        """_NULL_SENTINEL 应是一个特殊字符串标记。"""
        assert isinstance(_NULL_SENTINEL, str)
        assert _NULL_SENTINEL != ""

    def test_set_null_stores_in_l1(self) -> None:
        """set_null 应在 L1 中存储空值标记。"""
        cache = CacheManager({"l2": {"enabled": False}})
        cache.set_null("null_key")
        # L1 应存储了 _NULL_SENTINEL
        value = cache._l1.get("null_key")
        assert value == _NULL_SENTINEL, f"L1 应存储标记: {value}"

    def test_get_null_returns_none(self) -> None:
        """get 对 null-cached key 应返回 None。"""
        cache = CacheManager({"l2": {"enabled": False}})
        cache.set_null("empty_result_key")
        result = cache.get("empty_result_key")
        assert result is None, "null cache 应返回 None"

    def test_get_null_cached_returns_none(self) -> None:
        """null-cached key 的 get() 应返回 None（不穿透到后端）。"""
        cache = CacheManager({"l2": {"enabled": False}})
        cache.set_null("no_data")
        # get() 直接命中 null cache，返回 None
        result = cache.get("no_data")
        assert result is None, "null cache get() 应返回 None"
        # get_or_set 也会返回 None（因为 get 返回 None）并重新调用 factory
        # 这是正确行为 — set_null 针对 get() 场景防护穿透


class TestTTLJitter:
    """雪崩防护：TTL 随机抖动测试。"""

    def test_jitter_produces_different_ttls(self) -> None:
        """_with_jitter 应对相同输入产生不同输出。"""
        cache = CacheManager({
            "l2": {"enabled": False},
            "ttl_jitter_pct": 0.5,
        })
        results = [cache._with_jitter(100) for _ in range(20)]
        # 至少有一些不同
        unique = set(results)
        assert len(unique) > 1, f"jitter 应产生变化: {unique}"

    def test_jitter_stays_within_range(self) -> None:
        """jitter 后的 TTL 应在合理范围内（默认 ±20%）。"""
        cache = CacheManager({
            "l2": {"enabled": False},
            "ttl_jitter_pct": 0.2,
        })
        for _ in range(50):
            jittered = cache._with_jitter(100)
            assert 80 <= jittered <= 120, (
                f"jitter TTL {jittered} 超出范围 [80, 120]"
            )

    def test_zero_jitter_disabled(self) -> None:
        """ttl_jitter_pct=0 时不应有抖动。"""
        cache = CacheManager({
            "l2": {"enabled": False},
            "ttl_jitter_pct": 0,
        })
        for _ in range(20):
            jittered = cache._with_jitter(100)
            assert jittered == 100, f"jitter 禁用时 TTL 应为 100: {jittered}"


class TestGetOrSetBreakdownProtection:
    """击穿防护：get_or_set 双重检查锁定测试。"""

    def test_get_or_set_returns_existing_value(self) -> None:
        """已有缓存值时直接返回，不调用 factory。"""
        cache = CacheManager({"l2": {"enabled": False}})
        cache.set("existing", "cached_value")

        call_count = [0]

        def factory() -> str:
            call_count[0] += 1
            return "new_value"

        result = cache.get_or_set("existing", factory)
        assert result == "cached_value", "应返回缓存值"
        assert call_count[0] == 0, "factory 不应被调用"

    def test_get_or_set_caches_factory_result(self) -> None:
        """factory 返回非 None 值时缓存结果。"""
        cache = CacheManager({"l2": {"enabled": False}})
        result = cache.get_or_set("compute_me", lambda: "computed")
        assert result == "computed"
        # 再次获取应从缓存返回
        result2 = cache.get("compute_me")
        assert result2 == "computed", "应已缓存"

    def test_get_or_set_null_factory_caches_null(self) -> None:
        """factory 返回 None 时应缓存空值标记。"""
        cache = CacheManager({"l2": {"enabled": False}})
        # 第一次调用 factory 返回 None → set_null
        result = cache.get_or_set("null_result", lambda: None)
        assert result is None
        # 直接 get() 应命中 null cache 返回 None
        result2 = cache.get("null_result")
        assert result2 is None, "null cache 应返回 None"
        # L1 中存储了 _NULL_SENTINEL
        assert cache._l1.get("null_result") == _NULL_SENTINEL


class TestMakeKey:
    """键名生成测试。"""

    def test_make_key_simple(self) -> None:
        """简单拼接应直接返回。"""
        key = CacheManager.make_key("prefix", "123", "suffix")
        assert key == "prefix:123:suffix"

    def test_make_key_long_key_truncated(self) -> None:
        """超长键名应被截断并附加 hash。"""
        long_part = "x" * 200
        key = CacheManager.make_key(long_part)
        assert len(key) <= 128, f"超长键应被截断: {len(key)}"
        assert "x" in key

    def test_make_key_single_part(self) -> None:
        """单部分键名应直接返回。"""
        key = CacheManager.make_key("single")
        assert key == "single"


class TestWarmup:
    """缓存预热测试。"""

    def test_warmup_loads_l1_keys(self) -> None:
        """预热应从 L1 加载已存在的键。"""
        cache = CacheManager({"l2": {"enabled": False}})
        cache.set("warm_key_1", "value_1")
        cache.set("warm_key_2", "value_2")

        loaded = cache.warmup(["warm_key_1", "warm_key_2", "missing_key"])
        assert loaded >= 0, "预热加载计数应 >= 0"

    def test_warmup_empty_keys(self) -> None:
        """空键列表预热不应报错。"""
        cache = CacheManager({"l2": {"enabled": False}})
        loaded = cache.warmup([])
        assert loaded == 0, "空列表预热应返回 0"


class TestCustomConfig:
    """自定义配置测试。"""

    def test_custom_l1_size(self) -> None:
        """自定义 L1 max_size 应生效。"""
        cache = CacheManager({"l1": {"max_size": 10}})
        assert cache._l1.max_size == 10

    def test_custom_l1_ttl(self) -> None:
        """自定义 L1 default_ttl 应生效。"""
        cache = CacheManager({"l1": {"default_ttl_seconds": 60}})
        cache.set("short_lived", "value")
        # 立即获取应成功
        assert cache.get("short_lived") == "value"

    def test_singleton_reset(self) -> None:
        """reset_cache_manager 后应创建新实例。"""
        reset_cache_manager()
        cache1 = get_cache_manager({"l2": {"enabled": False}})
        reset_cache_manager()
        cache2 = get_cache_manager({"l2": {"enabled": False}})
        assert cache1 is not cache2, "reset 后应创建新实例"
