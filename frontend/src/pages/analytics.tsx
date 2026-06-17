import { useState } from "react";
import { useTranslation } from "react-i18next";
import {
  useAttribution,
  usePeriodComparison,
  useForecast,
  useForecastBacktest,
  useAnomalies,
  useAnomaliesSummary,
} from "@/hooks/use-analytics";
import { PageHeader } from "@/components/page-header";
import { PageMeta } from "@/components/page-meta";
import { GlassCard } from "@/components/ui/glass-card";
import { GlassInput } from "@/components/ui/glass-input";
import { GlassBadge } from "@/components/ui/glass-badge";
import { GlassTabs } from "@/components/ui/glass-tabs";
import { GlassSkeleton } from "@/components/ui/glass-skeleton";
import { StatusDisplay } from "@/components/status-display";
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from "@/components/ui/table";
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from "@/components/ui/select";
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, LineChart, Line, Cell,
} from "recharts";
import { formatCurrency, formatPercentage } from "@/lib/format";
import { DATE_RANGES } from "@/lib/date-constants";
import type { AnomalyResult, AttributionItem, PeriodComparison } from "@/types/api";

const DIMENSIONS = ["model_project", "tool", "time_of_day", "day_of_week", "duration", "weekly"];

const FORECAST_METHODS = ["sma", "ema", "double_ema", "linear", "ensemble"];
const ANOMALY_METHODS = ["zscore", "iqr", "moving_avg", "ensemble"];

const BAR_COLORS = ["var(--brand-accent)", "#34c759", "#ff9500", "#5856d6", "#ff3b30", "#007aff"];

