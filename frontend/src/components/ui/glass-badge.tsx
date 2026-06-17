import * as React from "react";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

type GlassBadgeVariant = "success" | "warning" | "danger" | "info" | "neutral";

const variantColorMap: Record<GlassBadgeVariant, string> = {
  success: "bg-[var(--color-success)]/15 text-[var(--color-success)] border-[var(--color-success)]/30",
  warning: "bg-[var(--color-warning)]/15 text-[var(--color-warning)] border-[var(--color-warning)]/30",
  danger: "bg-[var(--color-danger)]/15 text-[var(--color-danger)] border-[var(--color-danger)]/30",
  info: "bg-[var(--color-info)]/15 text-[var(--color-info)] border-[var(--color-info)]/30",
  neutral: "bg-muted text-muted-foreground border-border",
};

interface GlassBadgeProps
  extends Omit<React.ComponentProps<typeof Badge>, "variant"> {
  variant?: GlassBadgeVariant;
  children: React.ReactNode;
}

export function GlassBadge({
  className,
  variant = "neutral",
  children,
  ...props
}: GlassBadgeProps) {
  return (
    <Badge
      className={cn(
        "backdrop-blur-sm border font-medium",
        variantColorMap[variant],
        className,
      )}
      {...props}
    >
      {children}
    </Badge>
  );
}
