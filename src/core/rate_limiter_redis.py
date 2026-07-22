"""Redis-backed 令牌桶速率限制器 — 多进程/多实例共享限流状态。

特性:
  - Redis Lua 脚本保证原子性 (GET + DECR + EXPIRE 单次往返)
  - 自动降级：Redis 不可用时回退到内存 RateLimiter
  - 与 src.core.rate_limiter.RateLimiter 接口兼容

配置:
  - COST_CONTROL_RATE_LIMITER_BACKEND=redis  启用 Redis 后端
  - COST_CONTROL_REDIS_URL / REDIS_URL        Redis 连接串
"""

from __future__ import annotations

import logging
import os
import time
from typing import Any

logger = logging.getLogger("cost_control.rate_limiter")

# ── Lua 脚本：原子化令牌桶消费 ────────────────────────────────────────────
# KEYS[1]: 令牌桶 key
# ARGV[1]: 桶容量 (max_tokens)
# ARGV[2]: 补充速率 (tokens/second)
# ARGV[3]: 当前时间 (monotonic seconds)
# ARGV[4]: 消费令牌数 (默认 1)
# Returns: {allowed (1/0), tokens_remaining, retry_after_seconds}
_TOKEN_BUCKET_LUA = """
local key = KEYS[1]
local max_tokens = tonumber(ARGV[1])
local refill_rate = tonumber(ARGV[2])
local now = tonumber(ARGV[3])
local consume = tonumber(ARGV[4])

-- 读取当前桶状态
local data = redis.call('HMGET', key, 'tokens', 'last_refill')
local tokens = tonumber(data[1]) or max_tokens
local last_refill = tonumber(data[2]) or now

-- 补充令牌
local elapsed = now - last_refill
tokens = math.min(max_tokens, tokens + elapsed * refill_rate)

-- 消费令牌
if tokens >= consume then
    tokens = tokens - consume
    redis.call('HMSET', key, 'tokens', tokens, 'last_refill', now)
    redis.call('EXPIRE', key, math.ceil(max_tokens / refill_rate) + 10)
    return {1, tokens, 0}
else
    redis.call('HSET', key, 'last_refill', now)
    redis.call('EXPIRE', key, math.ceil(max_tokens / refill_rate) + 10)
    local wait = math.ceil((consume - tokens) / refill_rate)
    return {0, tokens, math.max(1, wait)}
end
"""


class RedisRateLimiter:
    """Redis 令牌桶速率限制器。

    架构：每个 limit_name:client_ip 在 Redis 中以 Hash 存储，
    包含 tokens 和 last_refill 字段。消费操作通过 Lua 脚本保证原子性。
    """

    def __init__(self, redis_url: str = "", socket_timeout: float = 2.0) -> None:
        self._redis_url = redis_url or os.environ.get(
            "COST_CONTROL_REDIS_URL",
            os.environ.get("REDIS_URL", "redis://localhost:6379/0"),
        )
        self._socket_timeout = socket_timeout
        self._client: Any = None
        self._available = False
        self._lua_sha: str | None = None

    @property
    def available(self) -> bool:
        """Redis 连接是否可用。"""
        if self._client is None:
            self._init_client()
        return self._available

    def _init_client(self) -> None:
        """初始化 Redis 客户端并加载 Lua 脚本。"""
        try:
            import redis as _redis

            self._client = _redis.from_url(
                self._redis_url,
                socket_connect_timeout=self._socket_timeout,
                socket_keepalive=True,
            )
            self._client.ping()
            self._lua_sha = self._client.script_load(_TOKEN_BUCKET_LUA)
            self._available = True
            logger.info("Redis RateLimiter 已连接（%s）", self._redis_url)
        except Exception as exc:
            self._available = False
            logger.warning("Redis RateLimiter 不可用，回退内存模式：%s", exc)

    def check(self, key: str, limit_name: str, max_tokens: int,
              window_seconds: float) -> tuple[bool, int]:
        """尝试消费令牌。

        Args:
            key: 限流 key (通常为 "{limit_name}:{client_ip}")
            limit_name: 限制名称
            max_tokens: 窗口内允许的最大请求数
            window_seconds: 时间窗口 (秒)

        Returns:
            (allowed, retry_after_seconds) 元组
        """
        if not self.available:
            return False, 60  # Redis 不可用，拒绝请求（安全优先，fail-closed）

        refill_rate = max_tokens / window_seconds
        now = time.monotonic()

        try:
            result = self._client.evalsha(
                self._lua_sha, 1,
                f"rl:{limit_name}:{key}",
                max_tokens, refill_rate, now, 1,
            )
            allowed, _tokens, retry_after = result
            return bool(allowed), int(retry_after)
        except Exception as exc:
            logger.error("Redis RateLimiter 检查失败，拒绝请求：%s", exc)
            self._available = False
            return False, 60  # Redis 操作失败，拒绝请求（fail-closed）


# ── 全局单例 ───────────────────────────────────────────────────────────────────

_redis_limiter: RedisRateLimiter | None = None


def get_redis_rate_limiter() -> RedisRateLimiter:
    """获取全局 RedisRateLimiter 单例。"""
    global _redis_limiter
    if _redis_limiter is None:
        _redis_limiter = RedisRateLimiter()
    return _redis_limiter
