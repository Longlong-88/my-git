import { type ComponentType } from "react";
import { cn } from "@/lib/utils";
import { TrendingUp, TrendingDown } from "lucide-react";

/**
 * KPI Stat Card — 核心 KPI 卡片 v2.0
 *
 * 视觉规格（严格遵循 redesign-plan）：
 * - 背景: var(--bg-surface), 圆角 16px, 边框 subtle
 * - 图标: 40x40px 圆角方形, 左上角
 *   - 图标底色: accent-color * 15% opacity
 *   - 图标颜色: accent-color 本身
 * - 主数字: 28-32px, bold, tabular-nums, white
 * - 标签: 13px, tertiary 色
 * - 趋势箭头: 右上角或数字下方, 绿色↑/红色↓, 12px
 */

interface KpiStatCardProps {
  title: string;
  value: string;
  subtitle?: string;
  icon: ComponentType<{ className?: string }>;
  color: string;
  trend?: { direction: "up" | "down"; label: string };
  testId?: string;
  className?: string;
}

export function KpiStatCard({
  title,
  value,
  subtitle,
  icon: Icon,
  color,
  trend,
  testId,
  className,
}: KpiStatCardProps) {
  return (
    <div
      className={cn("rounded-[16px] p-5 flex flex-col gap-3", className)}
      style={{
        background: "var(--bg-surface)",
        border: "1px solid var(--border-subtle)",
      }}
      data-testid={testId}
    >
      {/* 图标 + 标题 */}
      <div className="flex items-center justify-between">
        <span className="text-[13px] font-medium" style={{ color: "var(--text-tertiary)" }}>
          {title}
        </span>
        <div
          className="size-10 rounded-xl flex items-center justify-center"
          style={{ background: `${color}26`, color }}
        >
          <Icon className="size-5" />
        </div>
      </div>

      {/* 主数值 */}
      <div
        className="text-[28px] font-bold tabular-nums tracking-[-0.02em]"
        style={{ color: "var(--text-primary)", fontVariantNumeric: "tabular-nums" }}
      >
        {value}
      </div>

      {/* 底部趋势 + 副标题 */}
      <div className="flex items-center gap-2">
        {trend && (
          <span
            className={cn(
              "flex items-center gap-1 text-[12px] font-medium",
              trend.direction === "up" ? "text-[var(--accent-green)]" : "text-[var(--accent-red)]",
            )}
          >
            {trend.direction === "up" ? (
              <TrendingUp className="size-3" strokeWidth={2} />
            ) : (
              <TrendingDown className="size-3" strokeWidth={2} />
            )}
            {trend.label}
          </span>
        )}
        {subtitle && (
          <span className="text-[12px]" style={{ color: "var(--text-tertiary)" }}>
            {subtitle}
          </span>
        )}
      </div>
    </div>
  );
}
