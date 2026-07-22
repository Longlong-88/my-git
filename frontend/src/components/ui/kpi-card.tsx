import { motion } from "framer-motion";
import { cn } from "@/lib/utils";
import { TrendingUp, TrendingDown } from "lucide-react";

/**
 * KpiCard — Apple HIG KPI 数据卡片
 *
 * 手册 1.3 规范：
 * - 白色背景 + 1px 细边框
 * - 顶部 2px 渐变装饰条
 * - 数字使用 SF Pro Display / Inter 等宽数字
 * - 支持趋势指示（up/down）
 * - hover 时边框加深 + 微阴影
 */
export interface KpiCardProps {
  /** 标签文字（如"本月总支出"） */
  label: string;
  /** 核心数值 */
  value: string | number;
  /** 副文本（如"较上月 +12%"） */
  subText?: string;
  /** 趋势方向 */
  trend?: "up" | "down" | null;
  /** 是否使用强调色顶部装饰条 */
  accent?: boolean;
  /** 强调色（覆盖默认蓝色） */
  accentColor?: string;
  className?: string;
}

export function KpiCard({
  label,
  value,
  subText,
  trend,
  accent: _accent = false,
  accentColor: _accentColor,
  className,
}: KpiCardProps) {
  const TrendIcon = trend === "up"
    ? TrendingUp
    : trend === "down"
      ? TrendingDown
      : null;

  const trendColor = trend === "up"
    ? "var(--color-success, #30d158)"
    : trend === "down"
      ? "var(--color-danger, #ff453a)"
      : undefined;

  return (
    <motion.div
      className={cn(
        "relative rounded-[var(--radius-md,10px)] bg-[var(--bg-surface)] border p-5",
        className,
      )}
      style={{ borderColor: "var(--border-subtle)" }}
    >
      {/* 标签 */}
      <span
        className="block text-[12px] font-medium tracking-[0.01em]"
        style={{ color: "var(--text-tertiary)" }}
      >
        {label}
      </span>

      {/* 数值 */}
      <div
        className="mt-2 text-[24px] font-bold leading-[1.1] tracking-[-0.02em] font-[var(--font-family-number,'SF_Pro_Display','Inter',-apple-system,sans-serif)]"
        style={{
          fontVariantNumeric: "tabular-nums",
          color: trendColor ?? "var(--text-primary, #1d1d1f)",
        }}
      >
        {value}
      </div>

      {/* 副文本 + 趋势图标 */}
      {(subText || TrendIcon) && (
        <div className="flex items-center gap-1 mt-1.5">
          {TrendIcon && (
            <TrendIcon
              className="size-3"
              style={{ color: trendColor }}
            />
          )}
          {subText && (
            <span
              className="text-[11px]"
              style={{ color: trendColor ?? "var(--text-tertiary, #aeaeb2)" }}
            >
              {subText}
            </span>
          )}
        </div>
      )}
    </motion.div>
  );
}
