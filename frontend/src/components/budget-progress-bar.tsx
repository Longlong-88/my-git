import { memo } from "react";
import { useTranslation } from "react-i18next";
import { motion } from "framer-motion";
import { formatCurrency } from "@/lib/format";

interface BudgetProgressBarProps {
  name: string;
  projectName: string;
  spent: number;
  limit: number;
  spendPct: number;
  status: string;
}

export const BudgetProgressBar = memo(function BudgetProgressBar({
  name, projectName, spent, limit, spendPct, status,
}: BudgetProgressBarProps) {
  const { t } = useTranslation();
  const pct = Math.min(spendPct, 100);
  const barColor =
    status === "over" ? "var(--accent-red)" :
    status === "on_track" ? "var(--accent-orange)" :
    "var(--accent-green)";

  return (
    <div className="flex flex-col gap-2 p-4" style={{ background: "var(--bg-surface)", border: "1px solid var(--border-subtle)", borderRadius: 16 }}>
      <div className="flex items-center justify-between">
        <span className="text-[13px] font-semibold truncate" style={{ color: "var(--text-primary)" }}>
          {name}
        </span>
        <span className="text-[12px] tabular-nums" style={{ color: "var(--text-tertiary)" }}>
          {formatCurrency(spent)} / {formatCurrency(limit)}
        </span>
      </div>
      <span className="text-[11px] truncate" style={{ color: "var(--text-tertiary)" }}>{projectName}</span>
      <div className="h-1 rounded-full" style={{ background: "var(--bg-surface-2)" }}>
        <motion.div
          className="h-full rounded-full"
          style={{ background: barColor, width: `${pct}%` }}
          initial={{ width: 0 }}
          animate={{ width: `${pct}%` }}
          transition={{ duration: 0.6, ease: [0.25, 0.1, 0.25, 1] }}
        />
      </div>
      <div className="flex items-center gap-2">
        <span className="text-[11px] font-medium tabular-nums" style={{ color: barColor }}>{spendPct.toFixed(0)}%</span>
        <span className="text-[10px] px-1.5 py-0.5 rounded-full font-medium" style={{ background: `${barColor}1a`, color: barColor }}>
          {t(`budgets.status.${status === "over" ? "over" : status === "on_track" ? "on_track" : "under"}`)}
        </span>
      </div>
    </div>
  );
});
