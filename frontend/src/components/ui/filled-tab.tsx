import * as React from "react";
import { motion, AnimatePresence } from "framer-motion";
import { cn } from "@/lib/utils";

/**
 * FilledTab — Apple 风格填充式 Tab 导航
 *
 * 手册 1.7 规范：
 * - 外层：flex + 1px 边框 + overflow:hidden
 * - 选中态：实心背景 + 白色文字
 * - 未选中：透明背景 + 灰色文字
 * - 切换时内容区 fade + slide 动效
 */
export interface FilledTabOption<T extends string = string> {
  label: string;
  value: T;
}

interface FilledTabProps<T extends string = string> {
  tabs: FilledTabOption<T>[];
  value: T;
  onChange: (value: T) => void;
  className?: string;
  /** 尺寸变体 */
  size?: "sm" | "md";
}

export function FilledTab<T extends string = string>({
  tabs,
  value,
  onChange,
  className,
  size = "md",
}: FilledTabProps<T>) {
  return (
    <div
      className={cn(
        "inline-flex gap-0 border border-[var(--border-light,rgba(0,0,0,0.06))] rounded-[var(--radius-sm,6px)] overflow-hidden",
        className,
      )}
      role="tablist"
    >
      {tabs.map((tab) => {
        const isActive = tab.value === value;
        return (
          <button
            key={tab.value}
            role="tab"
            aria-selected={isActive}
            onClick={() => onChange(tab.value)}
            className={cn(
              "relative font-medium cursor-pointer transition-all duration-[0.15s] select-none outline-none",
              size === "sm"
                ? "px-3 py-1.5 text-[12px]"
                : "px-4 py-[7px] text-[13px]",
              isActive
                ? "bg-[var(--text-primary,#1d1d1f)] text-white"
                : "text-[var(--text-secondary,#86868b)] hover:text-[var(--text-primary,#1d1d1f)]",
              "focus-visible:z-10 focus-visible:ring-2 focus-visible:ring-[var(--brand-accent,#007aff)]/30",
            )}
          >
            {tab.label}
          </button>
        );
      })}
    </div>
  );
}

/**
 * FilledTabContent — FilledTab 的内容区包装器
 *
 * 在 tab 切换时提供 fade + slide 动效。
 * 使用 key={value} 触发 React 重新挂载以干净地驱动 enter/exit 动画。
 */
interface FilledTabContentProps {
  value: string;
  children: React.ReactNode;
  className?: string;
}

export function FilledTabContent({
  value,
  children,
  className,
}: FilledTabContentProps) {
  return (
    <AnimatePresence mode="wait">
      <motion.div
        key={value}
        initial={{ opacity: 0, y: 4 }}
        animate={{ opacity: 1, y: 0 }}
        exit={{ opacity: 0, y: -4 }}
        transition={{ duration: 0.2, ease: "easeOut" }}
        className={className}
      >
        {children}
      </motion.div>
    </AnimatePresence>
  );
}
