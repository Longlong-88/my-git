import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  ReferenceLine,
  CartesianGrid,
} from "recharts";
import { AppleSkeleton } from "@/components/ui/apple-skeleton";
import { StatusDisplay } from "@/components/status-display";
import { EmptyState } from "@/components/empty-state";
import { formatCurrency } from "@/lib/format";
import { ArrowUpDown } from "lucide-react";
import type { DailyTrendItem } from "@/types/api";

interface CostTrendChartProps {
  data?: DailyTrendItem[];
  loading?: boolean;
  error?: Error | null;
  onRetry?: () => void;
}

export function CostTrendChart({
  data,
  loading,
  error,
  onRetry,
}: CostTrendChartProps) {
  const { t } = useTranslation();
  const [reversed, setReversed] = useState(false);

  const chartData = useMemo(() => {
    if (!data?.length) return [];
    const mapped = data.map((d) => ({
      date: d.date?.slice(5) ?? "",
      cost: d.total_cost ?? 0,
      fullDate: d.date ?? "",
    }));
    return reversed ? [...mapped].reverse() : mapped;
  }, [data, reversed]);

  // 计算均线
  const avgCost = useMemo(() => {
    if (!chartData.length) return 0;
    const sum = chartData.reduce((s, d) => s + d.cost, 0);
    return sum / chartData.length;
  }, [chartData]);

  // 趋势摘要
  const trendSummary = useMemo(() => {
    if (chartData.length < 2) return null;
    const first = chartData[0].cost;
    const last = chartData[chartData.length - 1].cost;
    if (first === 0) return null;
    const pct = ((last - first) / first) * 100;
    return {
      direction: pct >= 0 ? ("up" as const) : ("down" as const),
      pct: Math.abs(pct).toFixed(1),
    };
  }, [chartData]);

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

  return (
    <div className="rounded-[16px] p-5 flex flex-col gap-3" style={{ background: "var(--bg-surface)", border: "1px solid var(--border-subtle)" }}>
      {/* 标题行 */}
      <div className="flex items-center justify-between">
        <h3 className="text-title2" style={{ color: "var(--text-primary)" }}>
          {t("dashboard.costTrend")}
        </h3>
        <div className="flex items-center gap-3 text-caption" style={{ color: "var(--text-tertiary)" }}>
          <button
            onClick={() => setReversed((v) => !v)}
            className="flex items-center gap-1 rounded-md px-2 py-1 hover:bg-white/5 transition-colors"
            title={reversed ? "切换为正序" : "切换为倒序"}
          >
            <ArrowUpDown className="size-3" />
            {reversed ? "倒序" : "正序"}
          </button>
          {trendSummary && (
            <span
              className={
                trendSummary.direction === "up"
                  ? "text-[var(--color-danger)]"
                  : "text-[var(--color-success)]"
              }
            >
              {trendSummary.direction === "up" ? "↑" : "↓"}{" "}
              {trendSummary.pct}%
            </span>
          )}
          <span>{t("dashboard.costUnit")}</span>
        </div>
      </div>

      <ResponsiveContainer width="100%" height={280}>
        <AreaChart
          data={chartData}
          margin={{ top: 8, right: 8, left: -8, bottom: 0 }}
        >
          <defs>
            <linearGradient id="costGradient" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#007AFF" stopOpacity={0.30} />
              <stop offset="50%" stopColor="#007AFF" stopOpacity={0.10} />
              <stop offset="100%" stopColor="#007AFF" stopOpacity={0.02} />
            </linearGradient>
          </defs>

          {/* 极淡的水平网格线 */}
          <CartesianGrid
            strokeDasharray="3 3"
            stroke="currentColor"
            strokeOpacity={0.04}
            vertical={false}
          />

          <XAxis
            dataKey="date"
            tick={{ fontSize: 11, fill: "#8E8E93" }}
            tickLine={false}
            axisLine={false}
            interval="preserveStartEnd"
            dy={8}
          />

          <YAxis
            domain={[0, (max: number) => max * 1.12]}
            tick={{ fontSize: 11, fill: "#8E8E93" }}
            tickLine={false}
            axisLine={false}
            tickFormatter={(v: number) => `¥${v.toFixed(0)}`}
            width={48}
            dx={-4}
          />

          <Tooltip
            contentStyle={{
              background: "#3A3A3C",
              border: "1px solid rgba(255,255,255,0.1)",
              borderRadius: 8,
              fontSize: 12,
              padding: "6px 10px",
              color: "#FFFFFF",
            }}
            formatter={((value: number) => [
              formatCurrency(value),
              t("dashboard.costUnit"),
            ]) as never}
            labelFormatter={(label) =>
              t("dashboard.dateLabel", { date: String(label) })
            }
          />

          {/* 平均值参考线 */}
          {avgCost > 0 && (
            <ReferenceLine
              y={avgCost}
              stroke="currentColor"
              strokeOpacity={0.12}
              strokeDasharray="6 3"
              strokeWidth={1}
              label={{
                value: `avg ¥${avgCost.toFixed(0)}`,
                position: "insideTopRight",
                fontSize: 10,
                fill: "#86868b",
              }}
            />
          )}

          <Area
            type="monotone"
            dataKey="cost"
            stroke="#007AFF"
            strokeWidth={2.5}
            fill="url(#costGradient)"
            dot={{
              r: 3,
              fill: "white",
              stroke: "#007AFF",
              strokeWidth: 2,
            }}
            activeDot={{
              r: 5,
              fill: "#007AFF",
              stroke: "white",
              strokeWidth: 2.5,
            }}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
