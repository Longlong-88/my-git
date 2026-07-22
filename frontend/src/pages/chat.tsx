import { useState, useRef, useEffect } from "react";
import { useTranslation } from "react-i18next";
import { useQueryClient } from "@tanstack/react-query";
import { motion, AnimatePresence } from "framer-motion";
import {
  Send,
  Square,
  Plus,
  Trash2,
  ChevronDown,
  ChevronUp,
  Database,
  Sparkles,
  Search,
  X,
  Copy,
  Check,
  AlertTriangle,
  Zap,
  Lightbulb,
  ShieldAlert,
  TrendingDown,
  BadgeDollarSign,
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
import { AppleSkeleton } from "@/components/ui/apple-skeleton";
import { cn } from "@/lib/utils";
import {
  useChatSessions,
  useChatSession,
  useAskChatStream,
  useDeleteChatSession,
  useChatSuggestions,
  useDiagnosis,
} from "@/hooks/use-chat";
import { CHART_COLORS } from "@/lib/chart-colors";
import type { ChatSessionItem, ChatMessageItem, ChartConfig, DiagnosisFinding } from "@/types/api";

// ── 图表渲染器 ────────────────────────────────────────────────────────────────

function ChartRenderer({ config }: { config: ChartConfig }) {
  const { chart_type, data, x_key, y_key, title } = config;
  if (!data?.length) return null;

  if (chart_type === "pie") {
    return (
      <div className="w-full h-64">
        <p className="text-caption mb-2" style={{ color: "var(--text-tertiary)" }}>{title}</p>
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie data={data} dataKey={y_key} nameKey={x_key} cx="50%" cy="50%" outerRadius={80} label>
              {data.map((_, i) => (
                <Cell key={i} fill={CHART_COLORS[i % CHART_COLORS.length]} stroke="transparent" />
              ))}
            </Pie>
            <Tooltip />
          </PieChart>
        </ResponsiveContainer>
      </div>
    );
  }

  if (chart_type === "line") {
    return (
      <div className="w-full h-64">
        <p className="text-caption mb-2" style={{ color: "var(--text-tertiary)" }}>{title}</p>
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data}>
            <XAxis dataKey={x_key} tick={{ fontSize: 10 }} tickLine={false} axisLine={false} />
            <YAxis tick={{ fontSize: 10 }} tickLine={false} axisLine={false} />
            <Tooltip />
            <Line type="monotone" dataKey={y_key} stroke={CHART_COLORS[0]} strokeWidth={2} dot={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>
    );
  }

  return (
    <div className="w-full h-64">
      <p className="text-caption mb-2" style={{ color: "var(--text-tertiary)" }}>{title}</p>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data}>
          <XAxis dataKey={x_key} tick={{ fontSize: 10 }} tickLine={false} axisLine={false} />
          <YAxis tick={{ fontSize: 10 }} tickLine={false} axisLine={false} />
          <Tooltip />
          <Legend />
          <Bar dataKey={y_key} fill={CHART_COLORS[0]} radius={[4, 4, 0, 0]} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

// ── 消息气泡 ──────────────────────────────────────────────────────────────────

function MessageBubble({ msg }: { msg: ChatMessageItem }) {
  const [showSql, setShowSql] = useState(false);
  const [copied, setCopied] = useState(false);
  const isUser = msg.role === "user";

  let chartConfig: ChartConfig | null = null;
  try {
    if (msg.chart_config) chartConfig = JSON.parse(msg.chart_config);
  } catch { /* ignore */ }

  const handleCopy = () => {
    navigator.clipboard.writeText(msg.content).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    });
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 8, scale: 0.98 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      className={cn("flex gap-2", isUser ? "justify-end" : "justify-start")}
    >
      <div
        className={cn(
          "max-w-[78%] rounded-2xl px-4 py-3 text-[14px] leading-relaxed group relative",
          isUser
            ? "text-white rounded-br-md"
            : "rounded-bl-md",
        )}
        style={{
          background: isUser ? "var(--brand-accent)" : "var(--bg-surface)",
          border: isUser ? "none" : "1px solid var(--border-subtle)",
          boxShadow: isUser ? "none" : "0 1px 2px rgba(0,0,0,0.04), 0 4px 8px rgba(0,0,0,0.04)",
          color: isUser ? "white" : "var(--text-primary)",
        }}
      >
        <div className="whitespace-pre-wrap break-words">{msg.content}</div>

        {/* 复制按钮 */}
        {!isUser && msg.content && (
          <button
            onClick={handleCopy}
            className="absolute top-2 right-2 opacity-0 group-hover:opacity-100 transition-opacity p-1 rounded hover:bg-black/5 dark:hover:bg-white/10"
          >
            {copied ? (
              <Check className="size-3" style={{ color: "var(--color-success)" }} />
            ) : (
              <Copy className="size-3" style={{ color: "var(--text-tertiary)" }} />
            )}
          </button>
        )}

        {/* SQL 展开 */}
        {!isUser && msg.sql_query && (
          <div className="mt-2 pt-2 border-t" style={{ borderColor: "var(--separator)" }}>
            <button
              className="flex items-center gap-1 text-caption hover:opacity-70 transition-colors"
              style={{ color: "var(--text-tertiary)" }}
              onClick={() => setShowSql(!showSql)}
            >
              <Database className="size-3" />
              SQL
              {showSql ? <ChevronUp className="size-3" /> : <ChevronDown className="size-3" />}
            </button>
            {showSql && (
              <pre
                className="mt-2 text-xs rounded-lg p-3 overflow-x-auto font-mono"
                style={{
                  background: "var(--secondary)",
                  color: "var(--text-secondary)",
                }}
              >
                {msg.sql_query}
              </pre>
            )}
          </div>
        )}

        {/* 图表 */}
        {!isUser && chartConfig && (
          <div className="mt-3">
            <ChartRenderer config={chartConfig} />
          </div>
        )}
      </div>
    </motion.div>
  );
}

