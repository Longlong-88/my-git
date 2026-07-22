import { motion } from "framer-motion";
import { cn } from "@/lib/utils";

/**
 * Segmented Control — iOS/macOS 风格分段控件 v2.0
 *
 * 视觉规格（严格遵循 redesign-plan）：
 * - 容器: bg var(--bg-surface-2), rounded-lg, p-1, inline-flex
 * - 选项: px-4 py-1.5 rounded-md, text-sm
 * - 选中: bg var(--bg-elevated), text-white
 * - 未选中: text var(--text-tertiary), hover:text var(--text-secondary)
 * - 滑动指示器动画: Framer Motion layoutId
 */

export interface SegmentedControlOption<T extends string = string> {
  value: T;
  label: string;
}

interface SegmentedControlProps<T extends string = string> {
  options: SegmentedControlOption<T>[];
  value: T;
  onChange: (value: T) => void;
  size?: "sm" | "md";
  className?: string;
}

export function SegmentedControl<T extends string = string>({
  options,
  value,
  onChange,
  size = "md",
  className,
}: SegmentedControlProps<T>) {
  return (
    <div
      className={cn("inline-flex items-center gap-0.5 p-1 rounded-lg", className)}
      style={{ background: "var(--bg-surface-2)" }}
      role="radiogroup"
    >
      {options.map((opt) => {
        const isActive = opt.value === value;
        return (
          <button
            key={opt.value}
            role="radio"
            aria-checked={isActive}
            onClick={() => onChange(opt.value)}
            className={cn(
              "relative font-medium transition-colors duration-200",
              size === "sm" ? "px-3 py-1 text-[12px] rounded-[6px]" : "px-4 py-1.5 text-sm rounded-md",
              isActive
                ? "text-[var(--text-primary)]"
                : "text-[var(--text-tertiary)] hover:text-[var(--text-secondary)]",
            )}
          >
            {isActive && (
              <motion.div
                layoutId="segmented-active"
                className="absolute inset-0 rounded-md"
                style={{ background: "var(--bg-elevated)" }}
                transition={{ type: "spring", stiffness: 380, damping: 30 }}
              />
            )}
            <span className="relative z-10">{opt.label}</span>
          </button>
        );
      })}
    </div>
  );
}
