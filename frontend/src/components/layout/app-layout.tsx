import { useState, useCallback, useEffect } from "react";
import { Outlet, useLocation } from "react-router-dom";
import { AnimatePresence, motion } from "framer-motion";
import { DockSidebar } from "./dock-sidebar";
import { TopBar } from "./top-bar";
import { CommandPalette } from "@/components/CommandPalette";
import { useKeyboardShortcuts } from "@/hooks/useKeyboardShortcuts";
import { useSidebarStore } from "@/store/sidebar-store";

// ── 带页面过渡动画的 Outlet ──────────────────────────────────────────────────

function AnimatedOutlet() {
  const location = useLocation();
  return (
    <AnimatePresence mode="wait">
      <motion.div
        key={location.pathname}
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        exit={{ opacity: 0, y: -8 }}
        transition={{ duration: 0.3, ease: [0.0, 0.0, 0.2, 1] }}
      >
        <Outlet />
      </motion.div>
    </AnimatePresence>
  );
}

// ── AppLayout 主组件 v2.0 ────────────────────────────────────────────────────

export function AppLayout() {
  const [theme, setTheme] = useState<"dark" | "light">("dark");
  const [commandPaletteOpen, setCommandPaletteOpen] = useState(false);
  const [shortcutsHelpOpen, setShortcutsHelpOpen] = useState(false);
  const mobileOpen = useSidebarStore((s) => s.mobileOpen);
  const toggleSidebar = useSidebarStore((s) => s.toggle);
  const setMobileOpen = useSidebarStore((s) => s.setMobileOpen);

  const handleOpenCommandPalette = useCallback(() => {
    setCommandPaletteOpen((prev) => !prev);
  }, []);

  const handleShowShortcutsHelp = useCallback(() => {
    setShortcutsHelpOpen((prev) => !prev);
  }, []);

  // 注册全局快捷键
  useKeyboardShortcuts({
    onOpenCommandPalette: handleOpenCommandPalette,
    onToggleSidebar: toggleSidebar,
    onShowHelp: handleShowShortcutsHelp,
  });

  useEffect(() => {
    const handler = () => setCommandPaletteOpen(true);
    window.addEventListener("open-command-palette", handler);
    return () => window.removeEventListener("open-command-palette", handler);
  }, []);

  const toggleTheme = useCallback(() => {
    setTheme((prev) => (prev === "dark" ? "light" : "dark"));
  }, []);

  // 同步主题 class 到 <html> 根元素
  useEffect(() => {
    const root = document.documentElement;
    if (theme === "light") {
      root.classList.add("light");
    } else {
      root.classList.remove("light");
    }
  }, [theme]);

  const handleToggleMobileSidebar = useCallback(() => {
    setMobileOpen(!mobileOpen);
  }, [mobileOpen, setMobileOpen]);

  return (
    <div
      className="flex h-screen overflow-hidden"
      style={{ background: "var(--bg-base)" }}
    >
      {/* Skip-to-content link */}
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-[100] focus:px-4 focus:py-2 focus:bg-[var(--accent-blue)] focus:text-white focus:rounded-lg focus:text-[13px] focus:font-medium focus:outline-none"
      >
        Skip to main content
      </a>

      {/* Dock 图标侧边栏 — 桌面端始终可见 */}
      <aside className="hidden lg:flex items-center pl-2 z-30">
        <DockSidebar />
      </aside>

      {/* 移动端侧边栏 — 遮罩 + 滑入 */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div className="absolute inset-0 bg-black/30" onClick={() => setMobileOpen(false)} />
          <div className="absolute left-2 top-4">
            <DockSidebar />
          </div>
        </div>
      )}

      {/* 右侧主区域 — 24px 圆角外框 */}
      <div className="flex-1 flex flex-col overflow-hidden min-w-0 px-1 md:px-2 py-2">
        <div
          className="flex-1 flex flex-col overflow-hidden rounded-[16px] md:rounded-[24px]"
          style={{
            background: "var(--bg-base)",
            border: "1px solid var(--border-subtle)",
          }}
        >
          {/* 顶部导航栏 */}
          <TopBar theme={theme} onToggleTheme={toggleTheme} onToggleMobileSidebar={handleToggleMobileSidebar} />

          {/* 主内容区 */}
          <main id="main-content" className="flex-1 overflow-y-auto">
            <div className="p-4 md:p-6 lg:p-8 max-w-[1440px] mx-auto">
              <AnimatedOutlet />
            </div>
          </main>
        </div>
      </div>

      {/* 全局命令面板 (⌘K) */}
      <CommandPalette
        open={commandPaletteOpen}
        onClose={() => setCommandPaletteOpen(false)}
      />

      {/* 快捷键帮助面板 (?) */}
      <ShortcutsHelpPanel
        open={shortcutsHelpOpen}
        onClose={() => setShortcutsHelpOpen(false)}
      />
    </div>
  );
}

