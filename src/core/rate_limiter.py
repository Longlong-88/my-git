"""令牌桶速率限制器 — FastAPI 依赖集成, 防止暴力攻击和 API 滥用。

特性:
  - 令牌桶算法 (Token Bucket), 支持突发流量
  - 内存存储 + 定期清理过期桶
  - FastAPI Depends 风格集成, 超标返回 HTTP 429 + Retry-After header
  - 基于客户端 IP 的限流 key (支持 X-Forwarded-For / X-Real-IP)

用法::

    from src.core.rate_limiter import rate_limit

    @router.post("/auth/login")
    async def login(
        body: LoginRequest,
        _rate: None = Depends(rate_limit("login")),
    ):
        ...
"""

from __future__ import annotations

import threading
import time

from fastapi import HTTPException, Request


class TokenBucket:
    """单个令牌桶 — 线程安全的令牌计数与补充逻辑。"""

    __slots__ = ("max_tokens", "refill_rate", "tokens", "last_refill")

    def __init__(self, max_tokens: int, window_seconds: float) -> None:
        """初始化令牌桶。

        Args:
            max_tokens:     桶容量 (窗口内允许的最大请求数)
            window_seconds: 时间窗口 (秒), 用于计算补充速率
        """
        self.max_tokens = float(max_tokens)
        self.refill_rate = max_tokens / window_seconds  # 令牌/秒
        self.tokens = float(max_tokens)  # 初始满桶
        self.last_refill = time.monotonic()

    def consume(self, tokens: int = 1) -> bool:
        """尝试消费令牌。

        Args:
            tokens: 消费的令牌数量 (默认 1)

        Returns:
            True 表示消费成功, False 表示令牌不足。
        """
        now = time.monotonic()
        elapsed = now - self.last_refill
        # 补充令牌
        self.tokens = min(self.max_tokens, self.tokens + elapsed * self.refill_rate)
        self.last_refill = now

        if self.tokens >= tokens:
            self.tokens -= tokens
            return True
        return False

    @property
    def retry_after_seconds(self) -> int:
        """估算下次可用时间 (秒)。"""
        if self.tokens >= 1:
            return 0
        needed = 1.0 - self.tokens
        wait = needed / self.refill_rate if self.refill_rate > 0 else 60
        return max(1, int(wait))


class RateLimiter:
    """线程安全的速率限制器 — 管理多个令牌桶。

    用法::

        limiter = RateLimiter()
        limiter.configure("login", max_tokens=5, window_seconds=60)
        if limiter.check("login:192.168.1.1"):
            ...  # 允许
        else:
            ...  # 拒绝 + 429
    """

    def __init__(self, cleanup_interval: float = 120.0) -> None:
        """初始化速率限制器。

        Args:
            cleanup_interval: 过期桶清理间隔 (秒)
        """
        self._buckets: dict[str, TokenBucket] = {}
        self._config: dict[str, tuple[int, float]] = {}  # name → (max_tokens, window_seconds)
        self._lock = threading.Lock()
        self._last_cleanup = time.monotonic()
        self._cleanup_interval = cleanup_interval

        # 默认配置
        self.set_defaults()

    def set_defaults(self) -> None:
        """设置默认速率限制值。"""
        self._config.update({
            # Auth (existing)
            "login": (5, 60),
            "register": (3, 60),
            "refresh": (10, 60),
            "me": (60, 60),
            # Chat
            "chat": (20, 60),
            # Agent
            "agent": (30, 60),
            "agent_execute": (10, 60),
            # Budgets
            "budgets": (30, 60),
            # Projects / Sessions (cached / lightweight)
            "projects": (60, 60),
            "sessions": (60, 60),
            # Analysis (计算密集，严格限流)
            "analysis": (30, 60),
            "analysis_run": (10, 60),
            # Overview (cached)
            "overview": (60, 60),
            # Alerts
            "alerts": (60, 60),
            "alerts_check": (5, 60),
            # Monitoring
            "monitoring": (60, 60),
            # Settings
            "settings_read": (60, 60),
            "settings_write": (20, 60),
            # Optimization (执行操作，严格限流)
            "optimization": (10, 60),
            "optimization_write": (10, 60),
            "auto_apply": (5, 60),
            # Organizations / Members / Invitations
            "organizations": (30, 60),
            "members": (30, 60),
            "invitations": (30, 60),
            # Root Cause Analysis
            "rca": (30, 60),
            "rca_trigger": (10, 60),
            # Config
            "config": (30, 60),
            # Audit
            "audit": (30, 60),
            # Models
            "models": (60, 60),
            # Model Router
            "model_router": (60, 60),
            "model_router_write": (30, 60),
        })

    def configure(self, name: str, max_tokens: int, window_seconds: float) -> None:
        """配置指定名称的速率限制。

        Args:
            name:           限制名称 (如 "login", "register")
            max_tokens:     窗口内允许的最大请求数
            window_seconds: 时间窗口 (秒)
        """
        with self._lock:
            self._config[name] = (max_tokens, window_seconds)

    def check(self, key: str, limit_name: str = "login") -> tuple[bool, int]:
        """检查是否允许请求。

        Args:
            key:        限流 key (通常为 "{limit_name}:{client_ip}")
            limit_name: 限制名称 (用于获取配置)

        Returns:
            (allowed, retry_after_seconds) 元组
        """
        import os

        max_tokens, window_seconds = self._config.get(
            limit_name, (5, 60),
        )

        # ── Redis 后端（多进程/多实例共享限流状态）─────────────────────
        backend = os.environ.get("COST_CONTROL_RATE_LIMITER_BACKEND", "memory")
        if backend == "redis":
            try:
                from src.core.rate_limiter_redis import get_redis_rate_limiter
                redis_limiter = get_redis_rate_limiter()
                if redis_limiter.available:
                    return redis_limiter.check(key, limit_name, max_tokens, window_seconds)
            except Exception:
                pass  # Redis 不可用，回退到内存模式

        with self._lock:
            # 定期清理过期桶
            self._cleanup_if_needed()

            bucket = self._buckets.get(key)
            if bucket is None or bucket.max_tokens != max_tokens:
                bucket = TokenBucket(max_tokens, window_seconds)
                self._buckets[key] = bucket

        allowed = bucket.consume(1)
        retry_after = bucket.retry_after_seconds if not allowed else 0
        return allowed, retry_after

    def _cleanup_if_needed(self) -> None:
        """清理超过 5 分钟未使用的桶。"""
        now = time.monotonic()
        if now - self._last_cleanup < self._cleanup_interval:
            return
        self._last_cleanup = now

        stale_keys = [
            key for key, bucket in self._buckets.items()
            if bucket.tokens >= bucket.max_tokens * 0.99
            and now - bucket.last_refill > 300
        ]
        for key in stale_keys:
            del self._buckets[key]

    def clear(self) -> None:
        """清空所有限流状态 (主要用于测试)。"""
        with self._lock:
            self._buckets.clear()


