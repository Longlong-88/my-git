import { useTranslation } from "react-i18next";
import {
  PieChart,
  Pie,
  Cell,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from "recharts";
import { GlassCard } from "@/components/ui/glass-card";
import { GlassSkeleton } from "@/components/ui/glass-skeleton";
import { ErrorState } from "@/components/error-state";
import { EmptyState } from "@/components/empty-state";
import { formatCurrency } from "@/lib/format";
import type { ModelDistributionItem } from "@/types/api";

const COLORS = [
  "var(--brand-accent)",
  "#5856d6",
  "#ff9500",
  "#34c759",
  "#ff3b30",
  "#007aff",
  "#af52de",
  "#ff2d55",
  "#00c7be",
  "#ffcc00",
];

interface ModelDistributionChartProps {
  data?: ModelDistributionItem[];
  loading?: boolean;
  error?: Error | null;
  onRetry?: () => void;
}

/** 模型名最大显示字数，超出截断 */
const MAX_NAME_LENGTH = 14;

function truncateName(name: string): string {
  if (name.length <= MAX_NAME_LENGTH) return name;
  return name.slice(0, MAX_NAME_LENGTH - 1) + "…";
}

export function ModelDistributionChart({
  data,
  loading,
  error,
  onRetry,
}: ModelDistributionChartProps) {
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

  const totalModels = data.length;

  return (
    <GlassCard className="flex flex-col gap-2">
      <h3 className="text-sm font-medium text-muted-foreground shrink-0">
        {t("dashboard.modelDistribution")}
      </h3>
      <ResponsiveContainer width="100%" height={280}>
        <PieChart>
          <Pie
            data={data}
            cx="50%"
            cy="45%"
            innerRadius={50}
            outerRadius={88}
            paddingAngle={2}
            dataKey="total_cost"
            nameKey="model"
          >
            {data.map((_, index) => (
              <Cell
                key={index}
                fill={COLORS[index % COLORS.length]}
                stroke="transparent"
              />
            ))}
          </Pie>
          {/* 中心文字 — 模型总数 */}
          <text
            x="50%"
            y="45%"
            textAnchor="middle"
            dominantBaseline="central"
          >
            <tspan
              x="50%"
              dy="-0.4em"
              style={{ fontSize: 22, fontWeight: 600, fill: "var(--foreground)" }}
            >
              {totalModels}
            </tspan>
            <tspan
              x="50%"
              dy="1.5em"
              style={{ fontSize: 11, fill: "hsl(var(--muted-foreground))" }}
            >
              {t("dashboard.modelsUnit")}
            </tspan>
          </text>
          <Tooltip
            contentStyle={{
              background: "var(--glass-bg)",
              backdropFilter: "var(--glass-blur)",
              border: "1px solid var(--glass-border)",
              borderRadius: 12,
              fontSize: 12,
            }}
            formatter={((value: unknown) => [
              formatCurrency(Number(value) || 0),
              t("dashboard.costUnit"),
            ]) as never}
          />
          <Legend
            verticalAlign="bottom"
            align="center"
            layout="horizontal"
            iconType="circle"
            iconSize={8}
            wrapperStyle={{
              fontSize: 11,
              paddingTop: 8,
            }}
            formatter={(value: string) => (
              <span
                style={{
                  fontSize: 11,
                  color: "hsl(var(--muted-foreground))",
                  lineHeight: "20px",
                }}
                title={value}
              >
                {truncateName(value)}
              </span>
            )}
          />
        </PieChart>
      </ResponsiveContainer>
    </GlassCard>
  );
}
