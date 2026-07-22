import { useState, useMemo, useCallback, useEffect } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { motion, AnimatePresence } from "framer-motion";
import { useSidebarStore } from "@/store/sidebar-store";
import { useAuthStore } from "@/store/auth-store";
import { LanguageSwitcher } from "@/components/language-switcher";
import { cn } from "@/lib/utils";
import {
  LayoutDashboard,
  MessageSquare,
  FolderKanban,
  BarChart3,
  TrendingUp,
  Gauge,
  Wallet,
  Bell,
  Building2,
  Settings,
  Activity,
  SearchCheck,
  Bot,
  Route,
  ChevronLeft,
  ChevronRight,
  Cpu,
  LogOut,
  Search,
  ChevronDown,
  Sun,
  Moon,
  X,
} from "lucide-react";

// ── 主题管理 ──────────────────────────────────────────────────────────────────

const THEME_KEY = "app_theme";

function getTheme(): "light" | "dark" | "system" {
  try {
    return (localStorage.getItem(THEME_KEY) as "light" | "dark" | "system") || "system";
  } catch {
    return "system";
  }
}

function applyTheme(theme: "light" | "dark" | "system") {
  const root = document.documentElement;
  if (theme === "system") {
    const prefersDark = window.matchMedia("(prefers-color-scheme: dark)").matches;
    root.classList.toggle("dark", prefersDark);
  } else {
    root.classList.toggle("dark", theme === "dark");
  }
  try {
    localStorage.setItem(THEME_KEY, theme);
  } catch {
    // ignore
  }
}

function useTheme() {
  const [theme, setThemeState] = useState<"light" | "dark" | "system">(getTheme);

  useEffect(() => {
    applyTheme(theme);
    const mq = window.matchMedia("(prefers-color-scheme: dark)");
    const handler = (e: MediaQueryListEvent) => {
      if (theme === "system") {
        document.documentElement.classList.toggle("dark", e.matches);
      }
    };
    mq.addEventListener("change", handler);
    return () => mq.removeEventListener("change", handler);
  }, [theme]);

  const cycleTheme = useCallback(() => {
    setThemeState((prev) => {
      if (prev === "light") return "dark";
      if (prev === "dark") return "system";
      return "light";
    });
  }, []);

  const themeIcon = theme === "light" ? Sun : theme === "dark" ? Moon : Sun;
  const themeLabel = theme === "light" ? "亮色" : theme === "dark" ? "暗色" : "自动";

  return { theme, themeIcon, themeLabel, cycleTheme };
}

// ── 导航分组定义 ──────────────────────────────────────────────────────────────

interface NavItem {
  to: string;
  icon: React.ComponentType<{ className?: string }>;
  label: string;
  keywords?: string[];
  badge?: boolean;
}

interface NavGroup {
  label: string;
  labelKey: string;
  defaultOpen?: boolean;
  items: NavItem[];
}

const menuGroups: NavGroup[] = [
  {
    label: "主菜单",
    labelKey: "nav.group.overview",
    defaultOpen: true,
    items: [
      { to: "/", icon: LayoutDashboard, label: "nav.dashboard", keywords: ["home", "kpi", "overview"] },
    ],
  },
  {
    label: "工作区",
    labelKey: "nav.group.management",
    defaultOpen: true,
    items: [
      { to: "/sessions", icon: MessageSquare, label: "nav.sessions", keywords: ["history", "conversations"] },
      { to: "/projects", icon: FolderKanban, label: "nav.projects", keywords: ["workspace"] },
      { to: "/budgets", icon: Wallet, label: "nav.budgets", keywords: ["spend", "cost", "limit"] },
    ],
  },
  {
    label: "分析",
    labelKey: "nav.group.analysis",
    defaultOpen: false,
    items: [
      { to: "/analysis", icon: BarChart3, label: "nav.analysis", keywords: ["breakdown", "chart"] },
      { to: "/analytics", icon: TrendingUp, label: "nav.analytics", keywords: ["forecast", "trend"] },
      { to: "/optimization", icon: Gauge, label: "nav.optimization", keywords: ["rules", "auto"] },
    ],
  },
  {
    label: "运维",
    labelKey: "nav.group.operations",
    defaultOpen: false,
    items: [
      { to: "/alerts", icon: Bell, label: "nav.alerts", keywords: ["notification", "warning"], badge: true },
      { to: "/monitoring", icon: Activity, label: "nav.monitoring", keywords: ["metrics", "health"] },
    ],
  },
  {
    label: "智能",
    labelKey: "nav.group.intelligence",
    defaultOpen: false,
    items: [
      { to: "/agent", icon: Bot, label: "nav.agent", keywords: ["ai", "auto"] },
      { to: "/chat", icon: MessageSquare, label: "nav.chat", keywords: ["ask", "nlp"] },
      { to: "/routing", icon: Route, label: "nav.routing", keywords: ["model", "router"] },
      { to: "/root-cause", icon: SearchCheck, label: "nav.rootCause", keywords: ["rca", "debug"] },
    ],
  },
  {
    label: "系统",
    labelKey: "nav.group.system",
    defaultOpen: false,
    items: [
      { to: "/settings", icon: Settings, label: "nav.settings", keywords: ["config", "account"] },
      { to: "/organizations", icon: Building2, label: "nav.organizations", keywords: ["org", "team"] },
    ],
  },
];

