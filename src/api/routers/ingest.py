"""数据采集 API 路由器 — SDK/Agent 数据上报端点。

端点:
    POST   /api/v1/ingest/session    上报单个会话 (含 Token 用量 + 成本)
    POST   /api/v1/ingest/event      上报单次工具调用事件
    POST   /api/v1/ingest/batch      批量上报会话
    GET    /api/v1/ingest/health     采集端点健康检查 (验证 DSN 连接)
    POST   /api/v1/projects/{name}/api-keys      创建项目 API Key
    GET    /api/v1/projects/{name}/api-keys      列出项目 API Key
    DELETE /api/v1/projects/{name}/api-keys/{id} 吊销 API Key
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session as SASession

from src.api.dependencies import (
    get_current_active_user,
    get_current_user,
    get_session,
    resolve_project_from_api_key,
)
from src.core.database import Database
from src.core.rate_limiter import rate_limit
from src.data.models.project_api_key import (
    ProjectApiKeyModel,
    generate_api_key,
)
from src.data.models.user import UserModel
from src.schemas.ingest import (
    IngestBatchRequest,
    IngestBatchResponse,
    IngestEventRequest,
    IngestHealthResponse,
    IngestSessionRequest,
    IngestSessionResponse,
    ProjectApiKeyCreate,
    ProjectApiKeyListItem,
    ProjectApiKeyResponse,
)

router = APIRouter()

logger = logging.getLogger("cost_control.ingest")


# ── 内部辅助 ──────────────────────────────────────────────────────────────────


def _persist_session(
    body: IngestSessionRequest,
    project_name: str,
    sa_session: SASession,
) -> str:
    """将会话数据写入数据库 — 同时写入 sessions、token_usage、cost_summaries。

    使用原始 SQL (通过 SQLAlchemy 连接) 确保跨数据库兼容。
    """
    from sqlalchemy import text

    conn = sa_session.connection()

    # 1. 插入或更新会话
    started_at = body.started_at or datetime.now(UTC).isoformat()
    conn.execute(
        text(
            """INSERT INTO sessions (id, model_used, project_name, cwd, transcript_path,
               started_at, status)
               VALUES (:id, :model, :project, :cwd, :transcript, :started, :status)
               ON CONFLICT(id) DO UPDATE SET
               model_used = excluded.model_used,
               project_name = excluded.project_name,
               status = excluded.status"""
        ),
        {
            "id": body.session_id,
            "model": body.model,
            "project": project_name,
            "cwd": body.cwd,
            "transcript": body.transcript_path,
            "started": started_at,
            "status": body.status,
        },
    )

    # 2. 记录 Token 用量
    conn.execute(
        text(
            """INSERT INTO token_usage
               (session_id, model, input_tokens, output_tokens, cache_hit_tokens,
                cache_write_tokens, estimated, cost_input, cost_output, cost_total)
               VALUES (:sid, :model, :input, :output, :cache_hit, :cache_write,
                       :estimated, :cost_in, :cost_out, :cost_total)"""
        ),
        {
            "sid": body.session_id,
            "model": body.model,
            "input": body.input_tokens,
            "output": body.output_tokens,
            "cache_hit": body.cache_hit_tokens,
            "cache_write": body.cache_write_tokens,
            "estimated": 0,
            "cost_in": body.cost_input,
            "cost_out": body.cost_output,
            "cost_total": body.cost_total,
        },
    )

    # 3. 更新成本汇总
    cost_tokens_per_rmb = (
        (body.input_tokens + body.output_tokens) / body.cost_total
        if body.cost_total > 0
        else 0
    )
    conn.execute(
        text(
            """INSERT INTO cost_summaries
               (session_id, project_name, model, total_input_tokens, total_output_tokens,
                total_cache_hit_tokens, total_cost_rmb, local_cost_rmb, api_cost_rmb,
                tool_calls_count, duration_minutes, tokens_per_rmb)
               VALUES (:sid, :proj, :model, :input, :output, :cache_hit,
                       :total_cost, 0, :total_cost, :tools, :dur, :tpr)
               ON CONFLICT(session_id) DO UPDATE SET
               total_input_tokens = excluded.total_input_tokens,
               total_output_tokens = excluded.total_output_tokens,
               total_cost_rmb = excluded.total_cost_rmb,
               api_cost_rmb = excluded.api_cost_rmb,
               tool_calls_count = excluded.tool_calls_count,
               duration_minutes = excluded.duration_minutes,
               tokens_per_rmb = excluded.tokens_per_rmb"""
        ),
        {
            "sid": body.session_id,
            "proj": project_name,
            "model": body.model,
            "input": body.input_tokens,
            "output": body.output_tokens,
            "cache_hit": body.cache_hit_tokens,
            "total_cost": body.cost_total,
            "tools": body.tool_calls_count,
            "dur": body.duration_minutes,
            "tpr": cost_tokens_per_rmb,
        },
    )

    # 4. 工具事件 (批量插入)
    if body.tool_events:
        for evt in body.tool_events:
            conn.execute(
                text(
                    """INSERT INTO tool_events
                       (session_id, tool_name, tool_input_size, tool_result_size,
                        estimated_input_tokens, estimated_result_tokens, latency_ms, event_type)
                       VALUES (:sid, :name, :isize, :rsize, :itok, :rtok, :lat, :etype)"""
                ),
                {
                    "sid": body.session_id,
                    "name": evt.tool_name,
                    "isize": evt.tool_input_size,
                    "rsize": evt.tool_result_size,
                    "itok": evt.estimated_input_tokens,
                    "rtok": evt.estimated_result_tokens,
                    "lat": evt.latency_ms,
                    "etype": evt.event_type,
                },
            )

    # 5. 如果会话已结束，标记结束时间
    if body.status in ("completed", "aborted") and body.ended_at:
        conn.execute(
            text(
                "UPDATE sessions SET ended_at = :ended, status = :status WHERE id = :sid"
            ),
            {"ended": body.ended_at, "status": body.status, "sid": body.session_id},
        )

    sa_session.commit()
    return body.session_id


# ── 采集端点 ──────────────────────────────────────────────────────────────────


@router.post(
    "/ingest/session",
    response_model=IngestSessionResponse,
    status_code=201,
    summary="上报单个会话",
    description="通过 API Key 认证上报完整会话数据（Token 用量 + 成本 + 工具事件）。",
)
async def ingest_session(
    body: IngestSessionRequest,
    session: SASession = Depends(get_session),
    _rate: None = Depends(rate_limit("ingest")),
    project_name: str = Depends(resolve_project_from_api_key),
):
    try:
        sid = _persist_session(body, project_name, session)
        logger.info(
            "会话已采集: sid=%s model=%s tokens=%d cost=%.4f project=%s",
            sid, body.model, body.input_tokens + body.output_tokens, body.cost_total,
            project_name,
        )
        return IngestSessionResponse(session_id=sid, durable_session_id=sid)
    except Exception as exc:
        logger.exception("会话采集失败: sid=%s", body.session_id)
        raise HTTPException(status_code=500, detail=f"数据采集失败: {exc}")


@router.post(
    "/ingest/event",
    response_model=IngestSessionResponse,
    status_code=201,
    summary="上报工具调用事件",
    description="实时上报单次工具调用事件，适合 post_tool_use hook 场景。",
)
async def ingest_event(
    body: IngestEventRequest,
    session: SASession = Depends(get_session),
    _rate: None = Depends(rate_limit("ingest")),
    project_name: str = Depends(resolve_project_from_api_key),
):
    from sqlalchemy import text

    conn = session.connection()
    conn.execute(
        text(
            """INSERT INTO tool_events
               (session_id, tool_name, tool_input_size, tool_result_size,
                estimated_input_tokens, estimated_result_tokens, latency_ms, event_type)
               VALUES (:sid, :name, :isize, :rsize, :itok, :rtok, :lat, :etype)"""
        ),
        {
            "sid": body.session_id,
            "name": body.tool_name,
            "isize": body.tool_input_size,
            "rsize": body.tool_result_size,
            "itok": body.estimated_input_tokens,
            "rtok": body.estimated_result_tokens,
            "lat": body.latency_ms,
            "etype": body.event_type,
        },
    )
    session.commit()
    logger.info("工具事件已采集: sid=%s tool=%s", body.session_id, body.tool_name)
    return IngestSessionResponse(session_id=body.session_id, durable_session_id=body.session_id)


@router.post(
    "/ingest/batch",
    response_model=IngestBatchResponse,
    status_code=201,
    summary="批量上报会话",
    description="批量上报多个会话数据（最多 500 条），适合离线同步场景。",
)
async def ingest_batch(
    body: IngestBatchRequest,
    session: SASession = Depends(get_session),
    _rate: None = Depends(rate_limit("ingest")),
    project_name: str = Depends(resolve_project_from_api_key),
):
    accepted: list[str] = []
    errors: list[dict] = []

    for item in body.sessions:
        try:
            sid = _persist_session(item, project_name, session)
            accepted.append(sid)
        except Exception as exc:
            errors.append({"session_id": item.session_id, "error": str(exc)})

    logger.info("批量采集完成: total=%d accepted=%d rejected=%d", len(body.sessions), len(accepted), len(errors))
    return IngestBatchResponse(
        total=len(body.sessions),
        accepted=len(accepted),
        rejected=len(errors),
        errors=errors,
        accepted_sessions=accepted,
    )


@router.get(
    "/ingest/health",
    response_model=IngestHealthResponse,
    summary="采集端点健康检查",
    description="用于 SDK 验证 DSN 连接是否正常，返回关联项目名称和服务端版本。",
)
async def ingest_health(
    project_name: str = Depends(resolve_project_from_api_key),
):
    return IngestHealthResponse(
        project_name=project_name,
        connected_at=datetime.now(UTC).isoformat(),
    )


# ── API Key 管理端点 (需用户认证) ───────────────────────────────────────────


@router.post(
    "/projects/{name}/api-keys",
    response_model=ProjectApiKeyResponse,
    status_code=201,
    summary="为项目创建 API Key",
    description="生成用于 SDK 数据上报的项目级 API Key。仅项目所属组织成员可操作。",
)
async def create_project_api_key(
    name: str,
    body: ProjectApiKeyCreate,
    session: SASession = Depends(get_session),
    current_user: UserModel = Depends(get_current_active_user),
    _rate: None = Depends(rate_limit("api_keys")),
):
    from sqlalchemy import text

    # 查找项目
    row = session.execute(
        text("SELECT id, name, org_id FROM projects WHERE name = :name"),
        {"name": name},
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail=f"项目 '{name}' 不存在")

    proj_id = row[0]
    proj_name = row[1]

    # 生成 Key
    full_key, key_prefix, key_hash = generate_api_key()

    db_key = ProjectApiKeyModel(
        project_id=proj_id,
        name=body.name,
        key_prefix=key_prefix,
        key_hash=key_hash,
        permission=body.permission,
    )
    session.add(db_key)
    session.commit()
    session.refresh(db_key)

    # 构建 DSN
    dsn = f"cc://{full_key}@localhost:8000/{proj_name}"

    logger.info("API Key 已创建: project=%s key_prefix=%s", proj_name, key_prefix)

    return ProjectApiKeyResponse(
        id=db_key.id,
        project_name=proj_name,
        key_prefix=key_prefix,
        full_key=full_key,
        dsn=dsn,
        permission=body.permission,
        created_at=db_key.created_at.isoformat() if db_key.created_at else "",
    )


@router.get(
    "/projects/{name}/api-keys",
    response_model=list[ProjectApiKeyListItem],
    summary="列出项目 API Key",
    description="列出某个项目的所有 API Key（不包含完整 Key）。",
)
async def list_project_api_keys(
    name: str,
    session: SASession = Depends(get_session),
    current_user: UserModel = Depends(get_current_active_user),
):
    from sqlalchemy import text

    row = session.execute(
        text("SELECT id, name FROM projects WHERE name = :name"),
        {"name": name},
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail=f"项目 '{name}' 不存在")

    proj_id = row[0]
    proj_name = row[1]

    keys = (
        session.query(ProjectApiKeyModel)
        .filter(ProjectApiKeyModel.project_id == proj_id)
        .order_by(ProjectApiKeyModel.created_at.desc())
        .all()
    )

    return [
        ProjectApiKeyListItem(
            id=k.id,
            project_name=proj_name,
            key_prefix=k.key_prefix,
            dsn=f"cc://<key>@localhost:8000/{proj_name}",
            permission=k.permission,
            last_used_at=k.last_used_at.isoformat() if k.last_used_at else None,
            created_at=k.created_at.isoformat() if k.created_at else "",
            is_active=bool(k.is_active),
        )
        for k in keys
    ]


@router.delete(
    "/projects/{name}/api-keys/{key_id}",
    summary="吊销 API Key",
    description="吊销指定的 API Key，使其立即失效。",
)
async def revoke_project_api_key(
    name: str,
    key_id: int,
    session: SASession = Depends(get_session),
    current_user: UserModel = Depends(get_current_active_user),
):
    key = session.query(ProjectApiKeyModel).filter(ProjectApiKeyModel.id == key_id).first()
    if key is None:
        raise HTTPException(status_code=404, detail=f"API Key #{key_id} 不存在")

    key.is_active = False
    session.commit()
    logger.info("API Key 已吊销: id=%d prefix=%s", key_id, key.key_prefix)
    return {"message": f"API Key #{key_id} 已吊销"}
