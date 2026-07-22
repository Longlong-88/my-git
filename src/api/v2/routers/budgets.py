"""API v2 — Budgets 端点。

v2 改进：
    - 批量操作: POST /api/v2/budgets/batch (批量创建/更新/删除)
    - 统一查询语法
    - HATEOAS _links
"""

from __future__ import annotations

import time
from typing import Any

from fastapi import APIRouter, Depends, Request

from src.api.dependencies import get_current_user
from src.api.v2.query import v2_list_params
from src.api.v2.response import V2Response, v2_list_response
from src.core.permissions import require_role
from src.core.structured_logging import get_structured_logger

router = APIRouter()
logger = get_structured_logger("v2_budgets")


@router.get("")
async def list_budgets(
    request: Request,
    params: dict[str, Any] = Depends(v2_list_params),
    _user=Depends(get_current_user),
) -> dict[str, Any]:
    """v2 预算列表 — 支持统一过滤/排序/分页。

    示例:
        GET /api/v2/budgets?filter[status]=active&sort=-amount&page=1&page_size=20
    """
    from src.core.database import get_db

    t0 = time.monotonic()
    db = get_db()
    page_params = params["page"]
    filters = params["filters"]
    sort = params["sort"]
    fields = params["fields"]

    # 安全列名白名单
    _ALLOWED_COLS = frozenset({
        "id", "name", "amount", "spent", "remaining", "status",
        "created_at", "period", "alert_threshold_pct",
    })

    # 构建 WHERE 子句（参数化）
    where_clauses: list[str] = []
    where_params: list[Any] = []
    if filters:
        for cond in filters.conditions:
            col = cond["field"]
            op = cond["op"]
            val = cond["value"]
            if col not in _ALLOWED_COLS:
                continue
            if op == "eq":
                where_clauses.append(f"{col} = ?")
                where_params.append(val)
            elif op == "ne":
                where_clauses.append(f"{col} != ?")
                where_params.append(val)
            elif op == "like":
                where_clauses.append(f"{col} LIKE ?")
                where_params.append(f"%{val}%")
            elif op == "gt":
                where_clauses.append(f"{col} > ?")
                where_params.append(val)
            elif op == "gte":
                where_clauses.append(f"{col} >= ?")
                where_params.append(val)
            elif op == "lt":
                where_clauses.append(f"{col} < ?")
                where_params.append(val)
            elif op == "lte":
                where_clauses.append(f"{col} <= ?")
                where_params.append(val)
            elif op == "in" and isinstance(val, list):
                placeholders = ",".join("?" for _ in val)
                where_clauses.append(f"{col} IN ({placeholders})")
                where_params.extend(val)

    where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

    # 构建 ORDER BY（白名单校验）
    order_parts: list[str] = []
    if sort and sort.orders:
        for field_name, desc in sort.orders:
            if field_name in _ALLOWED_COLS:
                order_parts.append(f"{field_name} {'DESC' if desc else 'ASC'}")
    order_sql = f"ORDER BY {', '.join(order_parts)}" if order_parts else "ORDER BY created_at DESC"

    # 分页查询（数据库层）
    limit = page_params.page_size
    offset = page_params.offset
    count_sql = f"SELECT COUNT(*) FROM budgets {where_sql}"
    query_sql = f"SELECT * FROM budgets {where_sql} {order_sql} LIMIT ? OFFSET ?"

    total_row = db.fetch_one(count_sql, tuple(where_params))
    total: int = total_row[0] if total_row else 0

    rows = db.fetch_all(query_sql, tuple(where_params) + (limit, offset))
    all_budgets = [dict(row) for row in rows]

    # 稀疏字段集
    page_items = all_budgets
    if fields:
        page_items = [fields.select(item) for item in page_items]

    took_ms = (time.monotonic() - t0) * 1000
    return v2_list_response(
        items=page_items,
        total=total,
        request_url=str(request.url),
        page=page_params.page,
        page_size=page_params.page_size,
        took_ms=took_ms,
    )


@router.get("/{budget_id}")
async def get_budget(
    request: Request,
    budget_id: str,
    _user=Depends(get_current_user),
) -> dict[str, Any]:
    """v2 单个预算详情。"""
    from src.core.database import get_db

    db = get_db()
    row = db.execute("SELECT * FROM budgets WHERE id = ?", (budget_id,)).fetchone()

    if not row:
        return V2Response.error(404, f"预算 {budget_id} 不存在")

    return V2Response.ok(
        data=dict(row),
        links={"self": {"href": str(request.url)}},
    )


# ── 批量操作 ──────────────────────────────────────────────────────────────────


@router.post("/batch")
async def batch_budgets(
    request: Request,
    body: dict[str, Any],
    _perm: None = Depends(require_role("manager")),
) -> dict[str, Any]:
    """v2 预算批量操作。

    请求体:
        {
            "action": "create",       // create | update | delete
            "items": [
                {"name": "Q3 Budget", "amount": 500.0, "period": "monthly"},
                ...
            ],
            "params": {}              // action 特定参数
        }
    """
    from src.core.database import get_db

    action = body.get("action", "")
    items = body.get("items", [])

    if not items:
        return V2Response.error(400, "items 不能为空")

    db = get_db()
    results: list[dict[str, Any]] = []

    if action == "create":
        for item in items:
            try:
                import uuid
                new_id = str(uuid.uuid4())
                name = item.get("name", "Untitled")
                amount = item.get("amount", 0.0)
                period = item.get("period", "monthly")
                db.execute(
                    "INSERT INTO budgets (id, name, amount, period, status, created_at) "
                    "VALUES (?, ?, ?, ?, 'active', datetime('now'))",
                    (new_id, name, amount, period),
                )
                db.commit()
                results.append({"id": new_id, "status": "ok", "name": name})
            except Exception:
                logger.warning("批量创建预算失败 (name=%s)", item.get("name"))
                results.append({"id": item.get("id", "?"), "status": "error", "error": "操作失败"})

    elif action == "delete":
        for item in items:
            bid = item.get("id", "")
            try:
                db.execute("DELETE FROM budgets WHERE id = ?", (bid,))
                db.commit()
                results.append({"id": bid, "status": "ok"})
            except Exception:
                logger.warning("批量删除预算失败 (id=%s)", bid)
                results.append({"id": bid, "status": "error", "error": "操作失败"})

    elif action == "update":
        for item in items:
            bid = item.pop("id", "")
            if not bid:
                results.append({"id": "?", "status": "error", "error": "Missing id"})
                continue
            try:
                updates = {k: v for k, v in item.items() if k in ("name", "amount", "period", "status")}
                if updates:
                    set_clause = ", ".join(f"{k} = ?" for k in updates)
                    values = list(updates.values()) + [bid]
                    db.execute(f"UPDATE budgets SET {set_clause} WHERE id = ?", values)
                    db.commit()
                results.append({"id": bid, "status": "ok"})
            except Exception:
                logger.warning("批量删除预算失败 (id=%s)", bid)
                results.append({"id": bid, "status": "error", "error": "操作失败"})

    else:
        return V2Response.error(400, f"不支持的批量操作: {action}")

    return V2Response.batch_result(results)

