/** 全局键盘快捷键 Hook。

快捷键映射:
    Ctrl+K / Cmd+K  → 打开命令面板 (全局搜索)
    Ctrl+B / Cmd+B  → 切换侧边栏折叠
    ?               → 显示快捷键帮助面板
    Escape          → 关闭弹窗/面板
    /               → 聚焦搜索框 (页面级)

用法:
    // 在 AppLayout 中注册全局快捷键
    useKeyboardShortcuts({ onToggleSidebar, onOpenCommandPalette });
*/

import { useEffect } from "react";

export interface ShortcutHandlers {
  /** Ctrl+K — 打开命令面板 */
  onOpenCommandPalette?: () => void;
  /** Ctrl+B — 切换侧边栏 */
  onToggleSidebar?: () => void;
  /** ? — 显示快捷键帮助 */
  onShowHelp?: () => void;
  /** 自定义快捷键 */
  custom?: Record<string, () => void>;
}

/** 判断是否为输入元素 (input/textarea/contenteditable)，避免快捷键误触发 */
function isInputFocused(): boolean {
  const el = document.activeElement;
  if (!el) return false;
  const tag = el.tagName.toLowerCase();
  if (tag === "input" || tag === "textarea" || tag === "select") return true;
  if ((el as HTMLElement).isContentEditable) return true;
  // 忽略 Monaco Editor / CodeMirror 等代码编辑器
  if (el.closest(".monaco-editor, .cm-editor, [role='textbox']")) return true;
  return false;
}

export function useKeyboardShortcuts(handlers: ShortcutHandlers) {
  useEffect(() => {
    function onKeyDown(e: KeyboardEvent) {
      const mod = e.metaKey || e.ctrlKey;

      // Ctrl+K — 命令面板 (不拦截输入框)
      if (mod && e.key === "k") {
        e.preventDefault();
        handlers.onOpenCommandPalette?.();
        return;
      }

      // Ctrl+B — 侧边栏切换
      if (mod && e.key === "b") {
        e.preventDefault();
        handlers.onToggleSidebar?.();
        return;
      }

      // ? — 快捷键帮助 (仅非输入状态)
      if (e.key === "?" && !mod && !isInputFocused()) {
        e.preventDefault();
        handlers.onShowHelp?.();
        return;
      }

      // / — 聚焦搜索 (仅非输入状态)
      if (e.key === "/" && !mod && !isInputFocused()) {
        // 不 preventDefault，仅在非输入框时聚焦搜索
        const searchInput = document.querySelector<HTMLInputElement>(
          '[data-search-input], [data-global-search]'
        );
        if (searchInput) {
          e.preventDefault();
          searchInput.focus();
        }
      }

      // Escape — 关闭各类弹窗 (由各组件自行处理)
      // 全局层面：不做任何事，让事件冒泡

      // 自定义快捷键
      if (handlers.custom) {
        for (const [combo, handler] of Object.entries(handlers.custom)) {
          const parts = combo.toLowerCase().split("+");
          const needsCtrl = parts.includes("ctrl") || parts.includes("mod");
          const needsShift = parts.includes("shift");
          const needsAlt = parts.includes("alt");
          const key = parts[parts.length - 1];

          const modsMatch =
            (!needsCtrl || mod) &&
            (!needsShift || e.shiftKey) &&
            (!needsAlt || e.altKey);

          if (modsMatch && e.key.toLowerCase() === key && !isInputFocused()) {
            e.preventDefault();
            handler();
            return;
          }
        }
      }
    }

    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [handlers]);
}
