import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  PieChart,
  Pie,
  Cell,
  Tooltip,
  ResponsiveContainer,
} from "recharts";
import { AppleSkeleton } from "@/components/ui/apple-skeleton";
import { StatusDisplay } from "@/components/status-display";
import { EmptyState } from "@/components/empty-state";
import { formatCurrency } from "@/lib/format";
import { useChartColors } from "@/lib/chart-colors";
import { BarChart3, PieChartIcon } from "lucide-react";
import type { ModelDistributionItem } from "@/types/api";

interface ModelDistributionChartProps {
  data?: ModelDistributionItem[];
  loading?: boolean;
  error?: Error | null;
  onRetry?: () => void;
}

type ViewMode = "cost" | "count";

const MAX_NAME_LENGTH = 14;
const MIN_SHARE_PCT = 3; // 占比 < 3% 归入"其他"

function truncateName(name: string): string {
  if (name.length <= MAX_NAME_LENGTH) return name;
  return name.slice(0, MAX_NAME_LENGTH - 1) + "…";
}

interface ChartEntry {
  name: string;
  value: number;
  originalModel: string;
  isOther: boolean;
}

function groupData(data: ModelDistributionItem[], mode: ViewMode): ChartEntry[] {
  const total = data.reduce((s, d) => s + (mode === "cost" ? d.total_cost : d.count), 0);
  if (total === 0) return [];

  const entries: ChartEntry[] = data.map((d) => ({
    name: truncateName(d.model),
    value: mode === "cost" ? d.total_cost : d.count,
    originalModel: d.model,
    isOther: false,
  }));

  // 按 value 降序排列
  entries.sort((a, b) => b.value - a.value);

  const others = entries.filter((e) => (e.value / total) * 100 < MIN_SHARE_PCT);
  const main = entries.filter((e) => (e.value / total) * 100 >= MIN_SHARE_PCT);

  if (others.length <= 1) return entries; // 只有 1 个小的不合并

  const otherValue = others.reduce((s, e) => s + e.value, 0);
  const otherEntry: ChartEntry = {
    name: `其他 (${others.length})`,
    value: otherValue,
    originalModel: others.map((o) => o.originalModel).join(", "),
    isOther: true,
  };
  return [...main, otherEntry];
}

export function ModelDistributionChart({
  data,
  loading,
  error,
  onRetry,
}: ModelDistributionChartProps) {
  const { t } = useTranslation();
  const COLORS = useChartColors();
  const [viewMode, setViewMode] = useState<ViewMode>("cost");

  const chartData = useMemo(() => {
    if (!data?.length) return [];
    return groupData(data, viewMode);
  }, [data, viewMode]);

  if (loading) return <AppleSkeleton variant="chart" />;
  if (error)
    return (
      <StatusDisplay
        variant="error"
        title={t("common.networkError")}
        description={error.message}
        onAction={onRetry}
      />
    );
  if (!data?.length)
    return <EmptyState title={t("common.noData")} description="" />;

  const totalModels = data.length;

  return (
    <div className="rounded-[16px] p-5 flex flex-col gap-2" style={{ background: "var(--bg-surface)", border: "1px solid var(--border-subtle)" }}>
      {/* 标题行 + 视图切换 */}
      <div className="flex items-center justify-between">
        <h3 className="text-title2" style={{ color: "var(--text-primary)" }}>
          {t("dashboard.modelDistribution")}
        </h3>
        <div className="flex rounded-lg overflow-hidden border" style={{ borderColor: "var(--border-subtle)" }}>
          <button
            onClick={() => setViewMode("cost")}
            className="flex items-center gap-1 px-2 py-1 text-[11px] transition-colors"
            style={{
              background: viewMode === "cost" ? "var(--bg-surface-2)" : "transparent",
              color: viewMode === "cost" ? "var(--text-primary)" : "var(--text-tertiary)",
            }}
          >
            <BarChart3 className="size-3" />
            ¥
          </button>
          <button
            onClick={() => setViewMode("count")}
            className="flex items-center gap-1 px-2 py-1 text-[11px] transition-colors"
            style={{
              background: viewMode === "count" ? "var(--bg-surface-2)" : "transparent",
              color: viewMode === "count" ? "var(--text-primary)" : "var(--text-tertiary)",
            }}
          >
            <PieChartIcon className="size-3" />
            #
          </button>
        </div>
      </div>

      <div className="flex items-center gap-2">
        <ResponsiveContainer width="60%" height={240}>
          <PieChart>
            <Pie
              data={chartData}
              cx="50%"
              cy="50%"
              innerRadius={46}
              outerRadius={82}
              paddingAngle={2}
              dataKey="value"
              nameKey="name"
            >
              {chartData.map((_, index) => (
                <Cell
                  key={index}
                  fill={COLORS[index % COLORS.length]}
                  stroke="transparent"
                />
              ))}
            </Pie>
            {/* 中心文字 */}
            <text
              x="50%"
              y="50%"
              textAnchor="middle"
              dominantBaseline="central"
            >
              <tspan
                x="50%"
                dy="-0.4em"
                style={{ fontSize: 20, fontWeight: 600, fill: "var(--text-primary)" }}
              >
                {totalModels}
              </tspan>
              <tspan
                x="50%"
                dy="1.5em"
                style={{ fontSize: 10, fill: "var(--text-tertiary)" }}
              >
                {t("dashboard.modelsUnit")}
              </tspan>
            </text>
            <Tooltip
              contentStyle={{
                background: "#3A3A3C",
                border: "1px solid rgba(255,255,255,0.1)",
                borderRadius: 8,
                fontSize: 12,
                padding: "6px 10px",
                color: "#FFFFFF",
              }}
              formatter={((value: unknown) => [
                viewMode === "cost"
                  ? formatCurrency(Number(value) || 0)
                  : Number(value).toLocaleString(),
                viewMode === "cost" ? t("dashboard.costUnit") : t("dashboard.sessionsUnit"),
              ]) as never}
              labelFormatter={((label: unknown, payload: unknown) => {
                const entry = (payload as Array<{ payload: ChartEntry }>)?.[0]?.payload;
                if (entry?.isOther && entry.originalModel) {
                  return `${String(label)}: ${entry.originalModel}`;
                }
                return String(label ?? "");
              }) as never}
            />
          </PieChart>
        </ResponsiveContainer>

        {/* 图例放右侧垂直排列 */}
        <div className="flex-1 flex flex-col gap-1.5 min-w-0">
          {chartData.map((d, i) => (
            <div key={i} className="flex items-center gap-2 text-[11px]" title={d.isOther ? d.originalModel : d.originalModel}>
              <span
                className="size-2 rounded-full shrink-0"
                style={{ background: COLORS[i % COLORS.length] }}
              />
              <span className="truncate" style={{ color: "var(--text-secondary)" }}>
                {d.name}
              </span>
              <span className="ml-auto tabular-nums shrink-0" style={{ color: "var(--text-primary)" }}>
                {viewMode === "cost"
                  ? formatCurrency(d.value)
                  : d.value.toLocaleString()}
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