// ── 侧边栏组件 ───────────────────────────────────────────────────────────────

export function Sidebar() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { collapsed, toggle, mobileOpen, setMobileOpen } = useSidebarStore();
  const user = useAuthStore((s) => s.user);
  const logout = useAuthStore((s) => s.logout);
  const { themeIcon: ThemeIcon, themeLabel, cycleTheme } = useTheme();

  // 搜索
  const [searchQuery, setSearchQuery] = useState("");

  // 分组折叠状态
  const [collapsedGroups, setCollapsedGroups] = useState<Set<number>>(() => {
    const closed = new Set<number>();
    menuGroups.forEach((g, i) => {
      if (!g.defaultOpen) closed.add(i);
    });
    return closed;
  });

  const toggleGroup = useCallback((gi: number) => {
    setCollapsedGroups((prev) => {
      const next = new Set(prev);
      if (next.has(gi)) {
        next.delete(gi);
      } else {
        next.add(gi);
      }
      return next;
    });
  }, []);

  const handleNavClick = useCallback(
    () => {
      setMobileOpen(false);
    },
    [setMobileOpen],
  );

  // 搜索过滤
  const filteredGroups = useMemo(() => {
    if (!searchQuery.trim()) return menuGroups;
    const q = searchQuery.toLowerCase();
    return menuGroups
      .map((group) => ({
        ...group,
        items: group.items.filter(
          (item) =>
            (t(item.label) || item.label).toLowerCase().includes(q) ||
            item.keywords?.some((kw) => kw.includes(q)),
        ),
      }))
      .filter((group) => group.items.length > 0);
  }, [searchQuery, t]);

  // ── 渲染侧边栏内容 ────────────────────────────────────────────────────────

  const sidebarContent = (
    <>
      {/* Logo 区域 */}
      <div className="flex items-center gap-3 px-3 h-14 shrink-0">
        <div className="size-8 rounded-[10px] bg-[var(--brand-accent)] flex items-center justify-center shrink-0">
          <Cpu className="size-4.5 text-white" strokeWidth={1.75} />
        </div>
        {!collapsed && (
          <motion.span
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            className="font-semibold text-[13px] truncate tracking-tight"
            style={{ color: "var(--text-primary)" }}
          >
            AI Cost Control
          </motion.span>
        )}
        {/* 折叠按钮 — 桌面端 */}
        <button
          onClick={toggle}
          className={cn(
            "ml-auto size-7 flex items-center justify-center rounded-md hover:bg-black/[0.04] dark:hover:bg-white/[0.06] transition-colors hidden lg:flex",
            collapsed && "lg:hidden",
          )}
          aria-label={collapsed ? "展开侧边栏" : "折叠侧边栏"}
        >
          <ChevronLeft className="size-3.5" style={{ color: "var(--text-tertiary)" }} />
        </button>
        {/* 关闭按钮 — 移动端 */}
        <button
          onClick={() => setMobileOpen(false)}
          className="ml-auto size-7 flex items-center justify-center rounded-md hover:bg-black/[0.04] dark:hover:bg-white/[0.06] transition-colors lg:hidden"
          aria-label="关闭侧边栏"
        >
          <X className="size-4" style={{ color: "var(--text-tertiary)" }} />
        </button>
      </div>

      {/* 搜索框 — 仅展开时显示 */}
      {!collapsed && (
        <div className="px-3 pb-2">
          <div className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-black/[0.04] dark:bg-white/[0.06] text-sm transition-colors focus-within:ring-2 focus-within:ring-[var(--brand-accent)]/20">
            <Search className="size-3.5 shrink-0" style={{ color: "var(--text-tertiary)" }} />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder={t("sidebar.search", "搜索页面...")}
              className="flex-1 bg-transparent outline-none text-[13px] placeholder:text-[var(--text-tertiary)]"
              style={{ color: "var(--text-primary)" }}
              data-search-input
            />
            {searchQuery && (
              <button
                onClick={() => setSearchQuery("")}
                className="p-0.5 rounded hover:bg-black/[0.06] dark:hover:bg-white/[0.06]"
              >
                <X className="size-3" style={{ color: "var(--text-tertiary)" }} />
              </button>
            )}
          </div>
        </div>
      )}

      {/* 导航区域 */}
      <nav className="flex-1 overflow-y-auto py-1 px-2 space-y-0.5">
        {/* 折叠展开按钮 — 当侧边栏折叠时，在导航区顶部显示 */}
        {collapsed && (
          <button
            onClick={toggle}
            className="w-full flex items-center justify-center py-2 mb-1 rounded-lg hover:bg-black/[0.04] dark:hover:bg-white/[0.06] transition-colors"
          >
            <ChevronRight className="size-4" style={{ color: "var(--text-tertiary)" }} />
          </button>
        )}

        {/* 分组导航 */}
        {filteredGroups.map((group, gi) => (
          <div key={gi} className="mb-0.5">
            {/* 分组标题 */}
            {!collapsed && (
              <button
                onClick={() => toggleGroup(gi)}
                className={cn(
                  "flex items-center gap-1.5 w-full px-3 py-1.5 text-[10px] font-semibold uppercase tracking-wider transition-colors",
                  collapsedGroups.has(gi) && "opacity-50",
                )}
                style={{ color: "var(--text-tertiary)" }}
              >
                <motion.span
                  animate={{ rotate: collapsedGroups.has(gi) ? -90 : 0 }}
                  transition={{ duration: 0.15 }}
                  className="flex items-center"
                >
                  <ChevronDown className="size-3" />
                </motion.span>
                {t(group.labelKey, group.label)}
              </button>
            )}

            {/* 分组项目 */}
            <AnimatePresence initial={false}>
              {(collapsed || !collapsedGroups.has(gi)) && (
                <motion.div
                  initial={{ height: 0, opacity: 0 }}
                  animate={{ height: "auto", opacity: 1 }}
                  exit={{ height: 0, opacity: 0 }}
                  transition={{ duration: 0.18, ease: [0.25, 0.1, 0.25, 1] }}
                  className="overflow-hidden"
                >
                  {group.items.map((item) => (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      end={item.to === "/"}
                      onClick={handleNavClick}
                      className={({ isActive }) =>
                        cn(
                          "flex items-center gap-3 px-3 py-2 rounded-lg text-[13px] relative transition-colors group",
                          collapsed ? "justify-center px-2" : "",
                          isActive
                            ? "font-medium"
                            : "hover:bg-black/[0.03] dark:hover:bg-white/[0.04]",
                        )
                      }
                      style={({ isActive }) => ({
                        color: isActive ? "var(--brand-accent)" : "var(--text-secondary)",
                      })}
                    >
                      {({ isActive }) => (
                        <>
                          {/* 左侧激活指示条 — 仅展开时显示 */}
                          {isActive && !collapsed && (
                            <motion.div
                              layoutId="sidebar-active-bar"
                              className="absolute left-0 top-1.5 bottom-1.5 w-[3px] rounded-r-full"
                              style={{ background: "var(--brand-accent)" }}
                              transition={{ type: "spring", stiffness: 400, damping: 30 }}
                            />
                          )}
                          {/* 折叠时的激活态 — 圆角背景 */}
                          {isActive && collapsed && (
                            <motion.div
                              layoutId="sidebar-active-pill"
                              className="absolute inset-1 rounded-lg"
                              style={{ background: "var(--brand-50)" }}
                              transition={{ type: "spring", stiffness: 400, damping: 30 }}
                            />
                          )}
                          <div className="relative shrink-0">
                            <item.icon
                              className={cn("shrink-0", collapsed ? "size-[20px]" : "size-[18px]")}
                            />
                            {/* 通知徽章 */}
                            {item.badge && (
                              <span className="absolute -top-0.5 -right-0.5 size-2 rounded-full bg-[var(--color-danger)] z-20 ring-2 ring-white dark:ring-[#1c1c1e]" />
                            )}
                          </div>
                          {!collapsed && (
                            <span className="truncate">{t(item.label)}</span>
                          )}
                        </>
                      )}
                    </NavLink>
                  ))}
                </motion.div>
              )}
            </AnimatePresence>

            {/* 分隔线 */}
            {gi < filteredGroups.length - 1 && !collapsed && (
              <div className="mx-3 my-1.5 border-t" style={{ borderColor: "var(--separator)" }} />
            )}
          </div>
        ))}

        {/* 无搜索结果 */}
        {filteredGroups.length === 0 && !collapsed && (
          <div className="px-3 py-8 text-center" style={{ color: "var(--text-tertiary)" }}>
            <p className="text-[13px]">{t("sidebar.noResults", "未找到匹配页面")}</p>
          </div>
        )}
      </nav>

      {/* 底部工具栏 */}
      <div className="p-2 border-t shrink-0 space-y-1" style={{ borderColor: "var(--separator)" }}>
        {/* 主题切换 */}
        <button
          onClick={cycleTheme}
          className={cn(
            "flex items-center gap-3 w-full px-3 py-2 rounded-lg text-[13px] transition-colors",
            collapsed ? "justify-center px-2" : "",
          )}
          style={{ color: "var(--text-secondary)" }}
          title={themeLabel}
        >
          <ThemeIcon className="size-[18px] shrink-0" />
          {!collapsed && <span>{themeLabel}</span>}
        </button>

        {/* 快捷键提示 — 仅展开时 */}
        {!collapsed && (
          <div className="flex items-center gap-1.5 px-3">
            <kbd className="px-1.5 py-0.5 rounded text-[10px] font-mono" style={{ background: "var(--secondary)", color: "var(--text-tertiary)" }}>⌘K</kbd>
            <span className="flex-1 text-[11px]" style={{ color: "var(--text-tertiary)" }}>搜索</span>
            <kbd className="px-1.5 py-0.5 rounded text-[10px] font-mono" style={{ background: "var(--secondary)", color: "var(--text-tertiary)" }}>⌘B</kbd>
          </div>
        )}

        {/* 用户信息 + 退出 */}
        <div className={cn("flex items-center gap-3 px-3 py-1.5 rounded-lg", collapsed && "justify-center px-2")}>
          {/* 头像 */}
          <div
            className="size-7 rounded-full flex items-center justify-center shrink-0"
            style={{ background: "var(--brand-accent)" }}
          >
            <span className="text-white text-[11px] font-semibold">
              {user?.username?.charAt(0).toUpperCase() || "U"}
            </span>
          </div>
          {!collapsed && (
            <>
              <div className="min-w-0 flex-1">
                <p className="text-[13px] font-medium truncate" style={{ color: "var(--text-primary)" }}>
                  {user?.username || "用户"}
                </p>
                <p className="text-[11px] truncate" style={{ color: "var(--text-tertiary)" }}>
                  {user?.email || ""}
                </p>
              </div>
              <button
                onClick={() => { logout(); navigate("/login"); }}
                className="size-7 flex items-center justify-center rounded-md hover:bg-black/[0.04] dark:hover:bg-white/[0.06] transition-colors shrink-0"
                title="退出登录"
              >
                <LogOut className="size-3.5" style={{ color: "var(--text-tertiary)" }} strokeWidth={1.75} />
              </button>
            </>
          )}
        </div>

        {/* 语言切换 */}
        <div className={cn("flex", collapsed && "justify-center")}>
          <LanguageSwitcher />
        </div>
      </div>
    </>
  );

  return (
    <>
      {/* 移动端遮罩 */}
      {mobileOpen && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          className="fixed inset-0 bg-black/30 z-30 lg:hidden"
          onClick={() => setMobileOpen(false)}
        />
      )}

      {/* 桌面端侧边栏 — 液态玻璃 */}
      <aside
        className={cn(
          "flex-col shrink-0 z-20 hidden lg:flex transition-all duration-300 ease-out",
          collapsed ? "w-[52px]" : "w-[220px]",
        )}
        style={{
          background: "rgba(28, 28, 30, 0.82)",
          backdropFilter: "blur(40px) saturate(1.2)",
          WebkitBackdropFilter: "blur(40px) saturate(1.2)",
          borderRight: "1px solid var(--border-subtle)",
        }}
      >
        {sidebarContent}
      </aside>

      {/* 移动端侧边栏（覆盖层） */}
      <aside
        className={cn(
          "flex-col h-screen fixed top-0 left-0 z-40 transition-transform duration-300 ease-out lg:hidden",
          mobileOpen ? "translate-x-0" : "-translate-x-full",
          "w-[260px]",
        )}
        style={{
          background: "rgba(28, 28, 30, 0.88)",
          backdropFilter: "blur(40px) saturate(1.2)",
          WebkitBackdropFilter: "blur(40px) saturate(1.2)",
          borderRight: "1px solid var(--border-subtle)",
        }}
      >
        {sidebarContent}
      </aside>
    </>
  );
}
