import { useTranslation } from "react-i18next";
import { cn } from "@/lib/utils";
import { formatCurrency, formatPercentage } from "@/lib/format";

interface BudgetGaugeProps {
  name: string;
  projectName: string;
  spent: number;
  limit: number;
  spendPct: number;
  status: string;
  className?: string;
}

function gaugeColor(pct: number): string {
  if (pct >= 1) return "bg-[var(--color-danger)]";
  if (pct >= 0.8) return "bg-[var(--color-warning)]";
  return "bg-[var(--color-success)]";
}

export function BudgetGauge({
  name,
  projectName,
  spent,
  limit,
  spendPct,
  status,
  className,
}: BudgetGaugeProps) {
  const { t } = useTranslation();

  const statusLabels: Record<string, string> = {
    under: t("budgets.status.under"),
    on_track: t("budgets.status.on_track"),
    over: t("budgets.status.over"),
  };

  const pct = Math.min(spendPct, 1);

  return (
    <div className={cn("glass-surface p-4 space-y-3", className)}>
      <div className="flex items-center justify-between">
        <div>
          <span className="text-sm font-medium">{name}</span>
          <span className="text-xs text-muted-foreground ml-2">{projectName}</span>
        </div>
        <span
          className={cn(
            "text-xs px-2 py-0.5 rounded-full font-medium",
            status === "over"
              ? "bg-destructive/10 text-destructive"
              : status === "on_track"
                ? "bg-[var(--color-warning)]/10 text-[var(--color-warning)]"
                : "bg-[var(--color-success)]/10 text-[var(--color-success)]",
          )}
        >
          {statusLabels[status] ?? status}
        </span>
      </div>

      {/* 进度条 */}
      <div className="h-3 rounded-full bg-muted/50 overflow-hidden">
        <div
          className={cn("h-full rounded-full transition-all duration-700", gaugeColor(spendPct))}
          style={{ width: `${pct * 100}%` }}
        />
      </div>

      <div className="flex items-center justify-between text-xs text-muted-foreground">
        <span>
          {formatCurrency(spent)} / {formatCurrency(limit)}
        </span>
        <span className="font-medium">{formatPercentage(spendPct)}</span>
      </div>
    </div>
  );
}
