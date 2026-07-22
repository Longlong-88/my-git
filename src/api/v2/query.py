"""API v2 统一查询参数 — 过滤 / 排序 / 分页 / 字段选择。

设计原则：
    - 所有 v2 列表端点共享同一套查询语法，消除各端点各自实现的碎片化
    - 支持 offset 和 cursor 两种分页模式，客户端可按需选择
    - 稀疏字段集减少不必要的数据传输，移动端尤其受益

查询语法速查：
    过滤   ?filter[status]=active&filter[model]=claude-opus-4-8
    排序   ?sort=-created_at,+name           （- 降序, + 升序）
    分页   ?page=1&page_size=50              （offset 模式）
           ?cursor=eyJpZCI6MTB9&limit=50     （cursor 模式）
    字段   ?fields=id,name,status,created_at
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from fastapi import Query, Request

# ── 过滤语法 ──────────────────────────────────────────────────────────────────

@dataclass
class FilterSet:
    """解析后的过滤条件集合。

    支持的操作符：
        eq (默认) — 精确匹配
        like      — 模糊匹配 (ILIKE)
        gt / gte  — 大于 / 大于等于
        lt / lte  — 小于 / 小于等于
        in        — 包含于列表 (逗号分隔)
        ne        — 不等于
    """

    conditions: list[dict[str, Any]] = field(default_factory=list)

    @classmethod
    def from_query_params(cls, request: Request) -> FilterSet:
        """从请求 query string 解析 filter[...]=... 格式。

        URL 示例:
            ?filter[status]=active
            ?filter[model]=claude-opus-4-8
            ?filter[total_tokens__gte]=1000
            ?filter[status__in]=active,paused
        """
        conditions: list[dict[str, Any]] = []
        for key, values in request.query_params.multi_items():
            if not key.startswith("filter["):
                continue
            # 提取 field 和可选的 operator
            inner = key[7:].rstrip("]")  # 去掉 'filter[' 和 ']'
            if "__" in inner:
                field_name, operator = inner.rsplit("__", 1)
            else:
                field_name, operator = inner, "eq"

            for value in values:
                if isinstance(value, str):
                    conditions.append({
                        "field": field_name,
                        "op": operator,
                        "value": _coerce_value(value, operator),
                    })

        return cls(conditions=conditions)

    def to_sqlalchemy_filters(self) -> list[dict[str, Any]]:
        """转换为 SQLAlchemy 可用的过滤条件列表。"""
        return self.conditions

    def __bool__(self) -> bool:
        return len(self.conditions) > 0


def _coerce_value(raw: str, operator: str) -> Any:
    """将字符串值转换为合适的 Python 类型。"""
    if operator == "in":
        return [v.strip() for v in raw.split(",") if v.strip()]
    # 尝试布尔
    if raw.lower() in ("true", "false"):
        return raw.lower() == "true"
    # 尝试整数
    try:
        return int(raw)
    except ValueError:
        pass
    # 尝试浮点
    try:
        return float(raw)
    except ValueError:
        pass
    return raw


# ── 排序语法 ──────────────────────────────────────────────────────────────────

@dataclass
class SortSpec:
    """排序规格。

    URL 示例:
        ?sort=-created_at         → SortSpec(field="created_at", desc=True)
        ?sort=+name,-created_at   → 多字段排序 (逗号分隔)
    """

    orders: list[tuple[str, bool]] = field(default_factory=list)
    # 每个元素: (field_name, is_desc)

    @classmethod
    def from_query_string(cls, sort_str: str | None) -> SortSpec:
        """解析 ?sort=-created_at,+name 格式。"""
        if not sort_str:
            return cls()
        orders: list[tuple[str, bool]] = []
        for part in sort_str.split(","):
            part = part.strip()
            if not part:
                continue
            if part.startswith("-"):
                orders.append((part[1:], True))
            elif part.startswith("+"):
                orders.append((part[1:], False))
            else:
                orders.append((part, False))
        return cls(orders=orders)

    def __bool__(self) -> bool:
        return len(self.orders) > 0


# ── 分页语法 ──────────────────────────────────────────────────────────────────

@dataclass
class PageParams:
    """offset 分页参数。"""

    page: int = 1
    page_size: int = 50

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


@dataclass
class CursorParams:
    """cursor 分页参数。"""

    cursor: str | None = None
    limit: int = 50


# ── 稀疏字段集 ────────────────────────────────────────────────────────────────

@dataclass
class FieldSelector:
    """稀疏字段集 — 仅返回客户端请求的字段。

    URL 示例:
        ?fields=id,name,status
    """

    fields: set[str] = field(default_factory=set)

    @classmethod
    def from_query_string(cls, fields_str: str | None) -> FieldSelector:
        if not fields_str:
            return cls()
        return cls(fields={f.strip() for f in fields_str.split(",") if f.strip()})

    def select(self, data: dict[str, Any]) -> dict[str, Any]:
        """从 dict 中仅保留请求的字段。"""
        if not self.fields:
            return data
        return {k: v for k, v in data.items() if k in self.fields}

    def __bool__(self) -> bool:
        return len(self.fields) > 0


# ── FastAPI 依赖注入 ──────────────────────────────────────────────────────────


async def v2_list_params(
    request: Request,
    page: int = Query(1, ge=1, description="页码 (1-based)"),
    page_size: int = Query(50, ge=1, le=500, description="每页条数"),
    sort: str | None = Query(None, description="排序: -created_at,+name"),
    fields: str | None = Query(None, description="稀疏字段: id,name,status"),
    cursor: str | None = Query(None, description="游标分页 token"),
) -> dict[str, Any]:
    """v2 列表端点统一查询参数依赖。

    用法:
        @router.get("/api/v2/sessions")
        async def list_sessions(params: dict = Depends(v2_list_params)):
            ...
    """
    return {
        "filters": FilterSet.from_query_params(request),
        "sort": SortSpec.from_query_string(sort),
        "page": PageParams(page=page, page_size=page_size),
        "cursor": CursorParams(cursor=cursor, limit=page_size),
        "fields": FieldSelector.from_query_string(fields),
        "raw_sort": sort,
        "raw_fields": fields,
    }
