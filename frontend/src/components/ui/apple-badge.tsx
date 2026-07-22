import * as React from "react";
import { cn } from "@/lib/utils";

type AppleBadgeVariant = "success" | "warning" | "error" | "danger" | "info" | "neutral" | "purple";
type ResolvedVariant = "success" | "warning" | "error" | "info" | "neutral" | "purple";

function resolveVariant(v: AppleBadgeVariant): ResolvedVariant {
  if (v === "danger") return "error";
  return v;
}

const variantStyleMap: Record<ResolvedVariant, { bg: string; text: string; dot: string }> = {
  success: { bg: "rgba(48,209,88,0.09)", text: "#1d8348", dot: "#30d158" },
  warning: { bg: "rgba(255,159,10,0.09)", text: "#c77a00", dot: "#ff9f0a" },
  error: { bg: "rgba(255,69,58,0.09)", text: "#cc3330", dot: "#ff453a" },
  info: { bg: "rgba(0,113,227,0.07)", text: "#0071e3", dot: "#0071e3" },
  neutral: { bg: "rgba(0,0,0,0.04)", text: "var(--text-secondary)", dot: "var(--text-tertiary)" },
  purple: { bg: "rgba(191,90,242,0.08)", text: "#8944ab", dot: "#bf5af2" },
};

export interface AppleBadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  variant?: AppleBadgeVariant;
  dot?: boolean;
  children: React.ReactNode;
}

export function AppleBadge({
  className,
  variant = "neutral",
  dot = true,
  children,
  ...props
}: AppleBadgeProps) {
  const style = variantStyleMap[resolveVariant(variant)];

  return (
    <span
      className={cn(
        "inline-flex items-center gap-[5px] px-[9px] py-[2px] rounded-full text-[11px] font-medium leading-normal whitespace-nowrap select-none",
        className,
      )}
      style={{ backgroundColor: style.bg, color: style.text }}
      {...props}
    >
      {dot && (
        <span className="size-[5px] rounded-full shrink-0" style={{ backgroundColor: style.dot }} />
      )}
      {children}
    </span>
  );
}
