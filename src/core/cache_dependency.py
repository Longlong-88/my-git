"""FastAPI 缓存依赖注入 — 为 API 端点提供声明式缓存。

提供三种使用模式:

1. **依赖注入模式** (推荐用于路由函数):
   ```python
   from src.core.cache_dependency import CacheClient
   @router.get("/overview")
   async def get_overview(cache: CacheClient = Depends(get_cache_client)):
       return await cache.get_or_set("overview:daily", lambda: compute(), ttl=60)
   ```

2. **装饰器模式** (用于简单端点):
   ```python
   from src.core.cache_dependency import cached
   @router.get("/models")
   @cached(ttl=300, key_prefix="models")
   async def list_models():
       return await fetch_models()
   ```

3. **Tag 批量失效** (用于数据变更时):
   ```python
   cache: CacheClient = Depends(get_cache_client)
   await cache.invalidate_tag("sessions")
   ```

缓存策略矩阵 (来自升级计划):

| 数据类型           | TTL (L1/L2)        | 失效策略              |
|-------------------|---------------------|----------------------|
| API Overview      | 60s / 300s          | TTL 自动过期          |
| 定价配置          | 300s / 3600s        | 配置热重载时删除       |
| 分析结果          | 60s / 600s          | 新数据写入时按 tag 失效 |
| 模型列表          | 300s / 3600s        | 配置热重载时删除       |
| 组织成员列表      | 60s / 300s          | 成员变更时删除         |
"""

from __future__ import annotations

import functools
import logging
from collections.abc import Callable
from typing import Any, TypeVar

from fastapi import Request
from starlette.responses import Response

from src.core.cache import CacheManager, get_cache_manager

logger = logging.getLogger("cost_control.cache.dependency")

F = TypeVar("F", bound=Callable[..., Any])


class CacheClient:
    """API 层缓存客户端 — 封装 CacheManager，提供端点友好的接口。

    特性:
      - 自动前缀 (api/v1 端点按路径分组)
      - Tag 系统 (批量失效)
      - 请求级缓存统计
    """

    def __init__(self, manager: CacheManager, prefix: str = "api") -> None:
        self._manager = manager
        self._prefix = prefix
        self._hits = 0
        self._misses = 0

    def make_key(self, *parts: str) -> str:
        """生成带前缀的缓存键。

        示例: cache.make_key("overview", "daily", "2026-06-23")
              → "api:overview:daily:2026-06-23"
        """
        return self._manager.make_key(self._prefix, *parts)

    def make_tag_key(self, tag: str) -> str:
        """生成 Tag 键 (用于跟踪某类缓存的所有键)。"""
        return self._manager.make_key(self._prefix, "tag", tag, "keys")

    async def get(self, key: str) -> Any | None:
        """从缓存获取值。"""
        value = self._manager.get(key)
        if value is not None:
            self._hits += 1
        else:
            self._misses += 1
        return value

    def get_sync(self, key: str) -> Any | None:
        """同步获取 (供非异步上下文使用)。"""
        value = self._manager.get(key)
        if value is not None:
            self._hits += 1
        else:
            self._misses += 1
        return value

    async def set(
        self, key: str, value: Any, ttl: int | None = None, tags: list[str] | None = None,
    ) -> None:
        """设置缓存值，同时注册 Tag 关联。"""
        self._manager.set(key, value, ttl)
        if tags:
            for tag in tags:
                self._add_to_tag(tag, key)

    async def get_or_set(
        self,
        key: str,
        factory: Callable[[], Any],
        ttl: int | None = None,
        tags: list[str] | None = None,
    ) -> Any:
        """获取缓存值，未命中时通过 factory 计算并缓存 (带击穿保护)。"""
        value = self._manager.get(key)
        if value is not None:
            self._hits += 1
            return value

        self._misses += 1
        value = self._manager.get_or_set(key, factory, ttl)
        if value is not None and tags:
            for tag in tags:
                self._add_to_tag(tag, key)
        return value

    async def delete(self, key: str) -> None:
        """删除单个缓存键。"""
        self._manager.delete(key)

    async def invalidate_tag(self, tag: str) -> int:
        """通过 Tag 批量失效缓存。

        删除该 Tag 关联的所有缓存键，并清除 Tag 自身。

        Returns:
            失效的缓存键数量。
        """
        tag_key = self.make_tag_key(tag)
        keys_raw = self._manager.get(tag_key)
        if not keys_raw:
            return 0

        try:
            import json as _json
            keys: list[str] = _json.loads(keys_raw) if isinstance(keys_raw, str) else keys_raw
        except Exception:
            keys = []

        count = 0
        for key in keys:
            self._manager.delete(key)
            count += 1

        self._manager.delete(tag_key)
        if count > 0:
            logger.debug("Tag 失效 [%s]: %d 个缓存键已清除", tag, count)
        return count

    async def invalidate_pattern(self, pattern: str) -> int:
        """通过前缀模式批量失效 (仅 L1 内存缓存，L2 无法模式匹配)。

        用法: cache.invalidate_pattern("api:overview")
              清除所有以 "api:overview" 开头的 L1 缓存键。

        Returns:
            失效的缓存键数量。
        """
        # L1 内存缓存的键可遍历，L2 Redis 不支持 (需用 SCAN 但代价高)
        count = 0
        l1 = self._manager._l1
        keys_to_delete = [k for k in list(l1._store.keys()) if k.startswith(pattern)]
        for key in keys_to_delete:
            l1.delete(key)
            count += 1
        if count > 0:
            logger.debug("模式失效 [%s]: %d 个 L1 缓存键已清除", pattern, count)
        return count

    @property
    def stats(self) -> dict[str, int]:
        """获取当前请求的缓存统计。"""
        return {"hits": self._hits, "misses": self._misses}

    def _add_to_tag(self, tag: str, key: str) -> None:
        """将缓存键注册到 Tag 集合中。"""
        tag_key = self.make_tag_key(tag)
        existing_raw = self._manager.get(tag_key)
        keys: list[str] = []
        if existing_raw:
            try:
                import json as _json
                keys = _json.loads(existing_raw) if isinstance(existing_raw, str) else existing_raw
            except Exception:
                keys = []
        if key not in keys:
            keys.append(key)
        # Tag 集合 TTL 设长一些 (24h)，因为需要长于其包含的缓存键
        self._manager.set(tag_key, keys, ttl=86400)


