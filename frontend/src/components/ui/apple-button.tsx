import * as React from "react";
import { cn } from "@/lib/utils";

/**
 * Button 系统 — 深色主题 v2.0
 *
 * 视觉规格（严格遵循 redesign-plan）：
 * - 圆角: 10px, 高度: 36px(sm) / 44px(default)
 *
 * 变体:
 * 1. Primary:  bg var(--accent-blue) #0A84FF, text white, hover brightness(1.15), active brightness(0.95)
 * 2. Secondary: bg var(--bg-surface-2), text var(--text-secondary), border 1px var(--border-subtle)
 * 3. Ghost: bg transparent, hover bg-white/5
 * 4. Danger: bg var(--accent-red), text white
 * 5. Icon Only: w-9 h-9 rounded-lg
 */

type AppleButtonVariant = "primary" | "secondary" | "ghost" | "danger" | "icon"
  | "filled" | "outlined";  // @deprecated 旧别名，Phase 3 页面改造后移除
type AppleButtonSize = "sm" | "md";

interface AppleButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: AppleButtonVariant;
  size?: AppleButtonSize;
  children: React.ReactNode;
}

export function AppleButton({
  variant = "primary",
  size = "md",
  className,
  children,
  disabled,
  ...props
}: AppleButtonProps) {
  const v = variant === "filled" ? "primary" : variant === "outlined" ? "secondary" : variant;
  const sizeClass = size === "sm" ? "h-9 px-3.5 text-[13px] gap-1.5" : "h-[44px] px-5 text-[15px] gap-2";
  const iconOnlyClass = v === "icon" ? "w-9 h-9 p-0" : "";

  return (
    <button
      className={cn(
        "inline-flex items-center justify-center font-medium rounded-[10px] select-none transition-all duration-100",
        "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent-blue)]/30 focus-visible:ring-offset-1",
        sizeClass,
        iconOnlyClass,
        disabled && "opacity-40 pointer-events-none",
        className,
      )}
      style={getVariantStyle(variant)}
      disabled={disabled}
      {...props}
    >
      {children}
    </button>
  );
}

function getVariantStyle(variant: AppleButtonVariant): React.CSSProperties {
  // 旧别名映射（Phase 3 移除）
  const v = variant === "filled" ? "primary" : variant === "outlined" ? "secondary" : variant;
  switch (v) {
    case "primary":
      return {
        background: "var(--accent-blue)",
        color: "#FFFFFF",
      };
    case "secondary":
      return {
        background: "var(--bg-surface-2)",
        color: "var(--text-secondary)",
        border: "1px solid var(--border-subtle)",
      };
    case "ghost":
      return {
        background: "transparent",
        color: "var(--text-secondary)",
      };
    case "danger":
      return {
        background: "var(--accent-red)",
        color: "#FFFFFF",
      };
    case "icon":
      return {
        background: "transparent",
        color: "var(--text-tertiary)",
      };
    default:
      return {};
  }
}
