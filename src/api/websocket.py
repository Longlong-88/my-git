"""WebSocket 实时推送 — 连接管理与事件广播。

架构:
    WebSocketManager (单例)
    ├── overview_channel  → KPI 变化、新会话通知
    ├── alerts_channel    → 预算阈值告警、异常检测告警
    ├── agent_channel     → Agent 执行进度、步骤通知
    └── chat_channel      → 聊天流式 (SSE 补充)

安全:
    - JWT token 通过 query param 传递 (?token=xxx)
    - 连接时验证 token 有效性 (过期/吊销)
    - 心跳保活 (30s 间隔，60s 超时断开)
    - 单用户最大连接数限制 (默认 5)

用法:
    from src.api.websocket import ws_manager

    # 广播
    await ws_manager.broadcast("overview", {"type": "kpi_update", "data": {...}})

    # 单播
    await ws_manager.send_to_user("user-123", {"type": "alert", "data": {...}})
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import time
from typing import Any

from fastapi import WebSocket

logger = logging.getLogger("cost_control.ws")

# ── 频道常量 ──────────────────────────────────────────────────────────────────

CHANNEL_OVERVIEW = "overview"
CHANNEL_ALERTS = "alerts"
CHANNEL_AGENT = "agent"
CHANNEL_CHAT = "chat"

VALID_CHANNELS = frozenset({CHANNEL_OVERVIEW, CHANNEL_ALERTS, CHANNEL_AGENT, CHANNEL_CHAT})

# 连接配置
HEARTBEAT_INTERVAL = 30     # 心跳间隔 (秒)
HEARTBEAT_TIMEOUT = 60      # 心跳超时 (秒) — 超过此时间无心跳则断开
MAX_CONNS_PER_USER = 5      # 单用户最大连接数


# ── 连接表示 ──────────────────────────────────────────────────────────────────

class WSConnection:
    """单个 WebSocket 连接的元数据和状态。"""

    __slots__ = (
        "ws", "user_id", "channel", "connected_at",
        "last_heartbeat", "subscription_id",
    )

    def __init__(
        self,
        ws: WebSocket,
        user_id: str,
        channel: str,
        subscription_id: str = "",
    ) -> None:
        self.ws = ws
        self.user_id = user_id
        self.channel = channel
        self.connected_at = time.monotonic()
        self.last_heartbeat = time.monotonic()
        self.subscription_id = subscription_id

    def is_stale(self, timeout: float = HEARTBEAT_TIMEOUT) -> bool:
        """检查连接是否已超时 (心跳超时)。"""
        return (time.monotonic() - self.last_heartbeat) > timeout


# ── WebSocket 管理器 ──────────────────────────────────────────────────────────

class WebSocketManager:
    """WebSocket 连接管理器 (单例)。

    功能:
        - 按 channel 组织连接，支持广播到频道
        - 按 user_id 单播消息
        - 心跳检测 + 自动回收僵尸连接
        - 连接数统计
    """

    def __init__(self) -> None:
        # channel → set of WSConnection
        self._channels: dict[str, set[WSConnection]] = {
            CHANNEL_OVERVIEW: set(),
            CHANNEL_ALERTS: set(),
            CHANNEL_AGENT: set(),
            CHANNEL_CHAT: set(),
        }
        # user_id → set of WSConnection (用于单播)
        self._users: dict[str, set[WSConnection]] = {}
        self._lock = asyncio.Lock()
        self._cleanup_task: asyncio.Task[Any] | None = None

    # ── 连接生命周期 ──────────────────────────────────────────────────────

    async def connect(
        self,
        ws: WebSocket,
        user_id: str,
        channel: str,
        subscription_id: str = "",
    ) -> WSConnection:
        """接受 WebSocket 连接并注册到频道。

        Args:
            ws: FastAPI WebSocket 实例
            user_id: 认证用户 ID
            channel: 频道名称 (overview/alerts/agent/chat)
            subscription_id: 订阅标识 (chat 频道为 session_id 等)

        Returns:
            WSConnection: 连接对象

        Raises:
            ValueError: 无效频道 / 超过连接限制
        """
        if channel not in VALID_CHANNELS:
            raise ValueError(f"无效频道: {channel}")

        async with self._lock:
            # 检查单用户连接数限制
            user_conns = self._users.get(user_id, set())
            if len(user_conns) >= MAX_CONNS_PER_USER:
                raise ValueError(f"用户 {user_id} 连接数已达上限 ({MAX_CONNS_PER_USER})")

            # 接受连接
            await ws.accept()
            conn = WSConnection(ws, user_id, channel, subscription_id)

            # 注册到频道
            self._channels[channel].add(conn)
            if user_id not in self._users:
                self._users[user_id] = set()
            self._users[user_id].add(conn)

            logger.info(
                "WS 连接: user=%s channel=%s total_conns=%d",
                user_id, channel, self.total_connections,
            )

            # 发送欢迎消息
            await self._send_json(ws, {
                "type": "connected",
                "channel": channel,
                "user_id": user_id,
                "timestamp": time.time(),
            })

            return conn

    async def disconnect(self, conn: WSConnection) -> None:
        """移除连接并清理资源。"""
        async with self._lock:
            self._channels.get(conn.channel, set()).discard(conn)
            user_conns = self._users.get(conn.user_id, set())
            user_conns.discard(conn)
            if not user_conns:
                self._users.pop(conn.user_id, None)

        logger.info(
            "WS 断开: user=%s channel=%s total_conns=%d",
            conn.user_id, conn.channel, self.total_connections,
        )

        # 尝试关闭底层 WebSocket
        with contextlib.suppress(Exception):
            await conn.ws.close()

    # ── 消息发送 ──────────────────────────────────────────────────────────

    async def broadcast(self, channel: str, event: dict[str, Any]) -> int:
        """向频道内所有连接广播事件。

        Returns:
            int: 成功发送的连接数
        """
        conns = list(self._channels.get(channel, set()))
        sent = 0
        for conn in conns:
            try:
                await self._send_json(conn.ws, event)
                sent += 1
            except Exception:
                await self.disconnect(conn)
        return sent

    async def send_to_user(self, user_id: str, event: dict[str, Any]) -> int:
        """向特定用户的所有连接发送事件。

        Returns:
            int: 成功发送的连接数
        """
        conns = list(self._users.get(user_id, set()))
        sent = 0
        for conn in conns:
            try:
                await self._send_json(conn.ws, event)
                sent += 1
            except Exception:
                await self.disconnect(conn)
        return sent

    async def send_to_channel_user(
        self, channel: str, user_id: str, event: dict[str, Any],
    ) -> int:
        """向特定用户在特定频道的连接发送事件。"""
        conns = [
            c for c in self._channels.get(channel, set())
            if c.user_id == user_id
        ]
        sent = 0
        for conn in conns:
            try:
                await self._send_json(conn.ws, event)
                sent += 1
            except Exception:
                await self.disconnect(conn)
        return sent

    # ── 心跳与清理 ────────────────────────────────────────────────────────

    async def heartbeat(self, conn: WSConnection) -> None:
        """更新连接的心跳时间戳。"""
        conn.last_heartbeat = time.monotonic()

    async def start_cleanup(self) -> None:
        """启动后台清理任务 — 定期回收僵尸连接。"""
        if self._cleanup_task is not None:
            return

        async def _cleanup_loop() -> None:
            while True:
                await asyncio.sleep(HEARTBEAT_INTERVAL)
                async with self._lock:
                    for _channel, conns in self._channels.items():
                        stale = [c for c in conns if c.is_stale()]
                        for conn in stale:
                            logger.warning(
                                "WS 僵尸连接回收: user=%s channel=%s (idle=%.0fs)",
                                conn.user_id, conn.channel,
                                time.monotonic() - conn.last_heartbeat,
                            )
                            conns.discard(conn)
                            user_conns = self._users.get(conn.user_id, set())
                            user_conns.discard(conn)
                            if not user_conns:
                                self._users.pop(conn.user_id, None)
                            with contextlib.suppress(Exception):
                                await conn.ws.close()
                logger.debug(
                    "WS 清理完成: total_conns=%d, channels=%s",
                    self.total_connections,
                    {ch: len(cs) for ch, cs in self._channels.items()},
                )

        self._cleanup_task = asyncio.create_task(_cleanup_loop())
        logger.info("WS 后台清理任务已启动 (interval=%ds, timeout=%ds)", HEARTBEAT_INTERVAL, HEARTBEAT_TIMEOUT)

    async def stop_cleanup(self) -> None:
        """停止后台清理任务。"""
        if self._cleanup_task:
            self._cleanup_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._cleanup_task
            self._cleanup_task = None

    # ── 统计 ──────────────────────────────────────────────────────────────

    @property
    def total_connections(self) -> int:
        return sum(len(cs) for cs in self._channels.values())

    def stats(self) -> dict[str, Any]:
        """返回连接统计快照。"""
        return {
            "total_connections": self.total_connections,
            "channels": {
                ch: {
                    "count": len(cs),
                    "users": len({c.user_id for c in cs}),
                }
                for ch, cs in self._channels.items()
            },
            "unique_users": len(self._users),
            "heartbeat_interval": HEARTBEAT_INTERVAL,
            "heartbeat_timeout": HEARTBEAT_TIMEOUT,
        }

    # ── 内部方法 ──────────────────────────────────────────────────────────

    @staticmethod
    async def _send_json(ws: WebSocket, data: dict[str, Any]) -> None:
        """安全发送 JSON 消息。"""
        await ws.send_json(data)


# ── 单例 ──────────────────────────────────────────────────────────────────────

ws_manager = WebSocketManager()
