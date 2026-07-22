/** 命令面板 (Ctrl+K) — 全局搜索 + 快速导航。

功能:
    - 搜索页面并快速跳转
    - 搜索会话/项目/预算
    - 显示最近访问
    - 键盘导航 (↑↓ 选择，Enter 确认，Esc 关闭)
*/

import { useState, useEffect, useRef, useCallback, useMemo } from "react";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { motion, AnimatePresence } from "framer-motion";
import { Search, ArrowRight, Clock, LayoutDashboard, MessageSquare, Wallet, Bell } from "lucide-react";
import { cn } from "@/lib/utils";

// ── 页面列表 (可搜索) ────────────────────────────────────────────────────────

interface PaletteItem {
  id: string;
  label: string;
  labelKey: string;   // i18n key
  path: string;
  icon: React.ComponentType<{ className?: string }>;
  keywords: string[];
  group: string;
}

const PALETTE_ITEMS: PaletteItem[] = [
  { id: "dashboard", label: "Dashboard", labelKey: "nav.dashboard", path: "/", icon: LayoutDashboard, keywords: ["home", "overview", "kpi"], group: "概览" },
  { id: "sessions", label: "Sessions", labelKey: "nav.sessions", path: "/sessions", icon: MessageSquare, keywords: ["history", "conversations", "log"], group: "监控" },
  { id: "projects", label: "Projects", labelKey: "nav.projects", path: "/projects", icon: LayoutDashboard, keywords: ["workspace", "folder"], group: "监控" },
  { id: "budgets", label: "Budgets", labelKey: "nav.budgets", path: "/budgets", icon: Wallet, keywords: ["spend", "limit", "threshold", "cost"], group: "监控" },
  { id: "alerts", label: "Alerts", labelKey: "nav.alerts", path: "/alerts", icon: Bell, keywords: ["notification", "warning", "threshold"], group: "监控" },
  { id: "analysis", label: "Analysis", labelKey: "nav.analysis", path: "/analysis", icon: Search, keywords: ["breakdown", "chart", "graph"], group: "分析" },
  { id: "analytics", label: "Analytics", labelKey: "nav.analytics", path: "/analytics", icon: Search, keywords: ["forecast", "trend", "prediction"], group: "分析" },
  { id: "optimization", label: "Optimization", labelKey: "nav.optimization", path: "/optimization", icon: Search, keywords: ["rules", "auto", "reduce", "save"], group: "分析" },
  { id: "organizations", label: "Organizations", labelKey: "nav.organizations", path: "/organizations", icon: Search, keywords: ["org", "team", "member"], group: "系统" },
  { id: "settings", label: "Settings", labelKey: "nav.settings", path: "/settings", icon: Search, keywords: ["config", "preferences", "account"], group: "系统" },
  { id: "monitoring", label: "Monitoring", labelKey: "nav.monitoring", path: "/monitoring", icon: Search, keywords: ["metrics", "health", "status", "prometheus"], group: "系统" },
  { id: "root-cause", label: "Root Cause", labelKey: "nav.rootCause", path: "/root-cause", icon: Search, keywords: ["rca", "debug", "why"], group: "工具" },
  { id: "agent", label: "Agent", labelKey: "nav.agent", path: "/agent", icon: Search, keywords: ["ai", "auto", "optimize"], group: "工具" },
  { id: "routing", label: "Model Routing", labelKey: "nav.routing", path: "/routing", icon: Search, keywords: ["router", "model selection"], group: "工具" },
  { id: "chat", label: "Chat", labelKey: "nav.chat", path: "/chat", icon: MessageSquare, keywords: ["ask", "query", "nlp"], group: "工具" },
];

// ── 最近访问 (模块级函数, 不导出) ─────────────────────────────────────────────

const RECENT_KEY = "recent_pages";

function getRecentPages(): string[] {
  try {
    const raw = localStorage.getItem(RECENT_KEY);
    return raw ? (JSON.parse(raw) as string[]) : [];
  } catch {
    return [];
  }
}

function addRecentPage(path: string) {
  try {
    const recent = getRecentPages().filter((p) => p !== path);
    recent.unshift(path);
    localStorage.setItem(RECENT_KEY, JSON.stringify(recent.slice(0, 5)));
  } catch {
    // ignore
  }
}

// ── 组件 ─────────────────────────────────────────────────────────────────────

interface CommandPaletteProps {
  open: boolean;
  onClose: () => void;
}

