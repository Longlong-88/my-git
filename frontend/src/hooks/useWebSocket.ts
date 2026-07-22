/** WebSocket 实时连接 Hook — 用于概览/告警/Agent/聊天频道。

用法:
    const { isConnected, lastMessage, send } = useWebSocket("overview");
*/

import { useCallback, useEffect, useRef, useState } from "react";

// ── 类型定义 ────────────────────────────────────────────────────────────────

type ChannelName = "overview" | "alerts" | "agent" | "chat";

interface WSMessage {
  type: string;
  [key: string]: unknown;
}

interface UseWebSocketOptions {
  /** 认证 token (默认从 localStorage 获取) */
  token?: string;
  /** 订阅 ID (agent 频道为 plan_id，chat 频道为 session_id) */
  subscriptionId?: string;
  /** 自动重连 (默认 true) */
  autoReconnect?: boolean;
  /** 重连间隔 (ms，默认 3000) */
  reconnectInterval?: number;
  /** 最大重连次数 (默认 10，0 表示无限) */
  maxReconnects?: number;
  /** 收到消息回调 */
  onMessage?: (msg: WSMessage) => void;
  /** 连接状态变化回调 */
  onConnectionChange?: (connected: boolean) => void;
}

interface UseWebSocketReturn {
  isConnected: boolean;
  lastMessage: WSMessage | null;
  messageHistory: WSMessage[];
  send: (msg: WSMessage) => void;
  reconnect: () => void;
  disconnect: () => void;
}

// ── 工具函数 ────────────────────────────────────────────────────────────────

function getToken(): string | null {
  // HttpOnly Cookie 由浏览器自动携带，JS 不可读取
  // WebSocket 连接时 Cookie 自动发送
  return null;
}

function getWsBaseUrl(): string {
  const apiBase = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";
  // 将 http:// 转为 ws://，https:// 转为 wss://
  return apiBase.replace(/^http/, "ws");
}

// ── Hook ─────────────────────────────────────────────────────────────────────

export function useWebSocket(
  channel: ChannelName,
  options: UseWebSocketOptions = {},
): UseWebSocketReturn {
  const {
    token,
    subscriptionId = "",
    autoReconnect = true,
    reconnectInterval = 3000,
    maxReconnects = 10,
    onMessage,
    onConnectionChange,
  } = options;

  const [isConnected, setIsConnected] = useState(false);
  const [lastMessage, setLastMessage] = useState<WSMessage | null>(null);
  const [messageHistory, setMessageHistory] = useState<WSMessage[]>([]);

  const wsRef = useRef<WebSocket | null>(null);
  const reconnectCountRef = useRef(0);
  const reconnectTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const pingIntervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  // 实际使用的 token
  const authToken = token || getToken();

  // ── 连接建立 ──────────────────────────────────────────────────────────

  const connect = useCallback(() => {
    // 避免重复连接
    if (wsRef.current?.readyState === WebSocket.OPEN) return;

    const baseUrl = getWsBaseUrl();
    let url = `${baseUrl}/ws/${channel}`;
    if (authToken) {
      url += `?token=${encodeURIComponent(authToken)}`;
    }
    if (subscriptionId) {
      const sep = url.includes("?") ? "&" : "?";
      url += `${sep}${channel === "agent" ? "plan_id" : "session_id"}=${encodeURIComponent(subscriptionId)}`;
    }

    const ws = new WebSocket(url);
    wsRef.current = ws;

    ws.onopen = () => {
      setIsConnected(true);
      reconnectCountRef.current = 0;
      onConnectionChange?.(true);

      // 启动心跳 (每 25s 发一次 ping)
      pingIntervalRef.current = setInterval(() => {
        if (ws.readyState === WebSocket.OPEN) {
          ws.send(JSON.stringify({ type: "pong" }));
        }
      }, 25_000);
    };

    ws.onmessage = (event) => {
      try {
        const msg: WSMessage = JSON.parse(event.data as string);

        // 忽略心跳消息
        if (msg.type === "ping" || msg.type === "pong") return;
        if (msg.type === "connected") return;

        setLastMessage(msg);
        setMessageHistory((prev) => [...prev.slice(-99), msg]); // 保留最近 100 条
        onMessage?.(msg);
      } catch {
        // 非 JSON 消息忽略
      }
    };

    ws.onclose = (event) => {
      setIsConnected(false);
      onConnectionChange?.(false);

      // 清除心跳
      if (pingIntervalRef.current) {
        clearInterval(pingIntervalRef.current);
        pingIntervalRef.current = null;
      }

      // 非正常关闭则尝试重连
      if (!event.wasClean && autoReconnect) {
        const shouldReconnect =
          maxReconnects === 0 || reconnectCountRef.current < maxReconnects;
        if (shouldReconnect) {
          reconnectCountRef.current += 1;
          reconnectTimerRef.current = setTimeout(() => {
            connect();
          }, reconnectInterval);
        }
      }
    };

    ws.onerror = () => {
      // onclose 会紧随 onerror 触发，重连逻辑在 onclose 中处理
    };
  }, [authToken, channel, subscriptionId, autoReconnect, reconnectInterval, maxReconnects, onMessage, onConnectionChange]);

  // ── 断开连接 ──────────────────────────────────────────────────────────

  const disconnect = useCallback(() => {
    if (reconnectTimerRef.current) {
      clearTimeout(reconnectTimerRef.current);
      reconnectTimerRef.current = null;
    }
    if (pingIntervalRef.current) {
      clearInterval(pingIntervalRef.current);
      pingIntervalRef.current = null;
    }
    if (wsRef.current) {
      wsRef.current.close(1000, "Client disconnect");
      wsRef.current = null;
    }
    setIsConnected(false);
    onConnectionChange?.(false);
  }, [onConnectionChange]);

  // ── 消息发送 ──────────────────────────────────────────────────────────

  const send = useCallback((msg: WSMessage) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(msg));
    }
  }, []);

  // ── 手动重连 ──────────────────────────────────────────────────────────

  const reconnect = useCallback(() => {
    disconnect();
    reconnectCountRef.current = 0;
    // 延迟一小段后重连
    setTimeout(connect, 100);
  }, [disconnect, connect]);

  // ── 生命周期 ─────────────────────────────────────────────────────────

  useEffect(() => {
    connect();
    return () => {
      disconnect();
    };
  }, [connect, disconnect]);

  return {
    isConnected,
    lastMessage,
    messageHistory,
    send,
    reconnect,
    disconnect,
  };
}

/**
 * 便捷 Hook — 订阅 Overview 频道。
 */
export function useOverviewWS(options?: UseWebSocketOptions) {
  return useWebSocket("overview", options);
}

/**
 * 便捷 Hook — 订阅 Alerts 频道。
 */
export function useAlertsWS(options?: UseWebSocketOptions) {
  return useWebSocket("alerts", options);
}

/**
 * 便捷 Hook — 订阅 Agent 执行进度频道。
 */
export function useAgentWS(planId?: string, options?: UseWebSocketOptions) {
  return useWebSocket("agent", { ...options, subscriptionId: planId });
}

/**
 * 便捷 Hook — 订阅 Chat 频道。
 */
export function useChatWS(sessionId?: string, options?: UseWebSocketOptions) {
  return useWebSocket("chat", { ...options, subscriptionId: sessionId });
}