// ── 会话列表侧边栏 ────────────────────────────────────────────────────────────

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
  const [search, setSearch] = useState("");

  const filtered = !search.trim()
    ? sessions
    : sessions?.filter((s) =>
        (s.title || "").toLowerCase().includes(search.toLowerCase()),
      );

  return (
    <div
      className="w-60 shrink-0 h-full flex flex-col"
      style={{
        background: "var(--bg-surface-2)",
        borderRight: "1px solid var(--border-subtle)",
      }}
    >
      {/* 新建 + 搜索 */}
      <div className="p-3 space-y-2">
        <button
          onClick={onNew}
          className="w-full h-9 rounded-lg flex items-center justify-center gap-1.5 text-[13px] font-medium text-white transition-colors hover:opacity-90 active:scale-[0.98]"
          style={{ background: "var(--brand-accent)" }}
        >
          <Plus className="size-4" strokeWidth={1.75} />
          {t("chat.newChat")}
        </button>
        <div
          className="flex items-center gap-2 px-2.5 py-1.5 rounded-lg text-[13px]"
          style={{
            background: "var(--bg-surface)",
            color: "var(--text-secondary)",
          }}
        >
          <Search className="size-3.5 shrink-0" style={{ color: "var(--text-tertiary)" }} />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="搜索会话..."
            className="flex-1 bg-transparent outline-none placeholder:text-[var(--text-tertiary)]"
          />
          {search && (
            <button onClick={() => setSearch("")} style={{ color: "var(--text-tertiary)" }}>
              <X className="size-3" />
            </button>
          )}
        </div>
      </div>

      {/* 会话列表 */}
      <div className="flex-1 overflow-y-auto px-2 pb-2 space-y-0.5">
        {isLoading ? (
          <AppleSkeleton variant="text" lines={5} />
        ) : !filtered?.length ? (
          <p className="text-caption text-center py-8" style={{ color: "var(--text-tertiary)" }}>
            {search ? "无匹配会话" : t("chat.noSessions")}
          </p>
        ) : (
          filtered.map((s) => (
            <div
              key={s.id}
              role="button"
              tabIndex={0}
              onClick={() => onSelect(s.id)}
              onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") onSelect(s.id); }}
              className={cn(
                "w-full text-left px-3 py-2.5 rounded-lg text-[13px] transition-all flex items-center justify-between group cursor-pointer",
                s.id === activeId
                  ? "font-medium"
                  : "hover:bg-black/[0.03] dark:hover:bg-white/[0.03]",
              )}
              style={{
                color: s.id === activeId ? "var(--brand-accent)" : "var(--text-secondary)",
                background: s.id === activeId ? "rgba(0,122,255,0.08)" : "transparent",
              }}
            >
              <div className="min-w-0 flex-1">
                <p className="truncate">{s.title || t("chat.defaultTitle")}</p>
                <p className="text-[11px] opacity-60 mt-0.5">
                  {s.message_count} 条 · {s.updated_at?.slice(0, 10)}
                </p>
              </div>
              <button
                className="opacity-0 group-hover:opacity-100 p-1 rounded transition-all shrink-0"
                style={{ color: "var(--color-danger)" }}
                onClick={(e) => { e.stopPropagation(); onDelete(s.id); }}
                aria-label="删除会话"
              >
                <Trash2 className="size-3" />
              </button>
            </div>
          ))
        )}
      </div>
    </div>
  );
}

