"""WebSocket 路由 — 4 个实时推送端点。

端点:
    WS /ws/overview    — KPI 概览实时更新、新会话通知
    WS /ws/alerts      — 预算阈值告警、异常检测告警实时推送
    WS /ws/agent       — Agent 分析执行进度
    WS /ws/chat        — 聊天流式 (SSE 补充)

认证: JWT token 通过 query param 传递 (?token=xxx)
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

from src.api.websocket import (
    CHANNEL_AGENT,
    CHANNEL_ALERTS,
    CHANNEL_CHAT,
    CHANNEL_OVERVIEW,
    HEARTBEAT_INTERVAL,
    ws_manager,
)

logger = logging.getLogger("cost_control.ws.routes")

router = APIRouter()


# ── JWT Token 验证 ────────────────────────────────────────────────────────────


async def _verify_token(token: str) -> dict[str, Any] | None:
    """验证 WebSocket 连接的 JWT token。

    Returns:
        payload dict 如果验证通过，None 如果无效。
    """
    if not token:
        return None
    try:
        from src.core.security import get_jwt_handler
        jwt_handler = get_jwt_handler()
        payload = jwt_handler.decode_token(token, token_type="access")
        return payload
    except Exception:
        logger.warning("WS 认证失败: token 无效或已过期")
        return None


# ── WebSocket 连接生命周期处理 ────────────────────────────────────────────────


async def _ws_lifecycle(
    ws: WebSocket,
    channel: str,
    user_id: str,
    subscription_id: str = "",
) -> None:
    """WebSocket 连接生命周期管理 — 心跳 + 消息分发。

    所有 4 个 WS 端点共用此实现。
    """
    try:
        conn = await ws_manager.connect(ws, user_id, channel, subscription_id)
    except ValueError as exc:
        # 连接限制或无效频道 — 发送错误并关闭
        await ws.accept()
        await ws.send_json({"type": "error", "message": str(exc)})
        await ws.close()
        return

    try:
        while True:
            # 等待客户端消息 (心跳 / 订阅更新 / ping)
            try:
                raw = await asyncio.wait_for(
                    ws.receive_text(),
                    timeout=HEARTBEAT_INTERVAL + 10,
                )
            except TimeoutError:
                # 超时 — 发送 ping 并检查心跳
                try:
                    await ws.send_json({"type": "ping", "timestamp": asyncio.get_event_loop().time()})
                except Exception:
                    break
                continue

            # 解析客户端消息
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                await ws.send_json({"type": "error", "message": "无效的 JSON"})
                continue

            msg_type = msg.get("type", "")

            if msg_type == "pong":
                await ws_manager.heartbeat(conn)

            elif msg_type == "subscribe":
                # 客户端切换订阅 (如 chat 频道切换到新 session)
                new_sub_id = msg.get("subscription_id", "")
                if new_sub_id:
                    conn.subscription_id = new_sub_id
                    await ws.send_json({
                        "type": "subscribed",
                        "subscription_id": new_sub_id,
                    })

            elif msg_type == "ping":
                await ws.send_json({"type": "pong"})
                await ws_manager.heartbeat(conn)

            else:
                # 未知消息类型 — 静默忽略
                pass

    except WebSocketDisconnect:
        logger.debug("WS 客户端断开: user=%s channel=%s", user_id, channel)
    except Exception:
        logger.exception("WS 异常: user=%s channel=%s", user_id, channel)
    finally:
        await ws_manager.disconnect(conn)


# ── 端点 ──────────────────────────────────────────────────────────────────────


@router.websocket("/ws/overview")
async def ws_overview(
    ws: WebSocket,
    token: str = Query(..., description="JWT access token"),
) -> None:
    """概览实时更新 — KPI 变化、新会话通知。

    推送事件:
        - kpi_update: 总成本/会话数/活跃预算等指标变化
        - new_session: 检测到新会话
        - cost_spike: 成本异常飙升
    """
    payload = await _verify_token(token)
    if not payload:
        await ws.accept()
        await ws.send_json({"type": "error", "message": "认证失败"})
        await ws.close()
        return

    user_id = payload.get("sub", "anonymous")
    await _ws_lifecycle(ws, CHANNEL_OVERVIEW, user_id)


@router.websocket("/ws/alerts")
async def ws_alerts(
    ws: WebSocket,
    token: str = Query(..., description="JWT access token"),
) -> None:
    """告警实时推送 — 预算阈值告警、异常检测告警。

    推送事件:
        - budget_alert: 预算消耗超过阈值
        - anomaly_alert: 异常检测发现异常
        - alert_resolved: 告警已解除
    """
    payload = await _verify_token(token)
    if not payload:
        await ws.accept()
        await ws.send_json({"type": "error", "message": "认证失败"})
        await ws.close()
        return

    user_id = payload.get("sub", "anonymous")
    await _ws_lifecycle(ws, CHANNEL_ALERTS, user_id)


@router.websocket("/ws/agent")
async def ws_agent(
    ws: WebSocket,
    token: str = Query(..., description="JWT access token"),
    plan_id: str = Query("", description="指定 Agent Plan ID 订阅"),
) -> None:
    """Agent 执行进度 — 分析阶段、执行步骤、完成通知。

    推送事件:
        - plan_created: 新分析计划创建
        - step_started: 执行步骤开始
        - step_progress: 步骤进度更新 (百分比)
        - step_completed: 步骤完成
        - plan_completed: 分析计划全部完成
        - plan_failed: 分析执行失败

    Query params:
        plan_id: 可选，订阅特定 Plan 的执行进度，为空则订阅所有
    """
    payload = await _verify_token(token)
    if not payload:
        await ws.accept()
        await ws.send_json({"type": "error", "message": "认证失败"})
        await ws.close()
        return

    user_id = payload.get("sub", "anonymous")
    await _ws_lifecycle(ws, CHANNEL_AGENT, user_id, subscription_id=plan_id)


@router.websocket("/ws/chat")
async def ws_chat(
    ws: WebSocket,
    token: str = Query(..., description="JWT access token"),
    session_id: str = Query("", description="Chat Session ID"),
) -> None:
    """聊天流式 — WebSocket 版 (已有 SSE，此端点用于双向通信)。

    推送事件:
        - message_chunk: 流式响应片段
        - message_complete: 消息生成完成
        - typing: 对方正在输入

    客户端可发送:
        - user_message: 用户消息
        - cancel: 取消当前生成
    """
    payload = await _verify_token(token)
    if not payload:
        await ws.accept()
        await ws.send_json({"type": "error", "message": "认证失败"})
        await ws.close()
        return

    user_id = payload.get("sub", "anonymous")
    await _ws_lifecycle(ws, CHANNEL_CHAT, user_id, subscription_id=session_id)