export function CommandPalette({ open, onClose }: CommandPaletteProps) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const inputRef = useRef<HTMLInputElement>(null);
  const [query, setQuery] = useState("");
  const [selectedIndex, setSelectedIndex] = useState(0);

  // 最近访问 — 直接读取 localStorage（同步操作，无需 state）
  const recentPaths = useMemo(() => (open ? getRecentPages() : []), [open]);

  // 搜索过滤
  const filtered = query.trim()
    ? PALETTE_ITEMS.filter((item) => {
        const q = query.toLowerCase();
        return (
          item.label.toLowerCase().includes(q) ||
          item.keywords.some((kw) => kw.includes(q)) ||
          (t(item.labelKey) || "").toLowerCase().includes(q)
        );
      })
    : PALETTE_ITEMS;

  // 将最近访问的页面排到最前面
  const sorted = useMemo(() =>
    [...filtered].sort((a, b) => {
      const aIdx = recentPaths.indexOf(a.path);
      const bIdx = recentPaths.indexOf(b.path);
      if (aIdx !== -1 && bIdx === -1) return -1;
      if (aIdx === -1 && bIdx !== -1) return 1;
      if (aIdx !== -1 && bIdx !== -1) return aIdx - bIdx;
      return 0;
    }),
    [filtered, recentPaths],
  );

  // 查询变更时重置选择
  const handleQueryChange = (value: string) => {
    setQuery(value);
    setSelectedIndex(0);
  };

  // 打开时聚焦; 关闭时重置
  const prevOpen = useRef(false);
  useEffect(() => {
    if (open && !prevOpen.current) {
      requestAnimationFrame(() => inputRef.current?.focus());
    }
    prevOpen.current = open;
  }, [open]);

  const handleClose = useCallback(() => {
    setQuery("");
    setSelectedIndex(0);
    onClose();
  }, [onClose]);

  // 键盘导航
  const handleSelect = useCallback(
    (item: PaletteItem) => {
      addRecentPage(item.path);
      navigate(item.path);
      handleClose();
    },
    [navigate, handleClose],
  );

  const handleKeyDown = useCallback(
    (e: React.KeyboardEvent) => {
      if (e.key === "ArrowDown") {
        e.preventDefault();
        setSelectedIndex((i) => Math.min(i + 1, sorted.length - 1));
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        setSelectedIndex((i) => Math.max(i - 1, 0));
      } else if (e.key === "Enter") {
        e.preventDefault();
        if (sorted[selectedIndex]) {
          handleSelect(sorted[selectedIndex]);
        }
      } else if (e.key === "Escape") {
        handleClose();
      }
    },
    [selectedIndex, sorted, handleClose, handleSelect],
  );

  return (
    <AnimatePresence>
      {open && (
        <>
          {/* 遮罩 */}
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 bg-black/40 z-50"
            onClick={handleClose}
          />

          {/* 面板 */}
          <motion.div
            initial={{ opacity: 0, scale: 0.95, y: -20 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.95, y: -20 }}
            transition={{ duration: 0.15 }}
            className="fixed top-[15%] left-1/2 -translate-x-1/2 w-full max-w-lg z-50"
          >
            <div className="rounded-xl overflow-hidden" style={{ background: "var(--bg-elevated)" }}>
              {/* 搜索框 */}
              <div className="flex items-center gap-3 px-4 py-3 border-b border-[var(--s3-border)]">
                <Search className="size-4 text-muted-foreground shrink-0" />
                <input
                  ref={inputRef}
                  type="text"
                  value={query}
                  onChange={(e) => handleQueryChange(e.target.value)}
                  onKeyDown={handleKeyDown}
                  placeholder={t("common.searchPlaceholder", "搜索页面...")}
                  className="flex-1 bg-transparent outline-none text-sm placeholder:text-muted-foreground"
                  data-global-search
                />
                <kbd className="text-[10px] px-1.5 py-0.5 rounded bg-[var(--neutral-200)] text-muted-foreground font-mono">
                  ESC
                </kbd>
              </div>

              {/* 结果列表 */}
              <div className="max-h-64 overflow-y-auto p-2">
                {sorted.length === 0 ? (
                  <div className="px-3 py-8 text-center text-sm text-muted-foreground">
                    {t("common.noResults", "无匹配结果")}
                  </div>
                ) : (
                  sorted.map((item, idx) => {
                    const isRecent = recentPaths.includes(item.path);
                    return (
                      <button
                        key={item.id}
                        onClick={() => handleSelect(item)}
                        className={cn(
                          "flex items-center gap-3 w-full px-3 py-2.5 rounded-lg text-sm text-left transition-colors",
                          idx === selectedIndex
                            ? "bg-[var(--brand-accent)]/10 text-[var(--brand-accent)]"
                            : "text-foreground hover:bg-[var(--neutral-100)]/50",
                        )}
                      >
                        <item.icon className="size-4 shrink-0" />
                        <span className="flex-1 truncate">
                          {t(item.labelKey, item.label)}
                        </span>
                        {isRecent && (
                          <Clock className="size-3 text-muted-foreground shrink-0" />
                        )}
                        <span className="text-[10px] text-muted-foreground">
                          {item.group}
                        </span>
                        <ArrowRight className="size-3 text-muted-foreground shrink-0 opacity-0 group-hover:opacity-100" />
                      </button>
                    );
                  })
                )}
              </div>

              {/* 底部提示 */}
              <div className="flex items-center gap-4 px-4 py-2 border-t border-[var(--s3-border)] text-[10px] text-muted-foreground">
                <span>↑↓ {t("common.navigate", "导航")}</span>
                <span>↵ {t("common.select", "选择")}</span>
                <span>Esc {t("common.close", "关闭")}</span>
              </div>
            </div>
          </motion.div>
        </>
      )}
    </AnimatePresence>
  );
}