# ── FastAPI 依赖工厂 ──────────────────────────────────────────────────────

_cache_client: CacheClient | None = None


def get_cache_client() -> CacheClient:
    """获取全局 CacheClient 单例 (FastAPI Depends 用)。"""
    global _cache_client
    if _cache_client is None:
        manager = get_cache_manager()
        _cache_client = CacheClient(manager, prefix="api")
    return _cache_client


def reset_cache_client() -> None:
    """重置全局单例 (测试用)。"""
    global _cache_client
    _cache_client = None


# ── 装饰器: @cached ────────────────────────────────────────────────────────


def cached(ttl: int = 60, key_prefix: str = "", tags: list[str] | None = None):
    """为异步端点添加响应缓存的装饰器。

    缓存键 = key_prefix + ":" + 请求路径 + "?" + 排序后的查询参数

    用法:
        @router.get("/overview")
        @cached(ttl=60, key_prefix="overview")
        async def get_overview(request: Request):
            return {"data": ...}

    注意:
      - 仅对 GET 请求有效
      - 响应体将被序列化为 JSON 存储
      - 不适合需要用户特定数据的端点 (用 CacheClient 手动控制)
    """
    def decorator(func: F) -> F:
        @functools.wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            # 查找 Request 参数
            request: Request | None = None
            for arg in args:
                if isinstance(arg, Request):
                    request = arg
                    break
            if request is None:
                for val in kwargs.values():
                    if isinstance(val, Request):
                        request = val
                        break
            if request is None:
                return await func(*args, **kwargs)

            # 仅缓存 GET 请求
            if request.method != "GET":
                return await func(*args, **kwargs)

            cache = get_cache_client()
            # 构建缓存键: prefix + path + sorted_query_params
            key_parts = [key_prefix or func.__name__, request.url.path]
            query_str = "&".join(
                f"{k}={v}" for k, v in sorted(request.query_params.items())
            )
            if query_str:
                key_parts.append(query_str)
            cache_key = cache.make_key(*key_parts)

            async def _factory() -> Any:
                result = await func(*args, **kwargs)
                # 如果是 Response 对象，提取 body
                if isinstance(result, Response):
                    body_bytes = result.body
                    if isinstance(body_bytes, memoryview):
                        body_bytes = bytes(body_bytes)
                    return {"_response_body": body_bytes.decode(), "_status": result.status_code}
                return result

            return await cache.get_or_set(cache_key, _factory, ttl=ttl, tags=tags)

        return wrapper  # type: ignore[return-value]
    return decorator


# ── 缓存统计暴露 ────────────────────────────────────────────────────────────

def get_cache_stats() -> dict:
    """获取全局缓存统计 (供监控端点使用)。"""
    manager = get_cache_manager()
    health = manager.health_check()
    health["tag_pattern"] = "api:tag:*"
    return health
