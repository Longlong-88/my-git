import { useTranslation } from "react-i18next";
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from "recharts";
import { GlassCard } from "@/components/ui/glass-card";
import { GlassSkeleton } from "@/components/ui/glass-skeleton";
import { ErrorState } from "@/components/error-state";
import { EmptyState } from "@/components/empty-state";
import { formatCurrency } from "@/lib/format";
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

  if (loading) return <GlassSkeleton variant="chart" />;
  if (error)
    return (
      <ErrorState
        title={t("common.networkError")}
        description={error.message}
        onRetry={onRetry}
      />
    );
  if (!data?.length)
    return <EmptyState title={t("common.noData")} description="" />;

  const chartData = data.map((d) => ({
    date: d.date?.slice(5) ?? "", // MM-DD
    cost: d.total_cost ?? 0,
    sessions: d.sessions ?? 0,
  }));

  return (
    <GlassCard className="flex flex-col gap-2">
      <h3 className="text-sm font-medium text-muted-foreground">
        {t("dashboard.costTrend")}
      </h3>
      <ResponsiveContainer width="100%" height={280}>
        <AreaChart data={chartData} margin={{ top: 4, right: 4, left: 0, bottom: 0 }}>
          <defs>
            <linearGradient id="costGradient" x1="0" y1="0" x2="0" y2="1">
              <stop
                offset="5%"
                stopColor="var(--brand-accent)"
                stopOpacity={0.3}
              />
              <stop
                offset="95%"
                stopColor="var(--brand-accent)"
                stopOpacity={0.02}
              />
            </linearGradient>
          </defs>
          <CartesianGrid
            strokeDasharray="3 3"
            stroke="var(--glass-border)"
            vertical={false}
          />
          <XAxis
            dataKey="date"
            tick={{ fontSize: 11, fill: "hsl(var(--muted-foreground))" }}
            tickLine={false}
            axisLine={false}
            interval="preserveStartEnd"
          />
          <YAxis
            tick={{ fontSize: 11, fill: "hsl(var(--muted-foreground))" }}
            tickLine={false}
            axisLine={false}
            tickFormatter={(v: number) => `¥${v.toFixed(0)}`}
            width={50}
          />
          <Tooltip
            contentStyle={{
              background: "var(--glass-bg)",
              backdropFilter: "var(--glass-blur)",
              border: "1px solid var(--glass-border)",
              borderRadius: 12,
              fontSize: 12,
            }}
            // eslint-disable-next-line @typescript-eslint/no-explicit-any
            formatter={((value: any, _name: any) => {
              return [formatCurrency(Number(value) || 0), t("dashboard.costUnit")] as [string, string];
            }) as any}
            labelFormatter={((label: any) => `日期: ${label ?? ""}`) as any}
          />
          <Area
            type="monotone"
            dataKey="cost"
            stroke="var(--brand-accent)"
            strokeWidth={2}
            fill="url(#costGradient)"
            dot={false}
            activeDot={{ r: 4, fill: "var(--brand-accent)" }}
          />
        </AreaChart>
      </ResponsiveContainer>
    </GlassCard>
  );
}
