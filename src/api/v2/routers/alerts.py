"""API v2 — Alerts 端点。

v2 改进：
    - 批量确认/删除告警
    - 统一过滤语法
    - HATEOAS _links
"""

from __future__ import annotations

import time
from typing import Any

from fastapi import APIRouter, Depends, Request

from src.api.v2.query import v2_list_params
from src.api.v2.response import V2Response, v2_list_response

router = APIRouter()


@router.get("")
async def list_alerts(
    request: Request,
    params: dict[str, Any] = Depends(v2_list_params),
) -> dict[str, Any]:
    """v2 告警列表。

    示例:
        GET /api/v2/alerts?filter[severity]=critical&sort=-created_at&page=1&page_size=20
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
        "id", "rule_name", "severity", "alert_level", "message",
        "created_at", "acknowledged", "acknowledged_at", "session_id",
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
    count_sql = f"SELECT COUNT(*) FROM alert_log {where_sql}"
    query_sql = f"SELECT * FROM alert_log {where_sql} {order_sql} LIMIT ? OFFSET ?"

    total_row = db.fetch_one(count_sql, tuple(where_params))
    total: int = total_row[0] if total_row else 0

    rows = db.fetch_all(query_sql, tuple(where_params) + (limit, offset))
    all_alerts = [dict(row) for row in rows]

    # 稀疏字段集
    page_items = all_alerts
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


@router.get("/{alert_id}")
async def get_alert(
    request: Request,
    alert_id: str,
) -> dict[str, Any]:
    """v2 单个告警详情。"""
    from src.core.database import get_db

    db = get_db()
    row = db.execute("SELECT * FROM alert_log WHERE id = ?", (alert_id,)).fetchone()

    if not row:
        return V2Response.error(404, f"告警 {alert_id} 不存在")

    return V2Response.ok(
        data=dict(row),
        links={"self": {"href": str(request.url)}},
    )


# ── 批量操作 ──────────────────────────────────────────────────────────────────


@router.post("/batch")
async def batch_alerts(
    request: Request,
    body: dict[str, Any],
) -> dict[str, Any]:
    """v2 告警批量操作。

    请求体:
        {
            "action": "acknowledge",    // acknowledge | delete
            "ids": ["alert-1", "alert-2"]
        }
    """
    from src.core.database import get_db

    action = body.get("action", "")
    ids = body.get("ids", [])

    if not ids:
        return V2Response.error(400, "ids 不能为空")

    db = get_db()
    results: list[dict[str, Any]] = []

    if action == "acknowledge":
        for aid in ids:
            try:
                db.execute(
                    "UPDATE alert_log SET acknowledged = 1, acknowledged_at = datetime('now') WHERE id = ?",
                    (aid,),
                )
                db.commit()
                results.append({"id": aid, "status": "ok"})
            except Exception as exc:
                results.append({"id": aid, "status": "error", "error": str(exc)})

    elif action == "delete":
        for aid in ids:
            try:
                db.execute("DELETE FROM alert_log WHERE id = ?", (aid,))
                db.commit()
                results.append({"id": aid, "status": "ok"})
            except Exception as exc:
                results.append({"id": aid, "status": "error", "error": str(exc)})

    else:
        return V2Response.error(400, f"不支持的批量操作: {action}")

    return V2Response.batch_result(results)

