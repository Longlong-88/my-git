import * as React from "react";
import { cn } from "@/lib/utils";

/**
 * Input — 深色输入框 v2.0
 *
 * 视觉规格（严格遵循 redesign-plan）：
 * - 背景: var(--bg-surface-2) = #3A3A3C
 * - 边框: 1px solid var(--border-subtle)
 * - 圆角: 10px
 * - 高度: 36px (compact) / 44px (default)
 * - 文字: var(--text-primary) #FFFFFF, 14px
 * - Placeholder: var(--text-tertiary)
 * - Focus: border-color var(--accent-blue) + box-shadow 0 0 0 3px rgba(10,132,255,0.15)
 */

interface AppleInputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  compact?: boolean;
}

export const AppleInput = React.forwardRef<HTMLInputElement, AppleInputProps>(
  ({ className, compact, ...props }, ref) => {
    return (
      <input
        ref={ref}
        className={cn(
          "w-full rounded-[10px] border text-[14px] px-3 transition-all duration-150",
          "placeholder:text-[var(--text-tertiary)]",
          "focus:outline-none",
          compact ? "h-9" : "h-[44px]",
          props.disabled && "opacity-50 pointer-events-none",
          className,
        )}
        style={{
          background: "var(--bg-surface-2)",
          borderColor: "var(--border-subtle)",
          color: "var(--text-primary)",
        }}
        {...props}
      />
    );
  },
);

AppleInput.displayName = "AppleInput";