export default function AnalyticsPage() {
  const { t } = useTranslation();

  // Attribution state
  const [dimension, setDimension] = useState("model_project");
  const attr = useAttribution(dimension);

  // Period comparison state
  const [period, setPeriod] = useState("month");
  const [metric, setMetric] = useState("cost");
  const [groupBy, setGroupBy] = useState("project");
  const comp = usePeriodComparison(period, metric, groupBy);

  // Forecast state
  const [fcDays, setFcDays] = useState(DATE_RANGES.forecast);
  const [fcMethod, setFcMethod] = useState("ensemble");
  const forecast = useForecast(fcDays, fcMethod);
  const backtest = useForecastBacktest(fcMethod);

  // Anomalies state
  const [anomMethod, setAnomMethod] = useState("ensemble");
  const [anomThreshold, setAnomThreshold] = useState(2);
  const [anomWindow, setAnomWindow] = useState(DATE_RANGES.anomalyWindow);
  const anom = useAnomalies(anomMethod, anomThreshold, anomWindow);
  const anomSummary = useAnomaliesSummary(anomMethod, anomThreshold, anomWindow);

  return (
    <div className="space-y-6">
      <PageMeta titleKey="pageTitle.analytics" />
      <PageHeader title={t("nav.analytics")} />

      <GlassTabs
        defaultValue="attribution"
        tabs={[
          {
            value: "attribution", label: t("analytics.tabs.attribution"),
            content: (
              <div className="space-y-4">
                <div className="flex items-center gap-3">
                  <label className="text-sm text-muted-foreground">{t("analytics.dimensionLabel")}:</label>
                  <Select value={dimension} onValueChange={(v) => setDimension(v ?? "model_project")}>
                    <SelectTrigger className="w-32"><SelectValue /></SelectTrigger>
                    <SelectContent>
                      {DIMENSIONS.map((d) => <SelectItem key={d} value={d}>{t(`analytics.dimensions.${d}` as any)}</SelectItem>)}
                    </SelectContent>
                  </Select>
                </div>
                {attr.isLoading ? <GlassSkeleton variant="chart" /> :
                 attr.error ? <StatusDisplay variant="error" description={attr.error.message} onAction={() => attr.refetch()} /> :
                 !Array.isArray(attr.data) || attr.data.length === 0 ? <StatusDisplay variant="empty" title={t("analytics.noAttributionData")} /> :
                 <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                   <GlassCard className="p-4">
                     <ResponsiveContainer width="100%" height={300}>
                       <BarChart data={attr.data} layout="vertical" margin={{ left: 20 }}>
                         <CartesianGrid strokeDasharray="3 3" stroke="var(--glass-border)" horizontal={false} />
                         <XAxis type="number" tick={{ fontSize: 11 }} tickLine={false} axisLine={false}
                           tickFormatter={(v: number) => `¥${v.toFixed(0)}`} />
                         <YAxis type="category" dataKey="dimension_key" tick={{ fontSize: 11 }} tickLine={false} axisLine={false} width={80} />
                         <Tooltip contentStyle={{ background: "var(--glass-bg)", backdropFilter: "var(--glass-blur)", border: "1px solid var(--glass-border)", borderRadius: 12, fontSize: 12 }}
                           formatter={((value: unknown) => [formatCurrency(Number(value) || 0), t("analytics.cost")]) as never} />
                         <Bar dataKey="total_cost_rmb" radius={[0, 4, 4, 0]}>
                           {attr.data.map((_: unknown, i: number) => <Cell key={i} fill={BAR_COLORS[i % BAR_COLORS.length]} />)}
                         </Bar>
                       </BarChart>
                     </ResponsiveContainer>
                   </GlassCard>
                   <GlassCard className="overflow-hidden max-h-80 overflow-y-auto">
                     <Table>
                       <TableHeader><TableRow><TableHead>{t("analytics.dimension")}</TableHead><TableHead>{t("analytics.sessionCount")}</TableHead><TableHead>{t("analytics.cost")}</TableHead><TableHead>{t("analytics.pctOfTotal")}</TableHead></TableRow></TableHeader>
                       <TableBody>
                         {attr.data.map((a: AttributionItem) => (
                           <TableRow key={a.dimension_key}>
                             <TableCell>{a.dimension_key}</TableCell>
                             <TableCell>{a.session_count ?? "-"}</TableCell>
                             <TableCell>{formatCurrency(a.total_cost_rmb)}</TableCell>
                             <TableCell>{formatPercentage(a.pct_of_total)}</TableCell>
                           </TableRow>
                         ))}
                       </TableBody>
                     </Table>
                   </GlassCard>
                 </div>}
              </div>
            ),
          },
          {
            value: "comparison", label: t("analytics.tabs.comparison"),
            content: (
              <div className="space-y-4">
                <div className="flex items-center gap-3 flex-wrap">
                  <FilterSelect label={t("analytics.period")} value={period} onChange={setPeriod} options={[
                    { value: "week", label: t("analytics.periods.week") }, { value: "month", label: t("analytics.periods.month") },
                  ]} />
                  <FilterSelect label={t("analytics.metric")} value={metric} onChange={setMetric} options={[
                    { value: "cost", label: t("analytics.cost") }, { value: "sessions", label: t("analytics.sessionCount") }, { value: "tokens", label: t("analytics.tokens") },
                  ]} />
                  <FilterSelect label={t("analytics.groupBy")} value={groupBy} onChange={setGroupBy} options={[
                    { value: "project", label: t("analytics.groupByValues.project") }, { value: "model", label: t("analytics.groupByValues.model") },
                  ]} />
                </div>
                {comp.isLoading ? <GlassSkeleton variant="text" lines={5} /> :
                 comp.error ? <StatusDisplay variant="error" description={comp.error.message} onAction={() => comp.refetch()} /> :
                 !Array.isArray(comp.data) || comp.data.length === 0 ? <StatusDisplay variant="empty" title={t("analytics.noComparisonData")} /> :
                 <GlassCard className="overflow-hidden">
                   <Table>
                     <TableHeader>
                       <TableRow>
                         <TableHead>{groupBy}</TableHead>
                         <TableHead>{t("analytics.comparisonTable.currentPeriod")}</TableHead>
                         <TableHead>{t("analytics.comparisonTable.previousPeriod")}</TableHead>
                         <TableHead>{t("analytics.comparisonTable.change")}</TableHead>
                         <TableHead>{t("analytics.comparisonTable.changePct")}</TableHead>
                         <TableHead>{t("analytics.comparisonTable.direction")}</TableHead>
                       </TableRow>
                     </TableHeader>
                     <TableBody>
                       {comp.data.map((c: PeriodComparison) => (
                         <TableRow key={c.group_key}>
                           <TableCell>{c.group_key}</TableCell>
                           <TableCell>{c.current_period_value.toFixed(2)}</TableCell>
                           <TableCell>{c.previous_period_value.toFixed(2)}</TableCell>
                           <TableCell>{c.absolute_change.toFixed(2)}</TableCell>
                           <TableCell>
                             {c.percentage_change != null ? (
                               <GlassBadge variant={c.percentage_change > 0 ? "danger" : "success"}>
                                 {c.percentage_change > 0 ? "+" : ""}{c.percentage_change.toFixed(1)}%
                               </GlassBadge>
                             ) : (
                               <span className="text-xs text-muted-foreground">—</span>
                             )}
                           </TableCell>
                           <TableCell>{c.direction}</TableCell>
                         </TableRow>
                       ))}
                     </TableBody>
                   </Table>
                 </GlassCard>}
              </div>
            ),
          },
          {
            value: "forecast", label: t("analytics.tabs.forecast"),
            content: (
              <div className="space-y-4">
                <div className="flex items-center gap-3 flex-wrap">
                  <div className="flex flex-col gap-1">
                    <label className="text-xs text-muted-foreground">{t("analytics.forecast.forecastDays")}</label>
                    <GlassInput type="number" value={String(fcDays)} onChange={(e) => setFcDays(Number(e.target.value) || 30)} className="w-24" />
                  </div>
                  <FilterSelect label={t("analytics.forecast.method")} value={fcMethod} onChange={setFcMethod} options={
                    FORECAST_METHODS.map((m) => ({ value: m, label: m }))
                  } />
                </div>
                {forecast.isLoading ? <GlassSkeleton variant="chart" /> :
                 forecast.error ? <StatusDisplay variant="error" description={forecast.error.message} onAction={() => forecast.refetch()} /> :
                 !forecast.data?.predictions?.length ? <StatusDisplay variant="empty" title={t("analytics.noForecastData")} /> :
                 <>
                   <GlassCard className="p-4">
                     <ResponsiveContainer width="100%" height={280}>
                       <LineChart data={forecast.data.predictions}>
                         <CartesianGrid strokeDasharray="3 3" stroke="var(--glass-border)" vertical={false} />
                         <XAxis dataKey="date" tick={{ fontSize: 11 }} tickLine={false} axisLine={false} />
                         <YAxis tick={{ fontSize: 11 }} tickLine={false} axisLine={false} tickFormatter={(v: number) => `¥${v.toFixed(0)}`} width={50} />
                         <Tooltip contentStyle={{ background: "var(--glass-bg)", backdropFilter: "var(--glass-blur)", border: "1px solid var(--glass-border)", borderRadius: 12, fontSize: 12 }}
                           formatter={((value: unknown) => [formatCurrency(Number(value) || 0), t("analytics.forecast.predictedCost")]) as any} />
                         <Line type="monotone" dataKey="predicted_cost" stroke="var(--brand-accent)" strokeWidth={2} dot={false} />
                         <Line type="monotone" dataKey="ci_lower" stroke="var(--glass-border)" strokeWidth={1} strokeDasharray="4" dot={false} />
                         <Line type="monotone" dataKey="ci_upper" stroke="var(--glass-border)" strokeWidth={1} strokeDasharray="4" dot={false} />
                       </LineChart>
                     </ResponsiveContainer>
                   </GlassCard>
                   {backtest.data && (
                     <GlassCard className="p-4">
                       <span className="text-sm text-muted-foreground">{t("analytics.forecast.backtestResult")}: {JSON.stringify(backtest.data)}</span>
                     </GlassCard>
                   )}
                 </>}
              </div>
            ),
          },
          {
            value: "anomalies", label: t("analytics.tabs.anomalies"),
            content: (
              <div className="space-y-4">
                <div className="flex items-center gap-3 flex-wrap">
                  <FilterSelect label={t("analytics.anomaly.method")} value={anomMethod} onChange={setAnomMethod} options={
                    ANOMALY_METHODS.map((m) => ({ value: m, label: m }))
                  } />
                  <div className="flex flex-col gap-1">
                    <label className="text-xs text-muted-foreground">{t("analytics.anomaly.threshold")}</label>
                    <GlassInput type="number" value={String(anomThreshold)} onChange={(e) => setAnomThreshold(Number(e.target.value) || 2)} className="w-20" step={0.5} />
                  </div>
                  <div className="flex flex-col gap-1">
                    <label className="text-xs text-muted-foreground">{t("analytics.anomaly.windowDays")}</label>
                    <GlassInput type="number" value={String(anomWindow)} onChange={(e) => setAnomWindow(Number(e.target.value) || 30)} className="w-20" />
                  </div>
                </div>

                {/* Summary */}
                {anomSummary.isLoading ? <GlassSkeleton variant="card" /> :
                 anomSummary.error ? null :
                 anomSummary.data ? (
                   <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
                     {(["severe", "moderate", "minor", "total"] as const).map((level) => (
                       <GlassCard key={level} className="p-3 text-center">
                         <span className="text-xs text-muted-foreground block">{t(`analytics.anomaly.severityLevels.${level}`)}</span>
                         <span className="text-lg font-semibold">
                           {String(level === "total"
                             ? anomSummary.data.total_anomalies
                             : (anomSummary.data.by_severity[level] ?? 0))}
                         </span>
                       </GlassCard>
                     ))}
                   </div>
                 ) : null}

                {/* 异常表格 */}
                {anom.isLoading ? <GlassSkeleton variant="text" lines={5} /> :
                 anom.error ? <StatusDisplay variant="error" description={anom.error.message} onAction={() => anom.refetch()} /> :
                 !Array.isArray(anom.data) || anom.data.length === 0 ? <StatusDisplay variant="empty" title={t("analytics.noAnomalies")} /> :
                 <GlassCard className="overflow-hidden">
                   <Table>
                     <TableHeader>
                       <TableRow>
                         <TableHead>{t("analytics.anomaly.sessionId")}</TableHead>
                         <TableHead>{t("analytics.anomaly.metric")}</TableHead>
                         <TableHead>{t("analytics.anomaly.value")}</TableHead>
                         <TableHead>{t("analytics.anomaly.score")}</TableHead>
                         <TableHead>{t("analytics.anomaly.method")}</TableHead>
                         <TableHead>{t("analytics.anomaly.severity")}</TableHead>
                         <TableHead>{t("analytics.anomaly.cost")}</TableHead>
                       </TableRow>
                     </TableHeader>
                     <TableBody>
                       {(anom.data as AnomalyResult[]).map((a) => (
                         <TableRow key={a.session_id}>
                           <TableCell className="font-mono text-xs max-w-24 truncate">{a.session_id.slice(0, 12)}...</TableCell>
                           <TableCell>{a.metric ?? "-"}</TableCell>
                           <TableCell>{a.value.toFixed(2)}</TableCell>
                           <TableCell>{a.score.toFixed(2)}</TableCell>
                           <TableCell>{a.method ?? "-"}</TableCell>
                           <TableCell>
                             <GlassBadge variant={a.severity === "severe" ? "danger" : a.severity === "moderate" ? "warning" : "info"}>
                               {a.severity ?? "-"}
                             </GlassBadge>
                           </TableCell>
                           <TableCell>{formatCurrency(a.cost_rmb)}</TableCell>
                         </TableRow>
                       ))}
                     </TableBody>
                   </Table>
                 </GlassCard>}
              </div>
            ),
          },
        ]}
      />
    </div>
  );
}

function FilterSelect({
  label, value, onChange, options,
}: {
  label: string; value: string; onChange: (v: string) => void; options: { value: string; label: string }[];
}) {
  return (
    <div className="flex flex-col gap-1">
      <label className="text-xs text-muted-foreground">{label}</label>
      <Select value={value} onValueChange={(v) => onChange(v ?? value)}>
        <SelectTrigger className="w-28"><SelectValue /></SelectTrigger>
        <SelectContent>
          {options.map((o) => <SelectItem key={o.value} value={o.value}>{o.label}</SelectItem>)}
        </SelectContent>
      </Select>
    </div>
  );
}