# ── 全局单例 ───────────────────────────────────────────────────────────────────

_rate_limiter: RateLimiter | None = None


def get_rate_limiter() -> RateLimiter:
    """获取全局 RateLimiter 单例。"""
    global _rate_limiter
    if _rate_limiter is None:
        _rate_limiter = RateLimiter()
    return _rate_limiter


def _get_client_ip(request: Request) -> str:
    """从请求中提取客户端 IP。

    优先级：X-Forwarded-For（仅信任已知代理）> X-Real-IP（仅信任已知代理）> 直连 IP。
    仅当请求来自受信任代理时使用代理头，防止 IP 伪造绕过速率限制。
    """
    import os

    # 受信任代理 IP（逗号分隔），通常为 nginx/负载均衡器地址
    trusted = os.environ.get("COST_CONTROL_TRUSTED_PROXIES", "")
    trusted_proxies = {t.strip() for t in trusted.split(",") if t.strip()} if trusted else set()

    client_ip = request.client.host if request.client else None

    # 仅当请求来自受信任代理时才使用 X-Forwarded-For
    if client_ip and client_ip in trusted_proxies:
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",")[0].strip()
        real_ip = request.headers.get("X-Real-IP")
        if real_ip:
            return real_ip.strip()

    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def rate_limit(limit_name: str):
    """FastAPI 速率限制依赖工厂。

    用法::

        @router.post("/auth/login")
        async def login(body: LoginRequest, _rate: None = Depends(rate_limit("login"))):
            ...

    Args:
        limit_name: 限制名称 ("login" | "register" | "refresh" | "me")

    Returns:
        FastAPI Depends 可调用对象
    """

    def _dependency(request: Request) -> None:
        limiter = get_rate_limiter()
        client_ip = _get_client_ip(request)
        key = f"{limit_name}:{client_ip}"

        allowed, retry_after = limiter.check(key, limit_name)
        if not allowed:
            raise HTTPException(
                status_code=429,
                detail="请求过于频繁, 请稍后重试",
                headers={"Retry-After": str(retry_after)},
            )

    return _dependency


def create_rate_limit_dependency(
    max_tokens: int,
    window_seconds: float,
    limit_name: str | None = None,
):
    """工厂函数 — 创建自定义速率限制依赖, 无需预先配置。

    与 ``rate_limit()`` 不同, 此函数允许调用方直接指定 max_tokens
    和 window_seconds, 会自动注册到全局 RateLimiter 并返回 Depends 可调用对象。

    用法::

        from src.core.rate_limiter import create_rate_limit_dependency

        @router.post("/expensive-operation")
        async def expensive(
            _rate: None = Depends(create_rate_limit_dependency(5, 60)),
        ):
            ...

    Args:
        max_tokens:     窗口内允许的最大请求数
        window_seconds: 时间窗口 (秒)
        limit_name:     限制名称 (可选, 默认自动生成唯一名称)

    Returns:
        FastAPI Depends 可调用对象
    """
    import uuid

    name = limit_name or f"custom_{uuid.uuid4().hex[:8]}"
    limiter = get_rate_limiter()
    limiter.configure(name, max_tokens, window_seconds)

    def _dependency(request: Request) -> None:
        client_ip = _get_client_ip(request)
        key = f"{name}:{client_ip}"

        allowed, retry_after = limiter.check(key, name)
        if not allowed:
            raise HTTPException(
                status_code=429,
                detail="请求过于频繁，请稍后重试",
                headers={"Retry-After": str(retry_after)},
            )

    return _dependency