// ── 快捷键帮助面板 ────────────────────────────────────────────────────────────

interface ShortcutRow {
  keys: string[];
  description: string;
}

const SHORTCUTS: ShortcutRow[] = [
  { keys: ["⌘", "K"], description: "打开命令面板 / 全局搜索" },
  { keys: ["⌘", "B"], description: "切换侧边栏展开 / 折叠" },
  { keys: ["?"], description: "显示此快捷键帮助" },
  { keys: ["/"], description: "聚焦搜索框" },
  { keys: ["Esc"], description: "关闭弹窗 / 面板" },
  { keys: ["↑", "↓"], description: "列表 / 搜索结果中导航" },
  { keys: ["↵ Enter"], description: "确认选择" },
];

function ShortcutsHelpPanel({
  open,
  onClose,
}: {
  open: boolean;
  onClose: () => void;
}) {
  return (
    <AnimatePresence>
      {open && (
        <>
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 bg-black/30 z-50"
            onClick={onClose}
          />
          <motion.div
            initial={{ opacity: 0, scale: 0.95, y: 8 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.95, y: 8 }}
            transition={{ duration: 0.2, ease: [0.25, 0.1, 0.25, 1] }}
            className="fixed top-[20%] left-1/2 -translate-x-1/2 w-full max-w-md z-50"
          >
            <div
              className="rounded-2xl p-6"
              style={{
                background: "var(--bg-elevated)",
                border: "1px solid var(--border-strong)",
              }}
            >
              <h2 className="text-title2 mb-4" style={{ color: "var(--text-primary)" }}>
                键盘快捷键
              </h2>
              <div className="space-y-1">
                {SHORTCUTS.map((row, i) => (
                  <div
                    key={i}
                    className="flex items-center justify-between py-2 px-2 rounded-lg transition-colors"
                    style={{ color: "var(--text-secondary)" }}
                  >
                    <span className="text-body">{row.description}</span>
                    <div className="flex items-center gap-0.5">
                      {row.keys.map((key, ki) => (
                        <span key={ki} className="flex items-center gap-0.5">
                          <kbd
                            className="px-1.5 py-0.5 rounded-md text-caption2 font-mono"
                            style={{
                              background: "var(--bg-surface-2)",
                              color: "var(--text-primary)",
                            }}
                          >
                            {key}
                          </kbd>
                          {ki < row.keys.length - 1 && (
                            <span style={{ color: "var(--text-tertiary)" }} className="mx-0.5 text-xs">+</span>
                          )}
                        </span>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
              <button
                onClick={onClose}
                className="mt-4 w-full py-2 text-caption text-center rounded-lg hover:bg-white/5 transition-colors"
                style={{ color: "var(--text-secondary)" }}
              >
                关闭 (Esc)
              </button>
            </div>
          </motion.div>
        </>
      )}
    </AnimatePresence>
  );
}
