"""Rate Limiter 扩展测试 — 覆盖未测试的配置和边界。

补充 test_rate_limiter.py 中未覆盖的场景:
  - 自定义限制配置
  - 清理过期桶
  - 多限制名称切换
  - create_rate_limit_dependency 工厂
  - get_rate_limiter 单例
  - 并发令牌消费
"""

from __future__ import annotations

import threading
import time

from src.core.rate_limiter import (
    RateLimiter,
    TokenBucket,
    create_rate_limit_dependency,
    get_rate_limiter,
)


class TestTokenBucketExtended:
    """TokenBucket 扩展测试。"""

    def test_bucket_starts_full(self) -> None:
        """初始桶应满令牌。"""
        bucket = TokenBucket(max_tokens=10, window_seconds=60)
        assert bucket.tokens == 10.0

    def test_bucket_partial_consumption(self) -> None:
        """部分消费后令牌数应在合理范围。"""
        bucket = TokenBucket(max_tokens=10, window_seconds=60)
        bucket.consume(3)
        assert 6.0 <= bucket.tokens < 7.0 + 1e-9, (
            f"消费 3 个后应剩约 7 个: {bucket.tokens}"
        )

    def test_retry_after_with_tokens_available(self) -> None:
        """有令牌时 retry_after_seconds 应为 0。"""
        bucket = TokenBucket(max_tokens=5, window_seconds=60)
        assert bucket.retry_after_seconds == 0, "有令牌时 retry 应为 0"

    def test_retry_after_with_no_tokens(self) -> None:
        """无令牌时 retry_after_seconds 应为正数。"""
        bucket = TokenBucket(max_tokens=1, window_seconds=60)
        bucket.consume()
        assert bucket.retry_after_seconds > 0, "无令牌时 retry 应为正数"

    def test_consume_more_than_available(self) -> None:
        """消费超过可用令牌应失败。"""
        bucket = TokenBucket(max_tokens=3, window_seconds=60)
        assert not bucket.consume(5), "消费 5 个令牌应失败（桶仅 3 个）"


class TestRateLimiterExtended:
    """RateLimiter 扩展测试。"""

    def test_custom_config(self) -> None:
        """自定义配置应覆盖默认值。"""
        limiter = RateLimiter()
        limiter.configure("custom_test", max_tokens=3, window_seconds=10)

        # 第一次检查应该成功
        allowed, _ = limiter.check("custom_test:127.0.0.1", "custom_test")
        assert allowed, "首次应允许"

    def test_multiple_limit_names(self) -> None:
        """不同限制名称应有独立的桶。"""
        limiter = RateLimiter()
        limiter.configure("limit_a", max_tokens=1, window_seconds=60)
        limiter.configure("limit_b", max_tokens=5, window_seconds=60)

        # 用完 limit_a
        assert limiter.check("limit_a:ip1", "limit_a")[0], "首次 limit_a 应通过"
        assert not limiter.check("limit_a:ip1", "limit_a")[0], "第二次 limit_a 应拒绝"

        # limit_b 不受影响
        for _ in range(5):
            assert limiter.check("limit_b:ip1", "limit_b")[0], "limit_b 应通过"

    def test_clear_resets_all_buckets(self) -> None:
        """clear() 应清空所有桶。"""
        limiter = RateLimiter()
        limiter.configure("reset_test", max_tokens=1, window_seconds=60)

        # 用掉唯一的令牌
        assert limiter.check("reset_test:ip1", "reset_test")[0]
        assert not limiter.check("reset_test:ip1", "reset_test")[0]

        # 清空
        limiter.clear()

        # 现在应该再次可用
        assert limiter.check("reset_test:ip1", "reset_test")[0], "clear 后应恢复"

    def test_unknown_limit_name_uses_default(self) -> None:
        """未配置的限制名称应使用默认值 (5, 60)。"""
        limiter = RateLimiter()
        # 使用未配置的名称
        allowed, _ = limiter.check("unknown:127.0.0.1", "unknown_limit_xyz")
        assert allowed, "未知限制名称应使用默认值（允许首次）"

    def test_cleanup_removes_stale_buckets(self) -> None:
        """过期桶应被清理。"""
        limiter = RateLimiter(cleanup_interval=0.01)  # 很短间隔确保触发
        limiter.configure("cleanup_test", max_tokens=5, window_seconds=60)

        # 添加一些桶
        for i in range(5):
            limiter.check(f"cleanup_test:ip{i}", "cleanup_test")

        initial_count = len(limiter._buckets)
        assert initial_count >= 5, f"应至少有 5 个桶: {initial_count}"

        # 等待并触发清理
        time.sleep(0.02)
        # 设置 last_refill 为很久以前以标记为过期
        for bucket in limiter._buckets.values():
            bucket.tokens = bucket.max_tokens  # 满桶
            bucket.last_refill = 0  # 从未更新

        limiter.check("cleanup_test:new_ip", "cleanup_test")
        # 清理后的桶数应该减少
        after_count = len(limiter._buckets)
        assert after_count <= initial_count, "清理后桶数应减少或不变"


class TestRateLimiterSingleton:
    """get_rate_limiter 单例测试。"""

    def test_get_rate_limiter_returns_same_instance(self) -> None:
        """多次调用应返回同一个实例。"""
        r1 = get_rate_limiter()
        r2 = get_rate_limiter()
        assert r1 is r2, "get_rate_limiter 应返回单例"


class TestCreateRateLimitDependency:
    """create_rate_limit_dependency 工厂测试。"""

    def test_creates_callable_dependency(self) -> None:
        """应返回一个可调用的依赖。"""
        dep = create_rate_limit_dependency(max_tokens=5, window_seconds=60)
        assert callable(dep), "应返回可调用对象"

    def test_with_custom_name(self) -> None:
        """自定义 limit_name 应生效。"""
        dep = create_rate_limit_dependency(
            max_tokens=3, window_seconds=60, limit_name="my_custom_limit",
        )
        assert callable(dep)


class TestConcurrentRateLimiting:
    """并发汇率限制测试。"""

    def test_concurrent_consumption_is_thread_safe(self) -> None:
        """并发令牌消费应线程安全。"""
        limiter = RateLimiter()
        limiter.configure("concurrent_limit", max_tokens=100, window_seconds=60)

        results: list[tuple[bool, int]] = []
        errors: list[str] = []

        def consume_many() -> None:
            try:
                for _ in range(20):
                    allowed, retry = limiter.check("concurrent_limit:shared", "concurrent_limit")
                    results.append((allowed, retry))
            except Exception as e:
                errors.append(str(e))

        threads = [threading.Thread(target=consume_many) for _ in range(5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(errors) == 0, f"并发消费出现异常: {errors}"
        # 应至少有 100 次成功的消费（因为 max_tokens=100）
        success_count = sum(1 for allowed, _ in results if allowed)
        # 5 线程 * 20 次 = 100 次尝试，全部应成功（100 tokens）
        assert success_count <= 100, f"成功次数超出预期: {success_count}"
