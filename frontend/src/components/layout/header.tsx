import { useLocation, Link } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { useAuthStore } from "@/store/auth-store";
import { useSidebarStore } from "@/store/sidebar-store";
import { useOverviewWS } from "@/hooks/useWebSocket";
import { cn } from "@/lib/utils";
import {
  ChevronRight,
  Bell,
  Search,
  Menu,
} from "lucide-react";

// ── 路由 → 页面标题映射 ──────────────────────────────────────────────────────

const routeLabels: Record<string, string> = {
  "/": "nav.dashboard",
  "/sessions": "nav.sessions",
  "/projects": "nav.projects",
  "/analysis": "nav.analysis",
  "/analytics": "nav.analytics",
  "/optimization": "nav.optimization",
  "/budgets": "nav.budgets",
  "/alerts": "nav.alerts",
  "/organizations": "nav.organizations",
  "/settings": "nav.settings",
  "/monitoring": "nav.monitoring",
  "/root-cause": "nav.rootCause",
  "/agent": "nav.agent",
  "/routing": "nav.routing",
  "/chat": "nav.chat",
};

function useBreadcrumbs() {
  const { pathname } = useLocation();
  const segments = pathname.split("/").filter(Boolean);

  const crumbs: { label: string; href?: string }[] = [];

  if (segments.length === 0) {
    return { crumbs, pageKey: "/" };
  }

  const base = segments[0];
  crumbs.push({
    label: routeLabels[`/${base}`] || base,
    href: `/${base}`,
  });

  if (segments.length > 1) {
    crumbs.push({ label: decodeURIComponent(segments[1]) });
  }

  return {
    crumbs,
    pageKey: `/${base}`,
  };
}

// ── 事件：打开命令面板 ─────────────────────────────────────────────────────

function emitOpenCommandPalette() {
  window.dispatchEvent(new CustomEvent("open-command-palette"));
}

// ── Header 组件 ─────────────────────────────────────────────────────────────

export function Header() {
  const { t } = useTranslation();
  const user = useAuthStore((s) => s.user);
  const setMobileOpen = useSidebarStore((s) => s.setMobileOpen);
  const { crumbs } = useBreadcrumbs();

  // WebSocket 实时连接状态
  const { isConnected } = useOverviewWS();

  return (
    <header
      className={cn(
        "h-12 shrink-0 flex items-center gap-4 px-4 lg:px-6 z-10",
        // Header 透明，融入底色
        "bg-transparent",
      )}
    >
      {/* 左侧：移动端菜单按钮 + 面包屑 */}
      <div className="flex items-center gap-3 min-w-0 flex-1">
        {/* 移动端菜单按钮 */}
        <button
          className="size-8 flex items-center justify-center rounded-md hover:bg-black/[0.04] dark:hover:bg-white/[0.06] transition-colors lg:hidden shrink-0"
          onClick={() => setMobileOpen(true)}
          aria-label="打开侧边栏"
        >
          <Menu className="size-4" strokeWidth={1.75} style={{ color: "var(--text-secondary)" }} />
        </button>

        {/* 面包屑导航 */}
        {crumbs.length > 0 && (
          <nav className="flex items-center gap-1.5 min-w-0">
            {crumbs.map((crumb, i) => (
              <span key={i} className="flex items-center gap-1.5 min-w-0">
                {i > 0 && (
                  <ChevronRight
                    className="size-3.5 shrink-0"
                    strokeWidth={1.5}
                    style={{ color: "var(--text-quaternary)" }}
                  />
                )}
                {crumb.href ? (
                  <Link
                    to={crumb.href}
                    className="text-[12px] hover:underline transition-colors truncate"
                    style={{ color: "var(--text-tertiary)" }}
                  >
                    {t(crumb.label)}
                  </Link>
                ) : (
                  <span
                    className="text-[12px] font-semibold truncate"
                    style={{ color: "var(--text-primary)" }}
                  >
                    {crumb.label}
                  </span>
                )}
              </span>
            ))}
          </nav>
        )}
      </div>

      {/* 右侧：搜索 + WS状态 + 通知 + 用户头像 */}
      <div className="flex items-center gap-1 shrink-0">
        {/* WebSocket 连接状态 */}
        <span
          className="size-2 rounded-full shrink-0"
          style={{ background: isConnected ? "var(--color-success)" : "var(--text-tertiary)" }}
          title={isConnected ? "实时连接已建立" : "实时连接断开"}
        />

        {/* 搜索按钮 */}
        <button
          onClick={emitOpenCommandPalette}
          className="size-8 flex items-center justify-center rounded-md hover:bg-black/[0.04] dark:hover:bg-white/[0.06] transition-colors"
          aria-label="搜索 (⌘K)"
        >
          <Search className="size-[18px]" strokeWidth={1.75} style={{ color: "var(--text-secondary)" }} />
        </button>

        {/* 通知铃铛 */}
        <Link
          to="/alerts"
          className="size-8 flex items-center justify-center rounded-md hover:bg-black/[0.04] dark:hover:bg-white/[0.06] transition-colors relative"
          aria-label={t("nav.alerts")}
        >
          <Bell className="size-[18px]" strokeWidth={1.75} style={{ color: "var(--text-secondary)" }} />
          {/* 通知红点 */}
          <span className="absolute top-2 right-2 size-2 rounded-full bg-[var(--color-danger)] ring-2 ring-[var(--page-bg,#e2ecf6)] dark:ring-[var(--page-bg,#0d0d0f)]" />
        </Link>

        {/* 用户头像（迷你） */}
        <div className="ml-1 flex items-center">
          <div
            className="size-7 rounded-full flex items-center justify-center shrink-0"
            style={{ background: "var(--brand-accent)" }}
            title={user?.username || "用户"}
          >
            <span className="text-white text-[11px] font-semibold">
              {user?.username?.charAt(0).toUpperCase() || "U"}
            </span>
          </div>
        </div>
      </div>
    </header>
  );
}
