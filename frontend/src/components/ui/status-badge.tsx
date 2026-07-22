import { useTranslation } from "react-i18next";
import { AppleBadge } from "@/components/ui/apple-badge";

/**
 * StatusBadge — 会话/任务状态标识组件
 *
 * 手册 1.4 规范：
 * - completed → success variant（绿色）
 * - running / active → info variant + 脉冲圆点动画
 * - failed / error → error variant（红色）
 * - cancelled → neutral variant（灰色）
 * - pending → warning variant（橙色）
 *
 * 可直接替代各页面中重复的状态标记逻辑。
 */
export type StatusType = "completed" | "running" | "active" | "failed" | "error" | "cancelled" | "pending";

/** 状态到 Badge variant 的映射 */
const STATUS_VARIANT_MAP: Record<StatusType, "success" | "warning" | "error" | "info" | "neutral"> = {
  completed: "success",
  running: "info",
  active: "info",
  failed: "error",
  error: "error",
  cancelled: "neutral",
  pending: "warning",
};

/** 状态中文标签映射 */
const STATUS_LABEL_ZH: Record<StatusType, string> = {
  completed: "已完成",
  running: "运行中",
  active: "运行中",
  failed: "失败",
  error: "失败",
  cancelled: "已取消",
  pending: "等待中",
};

/** 状态英文标签映射 */
const STATUS_LABEL_EN: Record<StatusType, string> = {
  completed: "Completed",
  running: "Running",
  active: "Running",
  failed: "Failed",
  error: "Failed",
  cancelled: "Cancelled",
  pending: "Pending",
};

export interface StatusBadgeProps {
  status: StatusType;
  /** 自定义标签（默认使用 status 自动生成） */
  label?: string;
  /** 运行中状态是否显示脉冲动画（默认 true） */
  pulse?: boolean;
  className?: string;
}

export function StatusBadge({
  status,
  label,
  pulse = true,
  className,
}: StatusBadgeProps) {
  const { i18n } = useTranslation();
  const variant = STATUS_VARIANT_MAP[status];
  const displayLabel = label ?? getStatusLabel(status, i18n.language);

  return (
    <span className={className} style={{ display: "inline-flex", alignItems: "center" }}>
      <AppleBadge variant={variant} dot={true}>
        {displayLabel}
      </AppleBadge>
      {/* 运行中状态的脉冲圆点 */}
      {status === "running" && pulse && (
        <span
          className="ml-1 size-[5px] rounded-full shrink-0"
          style={{
            backgroundColor: "var(--color-info, #0071e3)",
            animation: "status-pulse 1.5s ease-in-out infinite",
          }}
        />
      )}
    </span>
  );
}

/** 获取状态对应的显示标签（支持 i18n 时使用） */
export function getStatusLabel(status: StatusType, locale?: string): string {
  if (locale === "en") return STATUS_LABEL_EN[status];
  return STATUS_LABEL_ZH[status];
}

export { STATUS_VARIANT_MAP, STATUS_LABEL_ZH, STATUS_LABEL_EN };
