"use client";

import * as React from "react";
import { ChevronDown } from "lucide-react";
import { cn } from "@/lib/utils";

/**
 * Apple HIG 标准 Select 组件
 *
 * 设计规范：
 * - 白底 + 细边框 rgba(0,0,0,0.06), 圆角 8px
 * - focus 时蓝环 #007AFF 0 0 0 3px
 * - 下拉图标使用 ChevronDown
 * - 支持 sm/md 两种尺寸
 */

interface AppleSelectOption {
  value: string;
  label: string;
  disabled?: boolean;
}

interface AppleSelectProps {
  options: AppleSelectOption[];
  value?: string;
  defaultValue?: string;
  onChange?: (value: string) => void;
  placeholder?: string;
  disabled?: boolean;
  size?: "sm" | "md";
  className?: string;
  "aria-label"?: string;
  id?: string;
}

const sizeClasses: Record<string, string> = {
  sm: "h-9 text-[13px] px-2.5 rounded-lg",
  md: "h-[44px] text-[15px] px-3.5 rounded-[10px]",
};

const iconSize: Record<string, string> = {
  sm: "size-3.5 right-2.5",
  md: "size-4 right-3.5",
};

export function AppleSelect({
  options,
  value,
  defaultValue,
  onChange,
  placeholder,
  disabled,
  size = "md",
  className,
  "aria-label": ariaLabel,
  id,
}: AppleSelectProps) {
  const [internalValue, setInternalValue] = React.useState(defaultValue ?? "");
  const currentValue = value ?? internalValue;

  const handleChange = React.useCallback(
    (e: React.ChangeEvent<HTMLSelectElement>) => {
      const v = e.target.value;
      setInternalValue(v);
      onChange?.(v);
    },
    [onChange],
  );

  return (
    <div className={cn("relative inline-flex items-center", className)}>
      <select
        id={id}
        value={currentValue}
        onChange={handleChange}
        disabled={disabled}
        aria-label={ariaLabel}
        className={cn(
          "w-full appearance-none cursor-pointer",
          "border",
          "text-[var(--text-primary,#1d1d1f)]",
          "transition-all duration-150 outline-none select-none",
          "pr-8 font-medium tracking-[-0.01em]",
          "focus:ring-[3px] focus:ring-[#007AFF]/15 focus:border-[#007AFF]/30",
          "disabled:opacity-40 disabled:pointer-events-none",
          sizeClasses[size],
        )}
        style={{
          background: "var(--bg-surface-2)",
          borderColor: "var(--border-subtle)",
        }}
      >
        {placeholder && (
          <option value="" disabled>
            {placeholder}
          </option>
        )}
        {options.map((opt) => (
          <option key={opt.value} value={opt.value} disabled={opt.disabled}>
            {opt.label}
          </option>
        ))}
      </select>
      <ChevronDown
        className={cn(
          "pointer-events-none absolute text-[var(--text-tertiary,#aeaeb2)]",
          iconSize[size],
        )}
        strokeWidth={1.75}
      />
    </div>
  );
}