// ── 主页面 ────────────────────────────────────────────────────────────────────

/* 诊断发现卡片的图标和颜色映射 */
const DIAGNOSIS_META: Record<string, { icon: typeof AlertTriangle; color: string; bg: string }> = {
  critical: { icon: ShieldAlert, color: "var(--color-danger)", bg: "rgba(215,0,21,0.08)" },
  warning: { icon: AlertTriangle, color: "var(--color-warning)", bg: "rgba(255,149,0,0.08)" },
  info: { icon: Lightbulb, color: "var(--brand-accent)", bg: "rgba(0,122,255,0.08)" },
};

const TYPE_LABELS: Record<string, string> = {
  anomaly: "异常检测",
  model_optimization: "优化建议",
  budget: "预算预警",
  trend: "趋势分析",
};

function DiagnosisCard({ finding, onClick }: { finding: DiagnosisFinding; onClick: (q: string) => void }) {
  const meta = DIAGNOSIS_META[finding.severity] ?? DIAGNOSIS_META.info;
  const Icon = meta.icon;

  return (
    <motion.button
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      onClick={() => onClick(finding.follow_up_question)}
      className="w-full text-left p-4 rounded-xl border transition-all hover:shadow-sm cursor-pointer"
      style={{
        background: meta.bg,
        borderColor: meta.color + "33",
      }}
    >
      <div className="flex items-start gap-3">
        <div
          className="size-8 rounded-lg flex items-center justify-center shrink-0 mt-0.5"
          style={{ background: meta.color + "1a" }}
        >
          <Icon className="size-4" style={{ color: meta.color }} strokeWidth={1.75} />
        </div>
        <div className="min-w-0">
          <div className="flex items-center gap-2 mb-0.5">
            <span className="text-[11px] font-semibold uppercase tracking-wide px-1.5 py-0.5 rounded"
              style={{ background: meta.color + "1a", color: meta.color }}
            >
              {TYPE_LABELS[finding.type] ?? finding.type}
            </span>
          </div>
          <p className="text-[14px] font-semibold" style={{ color: "var(--text-primary)" }}>
            {finding.title}
          </p>
          <p className="text-[13px] mt-1 leading-relaxed" style={{ color: "var(--text-secondary)" }}>
            {finding.description}
          </p>
          {finding.estimated_savings_rmb > 0 && (
            <div className="flex items-center gap-1 mt-2 text-[12px] font-medium" style={{ color: "var(--color-success)" }}>
              <TrendingDown className="size-3" />
              预计可节省 ¥{finding.estimated_savings_rmb.toFixed(2)}
            </div>
          )}
        </div>
      </div>
    </motion.button>
  );
}

