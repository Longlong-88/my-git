"""单元测试: 令牌桶速率限制器。"""

from __future__ import annotations

import threading
import time

from src.core.rate_limiter import RateLimiter, TokenBucket


class TestTokenBucket:
    """TokenBucket 令牌桶算法测试。"""

    def test_initial_state_full(self) -> None:
        """初始状态桶是满的。"""
        bucket = TokenBucket(max_tokens=5, window_seconds=60)
        assert bucket.tokens == 5.0

    def test_consume_reduces_tokens(self) -> None:
        """消费令牌后计数减少。"""
        bucket = TokenBucket(max_tokens=5, window_seconds=60)
        assert bucket.consume()
        assert bucket.tokens < 5.0

    def test_consume_all_exhausts(self) -> None:
        """消耗完所有令牌后返回 False。"""
        bucket = TokenBucket(max_tokens=3, window_seconds=60)
        for _ in range(3):
            assert bucket.consume()
        assert not bucket.consume()

    def test_refill_over_time(self) -> None:
        """随时间流逝令牌自动补充。"""
        bucket = TokenBucket(max_tokens=5, window_seconds=1)  # 1 秒窗口, 5 令牌/秒
        for _ in range(5):
            bucket.consume()
        assert not bucket.consume()  # 桶空
        time.sleep(0.3)  # 等待补充
        # 0.3 秒后应补充约 1.5 个令牌
        assert bucket.consume()

    def test_cannot_exceed_max(self) -> None:
        """令牌数不会超过桶容量。"""
        bucket = TokenBucket(max_tokens=5, window_seconds=60)
        time.sleep(0.1)
        # 手动设置 last_refill 为很久以前
        bucket.last_refill = 0
        assert bucket.consume()
        assert bucket.tokens <= 5.0 + 1e-9  # 浮点误差

    def test_retry_after_seconds(self) -> None:
        """获取预计重试时间。"""
        bucket = TokenBucket(max_tokens=1, window_seconds=60)
        bucket.consume()  # 消耗唯一令牌
        retry = bucket.retry_after_seconds
        assert retry > 0


class TestRateLimiter:
    """RateLimiter 速率限制器集成测试。"""

    def test_check_allows_within_limit(self) -> None:
        """限制内允许通过。"""
        limiter = RateLimiter()
        for _ in range(5):
            ok, retry = limiter.check("user:192.168.1.1", "login")
            assert ok, f"Should allow within limit (retry={retry})"

    def test_check_denies_over_limit(self) -> None:
        """超限后拒绝。"""
        limiter = RateLimiter()
        for _ in range(5):
            limiter.check("user:192.168.1.2", "login")
        ok, retry = limiter.check("user:192.168.1.2", "login")
        assert not ok
        assert retry > 0

    def test_different_keys_independent(self) -> None:
        """不同 key 互相独立计数。"""
        limiter = RateLimiter()
        # 耗尽 key1
        for _ in range(5):
            limiter.check("key1", "login")
        # key2 仍然可用
        ok, _ = limiter.check("key2", "login")
        assert ok

    def test_different_limits_independent(self) -> None:
        """不同 limit_name 使用不同配置。"""
        limiter = RateLimiter()
        # 耗尽 login
        for _ in range(5):
            limiter.check("user:multi", "login")
        # register 仍可用 (限制不同)
        ok, _ = limiter.check("user:multi", "register")
        assert ok

    def test_custom_config(self) -> None:
        """自定义配置生效。"""
        limiter = RateLimiter()
        limiter.configure("custom", max_tokens=2, window_seconds=60)
        assert limiter.check("test:custom", "custom")[0]
        assert limiter.check("test:custom", "custom")[0]
        assert not limiter.check("test:custom", "custom")[0]

    def test_clear_resets_all(self) -> None:
        """clear() 重置所有限流状态。"""
        limiter = RateLimiter()
        for _ in range(5):
            limiter.check("test:clear", "login")
        limiter.clear()
        ok, _ = limiter.check("test:clear", "login")
        assert ok

    def test_concurrent_access(self) -> None:
        """多线程并发访问无异常。"""
        limiter = RateLimiter()
        errors: list[Exception] = []

        def worker(worker_id: int) -> None:
            try:
                for _ in range(20):
                    limiter.check(f"concurrent:{worker_id % 4}", "login")
            except Exception as e:
                errors.append(e)

        threads = [threading.Thread(target=worker, args=(i,)) for i in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(errors) == 0, f"Concurrent access errors: {errors}"

    def test_me_limit_allows_high_volume(self) -> None:
        """me 端点限制较高 (60/min)。"""
        limiter = RateLimiter()
        for i in range(60):
            ok, _ = limiter.check("user:me-test", "me")
            assert ok, f"me should allow 60 requests, failed at {i+1}"
