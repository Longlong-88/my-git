import { Link } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { Sun, Moon, Search, Plus, Menu } from "lucide-react";
import { cn } from "@/lib/utils";

/**
 * TopBar — 顶部导航栏 v2.0
 *
 * 视觉规格（严格遵循 redesign-plan 2.3）：
 * - 高度: h-14 (56px)
 * - 背景: transparent（融入主内容区）
 * - 搜索框: w-64 h-9 rounded-lg bg-[--bg-surface-2] border border-[--border-subtle]
 * - 主按钮: bg-[--accent-blue] text-white rounded-lg px-4 h-9 text-sm font-medium
 * - 头像: w-8 h-8 rounded-full
 */

interface TopBarProps {
  theme: "dark" | "light";
  onToggleTheme: () => void;
  onToggleMobileSidebar?: () => void;
}

export function TopBar({ theme, onToggleTheme, onToggleMobileSidebar }: TopBarProps) {
  const { t } = useTranslation();

  return (
    <header className="h-14 flex items-center gap-3 px-3 md:px-4" style={{ background: "transparent" }}>
      {/* 移动端汉堡菜单 */}
      <button
        onClick={onToggleMobileSidebar}
        className="lg:hidden size-9 rounded-lg flex items-center justify-center hover:bg-white/5 transition-colors"
        style={{ color: "var(--text-tertiary)" }}
        aria-label="Toggle sidebar"
      >
        <Menu className="size-4.5" strokeWidth={1.75} />
      </button>

      {/* Logo */}
      <Link to="/" className="flex items-center gap-2 shrink-0">
        <div className="size-8 rounded-lg flex items-center justify-center" style={{ background: "var(--accent-blue)" }}>
          <span className="text-white text-[14px] font-bold">AI</span>
        </div>
        <span className="text-[15px] font-semibold hidden sm:inline" style={{ color: "var(--text-primary)" }}>
          {t("app.title")}
        </span>
      </Link>

      {/* 间隔 */}
      <div className="flex-1" />

      {/* 搜索框 */}
      <div className="hidden md:flex items-center h-9 w-64 rounded-lg px-3 gap-2" style={{ background: "var(--bg-surface-2)", border: "1px solid var(--border-subtle)" }}>
        <Search className="size-4" style={{ color: "var(--text-tertiary)" }} strokeWidth={1.5} />
        <input
          className="flex-1 bg-transparent text-[14px] outline-none placeholder:text-[var(--text-tertiary)]"
          style={{ color: "var(--text-primary)" }}
          placeholder={t("common.search")}
        />
      </div>

      {/* 新建按钮 */}
      <button
        className="flex items-center gap-1.5 h-9 px-4 rounded-lg text-[14px] font-medium transition-all duration-100"
        style={{ background: "var(--accent-blue)", color: "#FFFFFF" }}
      >
        <Plus className="size-4" strokeWidth={2} />
        <span className="hidden sm:inline">{t("common.new")}</span>
      </button>

      {/* 主题切换 */}
      <button
        onClick={onToggleTheme}
        className={cn(
          "size-9 rounded-lg flex items-center justify-center transition-colors duration-150",
          "hover:bg-white/5",
        )}
        style={{ color: "var(--text-tertiary)" }}
      >
        {theme === "dark" ? <Sun className="size-4.5" /> : <Moon className="size-4.5" />}
      </button>

      {/* 通知 */}
      <button className="relative size-9 rounded-lg flex items-center justify-center hover:bg-white/5 transition-colors duration-150" style={{ color: "var(--text-tertiary)" }}>
        <BellIcon className="size-4.5" />
      </button>

      {/* 头像 */}
      <div className="w-8 h-8 rounded-full overflow-hidden" style={{ background: "var(--bg-surface-2)" }}>
        <div className="w-full h-full flex items-center justify-center text-[13px] font-medium" style={{ color: "var(--text-secondary)" }}>
          U
        </div>
      </div>
    </header>
  );
}

function BellIcon({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.75} strokeLinecap="round" strokeLinejoin="round">
      <path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9" />
      <path d="M13.73 21a2 2 0 0 1-3.46 0" />
    </svg>
  );
}
