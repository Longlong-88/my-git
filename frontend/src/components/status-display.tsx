import * as React from "react";
import { useTranslation } from "react-i18next";
import { GlassCard } from "@/components/ui/glass-card";
import { GlassButton } from "@/components/ui/glass-button";
import { cn } from "@/lib/utils";
import { Inbox, AlertTriangle, Info, Loader2 } from "lucide-react";

type StatusVariant = "empty" | "error" | "loading" | "info";

interface StatusDisplayProps {
  variant?: StatusVariant;
  icon?: React.ReactNode;
  title?: string;
  description?: string;
  actionLabel?: string;
  onAction?: () => void;
  className?: string;
}

const variantStyles: Record<StatusVariant, {
  icon: React.ReactNode;
  iconBg: string;
  borderClass: string;
}> = {
  empty: {
    icon: <Inbox className="size-8 text-muted-foreground" />,
    iconBg: "bg-muted/50",
    borderClass: "",
  },
  error: {
    icon: <AlertTriangle className="size-8 text-destructive" />,
    iconBg: "bg-destructive/10",
    borderClass: "border-destructive/30",
  },
  loading: {
    icon: <Loader2 className="size-8 text-[var(--brand-accent)] animate-spin" />,
    iconBg: "bg-[var(--brand-accent)]/10",
    borderClass: "",
  },
  info: {
    icon: <Info className="size-8 text-[var(--brand-accent)]" />,
    iconBg: "bg-[var(--brand-accent)]/10",
    borderClass: "",
  },
};

export function StatusDisplay({
  variant = "info",
  icon,
  title,
  description,
  actionLabel,
  onAction,
  className,
}: StatusDisplayProps) {
  const { t } = useTranslation();
  const cfg = variantStyles[variant];

  const titleLookup: Record<StatusVariant, string> = {
    empty: "status.emptyTitle",
    error: "status.errorTitle",
    loading: "status.loadingTitle",
    info: "status.infoTitle",
  };
  const descLookup: Record<StatusVariant, string> = {
    empty: "status.emptyDescription",
    error: "status.errorDescription",
    loading: "status.loadingDescription",
    info: "",
  };

  return (
    <GlassCard
      className={cn(
        "flex flex-col items-center justify-center py-16 text-center",
        cfg.borderClass,
        className,
      )}
    >
      <div className={cn("size-16 flex items-center justify-center rounded-full mb-4", cfg.iconBg)}>
        {icon || cfg.icon}
      </div>
      <h3 className="text-lg font-medium mb-1">{title || t(titleLookup[variant])}</h3>
      <p className="text-sm text-muted-foreground max-w-md mb-6">
        {description || (descLookup[variant] ? t(descLookup[variant]) : "")}
      </p>
      {(actionLabel || (variant === "error" && onAction)) && onAction && (
        <GlassButton onClick={onAction} glassVariant="filled">
          {actionLabel || t("common.retry")}
        </GlassButton>
      )}
    </GlassCard>
  );
}
