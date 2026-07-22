import type { ReactNode } from "react";
import type { LucideIcon } from "lucide-react";
import { cn } from "@/lib/utils";

/**
 * Apple HIG 标准化空状态组件
 *
 * 四要素：底衬图标 + 主标题 + 描述 + 操作按钮
 * 全站统一使用，替代内联的空状态散落代码。
 *
 * 支持两种图标方式：
 * - 传递 Lucide 图标组件（推荐）：`icon={Inbox}`
 * - 传递自定义 ReactNode（兼容旧版）：`icon={<span>...</span>}`
 *
 * @deprecated Use {@link StatusDisplay} with `variant="empty"` instead.
 *             迁移指南：`<EmptyState icon={X} title={...} description={...} actionLabel={...} onAction={...} />`
 *             替换为 `<StatusDisplay variant="empty" title={...} description={...} actionLabel={...} onAction={...} />`
 */
interface EmptyStateProps {
  /** Lucide 图标组件 或 自定义 ReactNode（向后兼容） */
  icon?: LucideIcon | ReactNode;
  /** 主标题（15px/600） */
  title?: string;
  /** 辅助描述文字（13px/secondary） */
  description?: string;
  /** 操作按钮文字 */
  actionLabel?: string;
  /** 操作按钮点击回调 */
  onAction?: () => void;
  className?: string;
}

/** 判断是否为 Lucide 图标组件（ForwardRef 组件） */
function isLucideIcon(icon: unknown): icon is LucideIcon {
  if (typeof icon === "function") return true;
  return typeof icon === "object" && icon !== null && "$$typeof" in icon && "render" in icon;
}

/** 判断是否为可渲染的 React 节点（排除纯对象） */
function isRenderable(node: unknown): boolean {
  if (node == null) return true;
  if (typeof node === "string" || typeof node === "number" || typeof node === "boolean") return true;
  if (Array.isArray(node)) return true;
  if (typeof node === "object" && node !== null && "$$typeof" in node) return true;
  return false;
}

export function EmptyState({
  icon: Icon,
  title,
  description,
  actionLabel,
  onAction,
  className,
}: EmptyStateProps) {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center py-12 px-4 text-center",
        className,
      )}
      role="status"
    >
      {/* 图标底衬 — 52px 圆角方形 */}
      {Icon && (
        <div
          className="size-[52px] rounded-[13px] flex items-center justify-center mb-3.5"
          style={{ background: "var(--secondary)" }}
        >
          {isLucideIcon(Icon) ? (
            <Icon
              className="size-6"
              style={{ color: "var(--text-tertiary)" }}
              strokeWidth={1.5}
            />
          ) : isRenderable(Icon) ? (
            Icon
          ) : null}
        </div>
      )}

      {/* 主标题 */}
      {title && (
        <h3
          className="text-[15px] font-semibold mb-1"
          style={{ color: "var(--text-primary)" }}
        >
          {title}
        </h3>
      )}

      {/* 描述 */}
      {description && (
        <p
          className="text-[13px] max-w-[320px] leading-relaxed mb-4"
          style={{ color: "var(--text-secondary)" }}
        >
          {description}
        </p>
      )}

      {/* 操作按钮 — Ghost Button 样式 */}
      {actionLabel && onAction && (
        <button
          onClick={onAction}
          className="px-4 py-2 text-[13px] font-medium rounded-[6px] border
                     transition-all duration-150
                     hover:border-[rgba(0,0,0,0.16)] active:scale-[0.97]"
          style={{
            borderColor: "var(--border-color)",
            color: "var(--text-primary)",
            background: "var(--surface-primary)",
          }}
        >
          {actionLabel}
        </button>
      )}
    </div>
  );
}