export default function ChatPage() {
  const { t } = useTranslation();
  const [activeSessionId, setActiveSessionId] = useState<number | null>(null);
  const [input, setInput] = useState("");
  const [localMessages, setLocalMessages] = useState<ChatMessageItem[]>([]);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  const queryClient = useQueryClient();
  const sessions = useChatSessions();
  const sessionDetail = useChatSession(activeSessionId ?? 0);
  const { isStreaming, streamingText, statusMessage, result, askStream, cancelStream } =
    useAskChatStream();
  const deleteMutation = useDeleteChatSession();
  const suggestions = useChatSuggestions();
  const diagnosis = useDiagnosis();

  // 滚动到底部
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [localMessages, streamingText]);

  // 加载会话消息
  useEffect(() => {
    if (sessionDetail.data?.messages) {
      setLocalMessages(sessionDetail.data.messages);
    }
  }, [sessionDetail.data]);

  // 流式结果完成
  const resultProcessedRef = useRef<number | null>(null);
  const streamingTextRef = useRef(streamingText);
  streamingTextRef.current = streamingText;
  useEffect(() => {
    if (result && !isStreaming && result.message_id !== resultProcessedRef.current) {
      resultProcessedRef.current = result.message_id;
      if (!activeSessionId) setActiveSessionId(result.session_id);
      const assistantMsg: ChatMessageItem = {
        id: result.message_id,
        session_id: result.session_id,
        role: "assistant",
        content: streamingTextRef.current,
        sql_query: result.sql_query ?? null,
        chart_config: result.chart_config ? JSON.stringify(result.chart_config) : null,
        created_at: new Date().toISOString(),
      };
      setLocalMessages((prev) => [...prev, assistantMsg]);
      queryClient.invalidateQueries({ queryKey: ["chatSessions"] });
      queryClient.invalidateQueries({ queryKey: ["chatSession", result.session_id] });
    }
  }, [result, isStreaming, activeSessionId, queryClient]);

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
    askStream({ question: q, session_id: activeSessionId ?? undefined });
  };

  const handleNewChat = () => {
    cancelStream();
    setActiveSessionId(null);
    setLocalMessages([]);
    setInput("");
  };

  const handleDeleteSession = (id: number) => {
    if (activeSessionId === id) handleNewChat();
    deleteMutation.mutate(id);
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.2, ease: [0.25, 0.1, 0.25, 1] }}
      className="flex h-[calc(100vh-7rem)] -mt-4 -mb-8 -mx-4 md:-mx-6 lg:-mx-8 overflow-hidden border"
      style={{
        background: "var(--bg-base)",
        borderColor: "var(--border-subtle)",
        borderRadius: 16,
      }}
    >
      <PageMeta titleKey="pageTitle.chat" />

      {/* 左侧会话列表 */}
      <SessionSidebar
        sessions={sessions.data}
        activeId={activeSessionId}
        onSelect={setActiveSessionId}
        onDelete={handleDeleteSession}
        onNew={handleNewChat}
        isLoading={sessions.isLoading}
      />

      {/* 右侧对话区 */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* 消息区域 */}
        <div className="flex-1 overflow-y-auto px-4 md:px-6 py-4 space-y-3">
          {!activeSessionId && localMessages.length === 0 ? (
            <div className="flex flex-col items-center justify-center min-h-full text-center py-8 space-y-5">
              <div
                className="size-16 rounded-2xl flex items-center justify-center"
                style={{ background: "rgba(0,122,255,0.1)" }}
              >
                <Sparkles className="size-7" style={{ color: "var(--brand-accent)" }} strokeWidth={1.75} />
              </div>
              <div>
                <h2 className="text-[20px] font-semibold tracking-tight" style={{ color: "var(--text-primary)" }}>
                  {t("chat.title")}
                </h2>
                <p className="text-body mt-1.5" style={{ color: "var(--text-tertiary)" }}>
                  {t("chat.welcome")}
                </p>
              </div>

              {/* ── 主动诊断卡片 ── */}
              {diagnosis.data?.findings && diagnosis.data.findings.length > 0 && (
                <div className="w-full max-w-xl space-y-3 px-2">
                  <div className="flex items-center gap-2 mb-2">
                    <Zap className="size-4" style={{ color: "var(--color-warning)" }} strokeWidth={1.75} />
                    <span className="text-[13px] font-semibold" style={{ color: "var(--text-secondary)" }}>
                      智能诊断 ({diagnosis.data.summary.text})
                    </span>
                  </div>
                  {diagnosis.data.findings.map((f, i) => (
                    <DiagnosisCard
                      key={i}
                      finding={f}
                      onClick={(q) => setInput(q)}
                    />
                  ))}
                  {diagnosis.data.summary.total_potential_savings_rmb > 0 && (
                    <div className="flex items-center justify-center gap-2 text-[13px] font-medium"
                      style={{ color: "var(--color-success)" }}
                    >
                      <BadgeDollarSign className="size-4" />
                      累计潜在节省: ¥{diagnosis.data.summary.total_potential_savings_rmb.toFixed(2)} / 月
                    </div>
                  )}
                </div>
              )}

              {suggestions.data?.suggestions && (
                <div className="flex flex-wrap justify-center gap-2 max-w-lg" data-testid="chat-suggestions">
                  {suggestions.data.suggestions.map((s, i) => (
                    <button
                      key={i}
                      onClick={() => setInput(s.text)}
                      className="px-3.5 py-2 text-[13px] rounded-full border transition-colors"
                      style={{
                        color: "var(--text-secondary)",
                        borderColor: "var(--separator)",
                      }}
                    >
                      {s.text}
                    </button>
                  ))}
                </div>
              )}
            </div>
          ) : sessionDetail.isLoading ? (
            <AppleSkeleton variant="text" lines={8} />
          ) : (
            <AnimatePresence>
              {localMessages.map((msg) => (
                <MessageBubble key={msg.id} msg={msg} />
              ))}
            </AnimatePresence>
          )}

          {/* 流式响应 */}
          {isStreaming && (
            <motion.div
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              className="flex justify-start"
            >
              <div
                className="max-w-[78%] rounded-2xl rounded-bl-md px-4 py-3 text-[14px]"
                data-testid="chat-streaming-bubble"
                style={{
                  background: "var(--bg-surface)",
                  border: "1px solid var(--border-subtle)",
                  color: "var(--text-primary)",
                }}
              >
                <div className="whitespace-pre-wrap break-words">
                  {streamingText || ""}
                  <span
                    className="inline-block w-2 h-4 ml-0.5 align-middle rounded-sm animate-pulse"
                    style={{ background: "var(--brand-accent)" }}
                  />
                </div>
                {statusMessage && (
                  <p className="text-caption mt-1.5" style={{ color: "var(--text-tertiary)" }}>
                    {statusMessage}
                  </p>
                )}
              </div>
            </motion.div>
          )}
          <div ref={messagesEndRef} />
        </div>

        {/* 输入区域 */}
        <div
          className="p-4"
          style={{
            borderTop: "1px solid var(--border-subtle)",
            background: "var(--bg-surface-2)",
          }}
        >
          <div className="flex items-end gap-2 max-w-3xl mx-auto">
            <textarea
              ref={inputRef}
              placeholder={t("chat.placeholder")}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              rows={1}
              className="flex-1 resize-none px-4 py-2.5 rounded-xl text-[14px] outline-none transition-all"
              style={{
                background: "var(--bg-surface)",
                border: "1px solid var(--border-subtle)",
                color: "var(--text-primary)",
              }}
              data-testid="chat-input"
            />
            <button
              onClick={isStreaming ? cancelStream : handleSend}
              disabled={!input.trim() && !isStreaming}
              className="shrink-0 size-10 flex items-center justify-center rounded-xl text-white transition-all duration-200 hover:opacity-90 active:scale-[0.96] disabled:opacity-40"
              style={{ background: "var(--brand-accent)" }}
              data-testid="chat-send-btn"
            >
              {isStreaming ? (
                <Square className="size-4" strokeWidth={2} />
              ) : (
                <Send className="size-4" strokeWidth={2} />
              )}
            </button>
          </div>
          <p className="text-caption text-center mt-2" style={{ color: "var(--text-tertiary)" }}>
            Enter 发送 · Shift+Enter 换行
          </p>
        </div>
      </div>
    </motion.div>
  );
}
