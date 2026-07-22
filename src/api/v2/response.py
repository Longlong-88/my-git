"""API v2 统一响应信封 — 含 HATEOAS _links 导航。

所有 v2 端点返回此格式:
    {
        "data": <T>,
        "meta": {
            "api_version": "2.0.0",
            "page": 1,
            "page_size": 50,
            "total": 230,
            "pages": 5,
            "took_ms": 12.3
        },
        "_links": {
            "self": {"href": "/api/v2/sessions?page=1"},
            "next": {"href": "/api/v2/sessions?page=2"},
            "prev": null
        }
    }
"""

from __future__ import annotations

from typing import Any
from urllib.parse import urlencode, urlparse

V2_API_VERSION = "2.0.0"


def build_meta(
    request_url: str,
    page: int = 1,
    page_size: int = 50,
    total: int = 0,
    took_ms: float = 0.0,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """构建 v2 响应的 meta 部分。

    Args:
        request_url: 完整请求 URL (用于生成 _links)
        page: 当前页码
        page_size: 每页条数
        total: 总记录数
        took_ms: 查询耗时 (毫秒)
        extra: 额外元数据
    """
    pages = max(1, (total + page_size - 1) // page_size) if total > 0 else 1
    meta: dict[str, Any] = {
        "api_version": V2_API_VERSION,
        "page": page,
        "page_size": page_size,
        "total": total,
        "pages": pages,
        "took_ms": round(took_ms, 2),
    }
    if extra:
        meta.update(extra)
    return meta


def build_links(request_url: str, page: int, page_size: int, total: int) -> dict[str, Any]:
    """构建 HATEOAS _links 导航。

    生成 self / first / last / next / prev 链接。
    """
    parsed = urlparse(request_url)
    base_path = parsed.path
    links: dict[str, Any] = {}

    def _page_url(p: int) -> str:
        params: dict[str, Any] = {"page": p, "page_size": page_size}
        return f"{base_path}?{urlencode(params)}"

    links["self"] = {"href": _page_url(page)}

    pages = max(1, (total + page_size - 1) // page_size) if total > 0 else 1
    links["first"] = {"href": _page_url(1)}
    links["last"] = {"href": _page_url(pages)}

    if page > 1:
        links["prev"] = {"href": _page_url(page - 1)}
    else:
        links["prev"] = None

    if page < pages:
        links["next"] = {"href": _page_url(page + 1)}
    else:
        links["next"] = None

    return links


class V2Response:
    """v2 响应构建器 — 提供一致的 JSON 响应格式。

    用法:
        @router.get("/api/v2/sessions")
        async def list_sessions(...):
            ...
            return V2Response.ok(data=items, meta=meta, links=links)
    """

    @staticmethod
    def ok(
        data: Any,
        meta: dict[str, Any] | None = None,
        links: dict[str, Any] | None = None,
        status_code: int = 200,
    ) -> dict[str, Any]:
        return {
            "data": data,
            "meta": meta or {"api_version": V2_API_VERSION},
            "_links": links or {},
        }

    @staticmethod
    def created(
        data: Any,
        location: str | None = None,
    ) -> dict[str, Any]:
        links = {}
        if location:
            links["self"] = {"href": location}
        return {
            "data": data,
            "meta": {"api_version": V2_API_VERSION},
            "_links": links,
        }

    @staticmethod
    def error(
        code: int,
        message: str,
        detail: Any = None,
    ) -> dict[str, Any]:
        return {
            "data": None,
            "meta": {
                "api_version": V2_API_VERSION,
                "error": {
                    "code": code,
                    "message": message,
                    "detail": detail,
                },
            },
            "_links": {},
        }

    @staticmethod
    def batch_result(
        results: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """批量操作结果 — 汇总每个子操作的状态。"""
        success_count = sum(1 for r in results if r.get("status") == "ok")
        fail_count = len(results) - success_count
        return {
            "data": results,
            "meta": {
                "api_version": V2_API_VERSION,
                "batch_total": len(results),
                "batch_success": success_count,
                "batch_failed": fail_count,
            },
            "_links": {},
        }


def v2_list_response(
    items: list[Any],
    total: int,
    request_url: str,
    page: int = 1,
    page_size: int = 50,
    took_ms: float = 0.0,
    extra_meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """快速构建 v2 列表响应 — 自动计算 meta 和 _links。

    Args:
        items: 数据列表
        total: 总记录数
        request_url: 请求 URL
        page: 当前页码
        page_size: 每页条数
        took_ms: 查询耗时
        extra_meta: 额外元数据
    """
    meta = build_meta(request_url, page, page_size, total, took_ms, extra_meta)
    links = build_links(request_url, page, page_size, total)
    return V2Response.ok(data=items, meta=meta, links=links)
