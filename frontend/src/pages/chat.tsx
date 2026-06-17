import { useState, useRef, useEffect } from "react";
import { useTranslation } from "react-i18next";
import { useQueryClient } from "@tanstack/react-query";
import {
  Send,
  Square,
  Plus,
  Trash2,
  ChevronDown,
  ChevronUp,
  Database,
  Sparkles,
} from "lucide-react";
import {
  BarChart,
  Bar,
  LineChart,
  Line,
  PieChart,
  Pie,
  Cell,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from "recharts";
import { PageMeta } from "@/components/page-meta";
import { GlassButton } from "@/components/ui/glass-button";
import { GlassInput } from "@/components/ui/glass-input";
import { GlassSkeleton } from "@/components/ui/glass-skeleton";
import {
  useChatSessions,
  useChatSession,
  useAskChatStream,
  useDeleteChatSession,
  useChatSuggestions,
} from "@/hooks/use-chat";
import type {
  ChatSessionItem,
  ChatMessageItem,
  ChartConfig,
} from "@/types/api";

const CHART_COLORS = [
  "#6366f1", "#8b5cf6", "#a855f7", "#d946ef",
  "#ec4899", "#f43f5e", "#f97316", "#eab308",
];

function ChartRenderer({ config }: { config: ChartConfig }) {
  const { chart_type, data, x_key, y_key, title } = config;
  if (!data?.length) return null;

  const Container = ResponsiveContainer;

  if (chart_type === "pie") {
    return (
      <div className="w-full h-64">
        <p className="text-xs text-muted-foreground mb-2">{title}</p>
        <Container width="100%" height="100%">
          <PieChart>
            <Pie
              data={data}
              dataKey={y_key}
              nameKey={x_key}
              cx="50%"
              cy="50%"
              outerRadius={80}
              label
            >
              {data.map((_, i) => (
                <Cell
                  key={i}
                  fill={CHART_COLORS[i % CHART_COLORS.length]}
                />
              ))}
            </Pie>
            <Tooltip />
          </PieChart>
        </Container>
      </div>
    );
  }

  if (chart_type === "line") {
    return (
      <div className="w-full h-64">
        <p className="text-xs text-muted-foreground mb-2">{title}</p>
        <Container width="100%" height="100%">
          <LineChart data={data}>
            <XAxis dataKey={x_key} tick={{ fontSize: 11 }} />
            <YAxis tick={{ fontSize: 11 }} />
            <Tooltip />
            <Line
              type="monotone"
              dataKey={y_key}
              stroke={CHART_COLORS[0]}
              strokeWidth={2}
            />
          </LineChart>
        </Container>
      </div>
    );
  }

  return (
    <div className="w-full h-64">
      <p className="text-xs text-muted-foreground mb-2">{title}</p>
      <Container width="100%" height="100%">
        <BarChart data={data}>
          <XAxis dataKey={x_key} tick={{ fontSize: 11 }} />
          <YAxis tick={{ fontSize: 11 }} />
          <Tooltip />
          <Legend />
          <Bar dataKey={y_key} fill={CHART_COLORS[0]} radius={[4, 4, 0, 0]} />
        </BarChart>
      </Container>
    </div>
  );
}

function MessageBubble({
  msg,
}: {
  msg: ChatMessageItem;
}) {
  const [showSql, setShowSql] = useState(false);
  const isUser = msg.role === "user";
  let chartConfig: ChartConfig | null = null;
  try {
    if (msg.chart_config) {
      chartConfig = JSON.parse(msg.chart_config);
    }
  } catch {
    // ignore
  }

  return (
    <div
      className={`flex ${isUser ? "justify-end" : "justify-start"}`}
    >
      <div
        className={`max-w-[80%] rounded-2xl px-4 py-3 text-sm ${
          isUser
            ? "bg-[var(--brand-accent)]/20 border border-[var(--brand-accent)]/30"
            : "bg-white/5 border border-white/10"
        }`}
      >
        <div className="whitespace-pre-wrap">{msg.content}</div>

        {!isUser && msg.sql_query && (
          <div className="mt-2 pt-2 border-t border-white/10">
            <button
              className="flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground"
              onClick={() => setShowSql(!showSql)}
            >
              <Database className="size-3" />
              SQL
              {showSql ? (
                <ChevronUp className="size-3" />
              ) : (
                <ChevronDown className="size-3" />
              )}
            </button>
            {showSql && (
              <pre className="mt-1 text-xs bg-black/20 rounded-lg p-2 overflow-x-auto">
                {msg.sql_query}
              </pre>
            )}
          </div>
        )}

        {!isUser && chartConfig && (
          <div className="mt-3">
            <ChartRenderer config={chartConfig} />
          </div>
        )}
      </div>
    </div>
  );
}

function SessionSidebar({
  sessions,
  activeId,
  onSelect,
  onDelete,
  onNew,
  isLoading,
}: {
  sessions: ChatSessionItem[] | undefined;
  activeId: number | null;
  onSelect: (id: number) => void;
  onDelete: (id: number) => void;
  onNew: () => void;
  isLoading: boolean;
}) {
  const { t } = useTranslation();

  return (
    <div className="w-64 shrink-0 border-r border-white/10 h-full flex flex-col">
      <div className="p-3">
        <GlassButton
          size="sm"
          className="w-full"
          onClick={onNew}
        >
          <Plus className="size-4 mr-1" />
          {t("chat.newChat")}
        </GlassButton>
      </div>
      <div className="flex-1 overflow-y-auto px-2 space-y-1">
        {isLoading ? (
          <GlassSkeleton variant="text" lines={5} />
        ) : !sessions?.length ? (
          <p className="text-xs text-muted-foreground text-center py-8">
            {t("chat.noSessions")}
          </p>
        ) : (
          sessions.map((s) => (
            <button
              key={s.id}
              onClick={() => onSelect(s.id)}
              className={`w-full text-left px-3 py-2 rounded-lg text-xs transition-colors flex items-center justify-between group ${
                s.id === activeId
                  ? "bg-[var(--brand-accent)]/20 border border-[var(--brand-accent)]/30"
                  : "hover:bg-white/5 border border-transparent"
              }`}
            >
              <div className="min-w-0 flex-1">
                <p className="truncate font-medium">{s.title || t("chat.defaultTitle")}</p>
                <p className="text-muted-foreground">
                  {`${s.message_count} ${t("chat.messagesUnit")} · ${s.updated_at?.slice(0, 10)}`}
                </p>
              </div>
              <button
                className="opacity-0 group-hover:opacity-100 p-1 hover:text-red-400 transition-all"
                onClick={(e) => {
                  e.stopPropagation();
                  onDelete(s.id);
                }}
              >
                <Trash2 className="size-3" />
              </button>
            </button>
          ))
        )}
      </div>
    </div>
  );
}

export default function ChatPage() {
  const { t } = useTranslation();
  const [activeSessionId, setActiveSessionId] = useState<number | null>(null);
  const [input, setInput] = useState("");
  const [localMessages, setLocalMessages] = useState<ChatMessageItem[]>([]);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const queryClient = useQueryClient();
  const sessions = useChatSessions();
  const sessionDetail = useChatSession(activeSessionId ?? 0);
  const { isStreaming, streamingText, statusMessage, result, askStream, cancelStream } =
    useAskChatStream();
  const deleteMutation = useDeleteChatSession();
  const suggestions = useChatSuggestions();

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [localMessages, streamingText]);

  useEffect(() => {
    if (sessionDetail.data?.messages) {
      setLocalMessages(sessionDetail.data.messages);
    }
  }, [sessionDetail.data]);

  // 流式结果完成时，将完整 assistant 消息追加到 localMessages
  const resultProcessedRef = useRef<number | null>(null);
  useEffect(() => {
    if (result && !isStreaming && result.message_id !== resultProcessedRef.current) {
      resultProcessedRef.current = result.message_id;
      if (!activeSessionId) setActiveSessionId(result.session_id);
      const assistantMsg: ChatMessageItem = {
        id: result.message_id,
        session_id: result.session_id,
        role: "assistant",
        content: streamingText,
        sql_query: result.sql_query ?? null,
        chart_config: result.chart_config
          ? JSON.stringify(result.chart_config)
          : null,
        created_at: new Date().toISOString(),
      };
      setLocalMessages((prev) => [...prev, assistantMsg]);
      queryClient.invalidateQueries({ queryKey: ["chatSessions"] });
      queryClient.invalidateQueries({ queryKey: ["chatSession", result.session_id] });
    }
  }, [result, isStreaming]);

  const handleSend = () => {
    const q = input.trim();
    if (!q || isStreaming) return;
    setInput("");

    const optimisticUser: ChatMessageItem = {
      id: Date.now(),
      session_id: activeSessionId ?? 0,
      role: "user",
      content: q,
      sql_query: null,
      chart_config: null,
      created_at: new Date().toISOString(),
    };
    setLocalMessages((prev) => [...prev, optimisticUser]);

    // 发起流式请求
    askStream({ question: q, session_id: activeSessionId ?? undefined });
  };

  const handleNewChat = () => {
    cancelStream();
    setActiveSessionId(null);
    setLocalMessages([]);
    setInput("");
  };

  const handleSelectSession = (id: number) => {
    setActiveSessionId(id);
  };

  const handleDeleteSession = (id: number) => {
    if (activeSessionId === id) handleNewChat();
    deleteMutation.mutate(id);
  };

  const handleSuggestionClick = (text: string) => {
    setInput(text);
  };

  return (
    <div className="flex h-[calc(100vh-8rem)] -mx-6 -mb-6">
      <PageMeta titleKey="pageTitle.chat" />
      <SessionSidebar
        sessions={sessions.data}
        activeId={activeSessionId}
        onSelect={handleSelectSession}
        onDelete={handleDeleteSession}
        onNew={handleNewChat}
        isLoading={sessions.isLoading}
      />

      <div className="flex-1 flex flex-col min-w-0">
        <div className="flex-1 overflow-y-auto px-6 py-4 space-y-4">
          {!activeSessionId && localMessages.length === 0 ? (
            <div className="flex flex-col items-center justify-center h-full text-center space-y-6">
              <div className="size-16 rounded-full bg-[var(--brand-accent)]/10 flex items-center justify-center">
                <Sparkles className="size-8 text-[var(--brand-accent)]" />
              </div>
              <div>
                <h3 className="text-lg font-medium">{t("chat.title")}</h3>
                <p className="text-sm text-muted-foreground mt-1">
                  {t("chat.welcome")}
                </p>
              </div>

              {suggestions.data?.suggestions && (
                <div className="flex flex-wrap justify-center gap-2 max-w-lg" data-testid="chat-suggestions">
                  {suggestions.data.suggestions.map((s, i) => (
                    <button
                      key={i}
                      onClick={() => handleSuggestionClick(s.text)}
                      className="px-3 py-1.5 text-xs rounded-full border border-white/10 hover:border-[var(--brand-accent)]/30 hover:bg-[var(--brand-accent)]/10 transition-colors"
                    >
                      {s.text}
                    </button>
                  ))}
                </div>
              )}
            </div>
          ) : sessionDetail.isLoading ? (
            <GlassSkeleton variant="text" lines={8} />
          ) : (
            <>
              {localMessages.map((msg) => (
                <MessageBubble key={msg.id} msg={msg} />
              ))}
              {isStreaming && (
                <div className="flex justify-start">
                  <div className="max-w-[80%] rounded-2xl px-4 py-3 text-sm bg-white/5 border border-white/10" data-testid="chat-streaming-bubble">
                    <div className="whitespace-pre-wrap">
                      {streamingText || "..."}
                      <span className="inline-block w-1.5 h-4 bg-[var(--brand-accent)] animate-pulse ml-0.5 align-middle" />
                    </div>
                    {statusMessage && (
                      <p className="text-xs text-muted-foreground mt-1.5">{statusMessage}</p>
                    )}
                  </div>
                </div>
              )}
              <div ref={messagesEndRef} />
            </>
          )}
        </div>

        <div className="border-t border-white/10 p-4">
          <div className="flex gap-2">
            <GlassInput
              placeholder={t("chat.placeholder")}
              value={input}
              onChange={(e) =>
                setInput((e.target as HTMLInputElement).value)
              }
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  handleSend();
                }
              }}
              className="flex-1"
              data-testid="chat-input"
            />
            <GlassButton
              onClick={isStreaming ? cancelStream : handleSend}
              disabled={!input.trim() && !isStreaming}
              data-testid="chat-send-btn"
            >
              {isStreaming ? (
                <Square className="size-4" />
              ) : (
                <Send className="size-4" />
              )}
            </GlassButton>
          </div>
        </div>
      </div>
    </div>
  );
}
