"""API v2 — Sessions 端点。

v2 改进：
    - 统一 ?filter[model]=xxx&filter[status]=active 过滤
    - 统一 ?sort=-created_at 排序
    - 支持 offset 和 cursor 两种分页
    - 稀疏字段集 ?fields=id,model,cost
    - HATEOAS _links 导航
"""

from __future__ import annotations

import time
from typing import Any

from fastapi import APIRouter, Depends, Query, Request

from src.api.v2.query import v2_list_params
from src.api.v2.response import V2Response, v2_list_response

router = APIRouter()


@router.get("")
async def list_sessions(
    request: Request,
    params: dict[str, Any] = Depends(v2_list_params),
) -> dict[str, Any]:
    """v2 会话列表 — 支持统一过滤/排序/分页/字段选择。

    示例:
        GET /api/v2/sessions?filter[model_used]=claude-opus-4-8&sort=-started_at&page=1&page_size=20&fields=id,model_used,total_cost
    """
    from src.data import get_session
    from src.data.repositories.session_repo import SessionRepository

    t0 = time.monotonic()

    page_params = params["page"]
    filters = params["filters"]
    sort = params["sort"]
    fields = params["fields"]

    session = get_session()
    try:
        repo = SessionRepository(session)

        # 数据库层过滤/排序/分页 — 不再全量加载到内存
        items, total = repo.list_filtered(
            filters=filters.conditions if filters else None,
            sort_orders=sort.orders if sort else None,
            limit=page_params.page_size,
            offset=page_params.offset,
        )

        # 转为 dict
        page_items = [
            {c.name: getattr(item, c.name) for c in item.__table__.columns}
            for item in items
        ]

        # 稀疏字段集
        if fields:
            page_items = [fields.select(item) for item in page_items]
    finally:
        session.close()

    took_ms = (time.monotonic() - t0) * 1000
    return v2_list_response(
        items=page_items,
        total=total,
        request_url=str(request.url),
        page=page_params.page,
        page_size=page_params.page_size,
        took_ms=took_ms,
        extra_meta={"filter_count": len(filters.conditions) if filters else 0},
    )


@router.get("/{session_id}")
async def get_session(
    request: Request,
    session_id: str,
    fields: str | None = Query(None, description="稀疏字段: id,model_used,total_cost"),
) -> dict[str, Any]:
    """v2 单个会话详情。"""
    from src.api.v2.query import FieldSelector
    from src.data import get_session as _get_sess
    from src.data.repositories.session_repo import SessionRepository

    s = _get_sess()
    try:
        repo = SessionRepository(s)
        session = repo.find_by_id(session_id)

        if not session:
            return V2Response.error(404, f"会话 {session_id} 不存在")

        data = {c.name: getattr(session, c.name) for c in session.__table__.columns}
    finally:
        s.close()

    selector = FieldSelector.from_query_string(fields)
    if selector:
        data = selector.select(data)

    return V2Response.ok(
        data=data,
        links={"self": {"href": str(request.url)}},
    )


# ── 批量操作 ──────────────────────────────────────────────────────────────────


@router.post("/batch")
async def batch_sessions(
    request: Request,
    body: dict[str, Any],
) -> dict[str, Any]:
    """v2 会话批量操作。

    请求体:
        {
            "action": "delete",       // delete | export | tag
            "ids": ["sess-1", "sess-2"],
            "params": {}              // action 特定参数
        }
    """
    action = body.get("action", "")
    ids = body.get("ids", [])

    if not ids:
        return V2Response.error(400, "ids 不能为空")

    results: list[dict[str, Any]] = []

    if action == "delete":
        from src.core.database import get_db
        db = get_db()
        for sid in ids:
            try:
                db.execute("DELETE FROM sessions WHERE id = ?", (sid,))
                db.commit()
                results.append({"id": sid, "status": "ok"})
            except Exception as exc:
                results.append({"id": sid, "status": "error", "error": str(exc)})

    elif action == "export":
        from src.data import get_session as _get_sess
        from src.data.repositories.session_repo import SessionRepository
        s = _get_sess()
        try:
            repo = SessionRepository(s)
            exported: list[dict[str, Any]] = []
            for sid in ids:
                session = repo.find_by_id(sid)
                if session:
                    item_data: dict[str, Any] = {c.name: getattr(session, c.name) for c in session.__table__.columns}
                    exported.append(item_data)
                    results.append({"id": sid, "status": "ok"})
                else:
                    results.append({"id": sid, "status": "error", "error": "Not found"})
        finally:
            s.close()
        # 将导出数据附加到结果中
        if exported:
            results.insert(0, {"exported_data": exported, "count": len(exported)})

    else:
        return V2Response.error(400, f"不支持的批量操作: {action}")

    return V2Response.batch_result(results)
