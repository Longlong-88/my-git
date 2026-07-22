"use client";

import * as React from "react";
import { motion } from "framer-motion";
import { cn } from "@/lib/utils";

/**
 * Apple iOS Segmented Control 风格标签页
 *
 * 设计规范：
 * - 胶囊容器 + 选中态填充蓝底
 * - 圆角 8px
 * - 切换时指示器 slide 动画 (Framer Motion layoutId)
 * - 字体 13px medium
 */

interface AppleTabsProps {
  defaultValue?: string;
  value?: string;
  onValueChange?: (value: string) => void;
  tabs: { value: string; label: string; content: React.ReactNode }[];
  className?: string;
}

export function AppleTabs({
  defaultValue,
  value,
  onValueChange,
  tabs,
  className,
}: AppleTabsProps) {
  const [internalValue, setInternalValue] = React.useState(defaultValue ?? tabs[0]?.value ?? "");
  const activeValue = value ?? internalValue;

  const handleChange = React.useCallback(
    (v: string) => {
      setInternalValue(v);
      onValueChange?.(v);
    },
    [onValueChange],
  );

  const activeTab = tabs.find((t) => t.value === activeValue);

  return (
    <div className={cn("space-y-4", className)}>
      {/* Segmented Control 容器 */}
      <div
        className="inline-flex items-center gap-0 rounded-lg p-0.5"
        style={{
          background: "var(--secondary, rgba(0,0,0,0.04))",
        }}
      >
        {tabs.map((tab) => (
          <button
            key={tab.value}
            onClick={() => handleChange(tab.value)}
            className={cn(
              "relative px-4 py-1.5 text-[13px] font-medium rounded-[7px] transition-colors duration-200",
              "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#007AFF]/30",
            )}
            style={{
              color:
                activeValue === tab.value
                  ? "var(--text-primary, #1d1d1f)"
                  : "var(--text-secondary, #6e6e73)",
            }}
          >
            {/* 选中态胶囊背景 */}
            {activeValue === tab.value && (
              <motion.div
                layoutId="apple-tabs-indicator"
                className="absolute inset-0 rounded-[7px]"
                style={{ background: "var(--bg-elevated)" }}
                transition={{ type: "spring", stiffness: 400, damping: 30 }}
              />
            )}
            <span className="relative z-10">{tab.label}</span>
          </button>
        ))}
      </div>

      {/* 内容区 — 带 fade 过渡 */}
      <motion.div
        key={activeValue}
        initial={{ opacity: 0, y: 4 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.2, ease: [0.25, 0.1, 0.25, 1] }}
      >
        {activeTab?.content}
      </motion.div>
    </div>
  );
}
