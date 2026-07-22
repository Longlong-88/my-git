import * as React from "react";
import { cn } from "@/lib/utils";

/**
 * Card 容器 — 深色扁平卡片 v2.0
 *
 * 视觉规格（严格遵循 redesign-plan）：
 * - 背景: var(--bg-surface) = #2C2C2E
 * - 边框: 1px solid var(--border-subtle) = rgba(255,255,255,0.08)
 * - 圆角: 16px
 * - 阴影: none（纯扁平，无阴影体系）
 * - hover: border-color 变为 var(--border-strong)
 *
 * 变体:
 * - default: 标准 card
 * - interactive: cursor-pointer, hover 时 bg 提亮到 --bg-surface-2
 * - compact: p-4 (16px 内边距)
 * - flush: p-0 (无内边距, 用于表格容器)
 */

type CardVariant = "default" | "interactive" | "compact" | "flush";

interface AppleCardProps extends React.HTMLAttributes<HTMLDivElement> {
  children: React.ReactNode;
  variant?: CardVariant;
  /** @deprecated 使用 variant="flush" 替代 */
  noPadding?: boolean;
}

export function AppleCard({
  className,
  children,
  variant = "default",
  noPadding,
  ...props
}: AppleCardProps) {
  const effectiveVariant: CardVariant = noPadding ? "flush" : variant;

  return (
    <div
      className={cn(
        "rounded-[16px] border transition-colors duration-150",
        effectiveVariant === "interactive" && "cursor-pointer hover:bg-[var(--bg-surface-2)]",
        effectiveVariant === "compact" && "p-4",
        effectiveVariant === "flush" && "p-0 overflow-hidden",
        effectiveVariant === "default" && "p-5",
        className,
      )}
      style={{
        background: "var(--bg-surface)",
        borderColor: "var(--border-subtle)",
      }}
      {...props}
    >
      {children}
    </div>
  );
}
