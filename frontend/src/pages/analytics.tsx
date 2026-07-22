import { useState } from "react";
import { useTranslation } from "react-i18next";
import { motion } from "framer-motion";
import { Inbox } from "lucide-react";
import {
  useAttribution,
  usePeriodComparison,
  useForecast,
  useForecastBacktest,
  useAnomalies,
  useAnomaliesSummary,
} from "@/hooks/use-analytics";
import { PageMeta } from "@/components/page-meta";
import { AppleCard } from "@/components/ui/apple-card";
import { AppleInput } from "@/components/ui/apple-input";
import { AppleBadge } from "@/components/ui/apple-badge";
import { AppleTabs } from "@/components/ui/apple-tabs";
import { AppleSkeleton } from "@/components/ui/apple-skeleton";
import { StatusDisplay } from "@/components/status-display";
import { EmptyState } from "@/components/empty-state";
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
const ANOMALY_METHODS = ["zscore", "iqr", "moving_avg", "ensemble", "daily", "combined"];

// ── 筛选选择器 ──────────────────────────────────────────────────────────────────

function FilterSelect({
  label, value, onChange, options,
}: {
  label: string; value: string; onChange: (v: string) => void; options: { value: string; label: string }[];
}) {
  return (
    <div className="flex flex-col gap-1">
      <label className="text-caption font-medium" style={{ color: "var(--text-secondary)" }}>{label}</label>
      <Select value={value} onValueChange={(v) => onChange(v ?? value)}>
        <SelectTrigger className="min-w-[100px] w-auto"><SelectValue /></SelectTrigger>
        <SelectContent>
          {options.map((o) => <SelectItem key={o.value} value={o.value}>{o.label}</SelectItem>)}
        </SelectContent>
      </Select>
    </div>
  );
}

// ── 高级分析页面 ────────────────────────────────────────────────────────────────

export default function AnalyticsPage() {
  const { t } = useTranslation();

  const [dimension, setDimension] = useState("model_project");
  const attr = useAttribution(dimension);

  const [period, setPeriod] = useState("month");
  const [metric, setMetric] = useState("cost");
  const [groupBy, setGroupBy] = useState("project");
  const comp = usePeriodComparison(period, metric, groupBy);

  const [fcDays, setFcDays] = useState(DATE_RANGES.forecast);
  const [fcMethod, setFcMethod] = useState("ensemble");
  const forecast = useForecast(fcDays, fcMethod);
  const backtest = useForecastBacktest(fcMethod);

  const [anomMethod, setAnomMethod] = useState("combined");
  const [anomThreshold, setAnomThreshold] = useState(2);
  const [anomWindow, setAnomWindow] = useState(DATE_RANGES.anomalyWindow);
  const anom = useAnomalies(anomMethod, anomThreshold, anomWindow);
  const anomSummary = useAnomaliesSummary(anomMethod, anomThreshold, anomWindow);

  const [activeTab, setActiveTab] = useState("attribution");

  return (
    <motion.div
      className="space-y-6"
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.2, ease: [0.25, 0.1, 0.25, 1] }}
    >
      <PageMeta titleKey="pageTitle.analytics" />

      {/* ── 页面标题 ── */}
      <div>
        <h1 className="text-display" style={{ color: "var(--text-primary)" }}>
          {t("nav.analytics")}
        </h1>
        <p className="text-body mt-1" style={{ color: "var(--text-tertiary)" }}>
          {t("analytics.tabs.attribution")} · {t("analytics.tabs.comparison")} · {t("analytics.tabs.forecast")} · {t("analytics.tabs.anomalies")}
        </p>
      </div>

      <AppleTabs
        defaultValue="attribution"
        onValueChange={setActiveTab}
        tabs={[
          // ── 归因分析 ──
          {
            value: "attribution", label: t("analytics.tabs.attribution"),
            content: (
              <div className="space-y-4">
                <div className="flex items-center gap-3">
                  <label className="text-caption font-medium" style={{ color: "var(--text-secondary)" }}>
                    {t("analytics.dimensionLabel")}:
                  </label>
                  <Select value={dimension} onValueChange={(v) => setDimension(v ?? "model_project")}>
                    <SelectTrigger className="w-36"><SelectValue /></SelectTrigger>
                    <SelectContent>
                      {DIMENSIONS.map((d) => <SelectItem key={d} value={d}>{t(`analytics.dimensions.${d}` as any)}</SelectItem>)}
                    </SelectContent>
                  </Select>
                </div>
                {attr.isLoading ? <AppleSkeleton variant="chart" /> :
                 attr.error ? <StatusDisplay variant="error" description={attr.error.message} onAction={() => attr.refetch()} /> :
                 !Array.isArray(attr.data) || attr.data.length === 0 ? <EmptyState icon={Inbox} title={t("analytics.noAttributionData")} /> :
                 <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                   <AppleCard className="p-5">
                     <ResponsiveContainer width="100%" height={300}>
                       <BarChart data={attr.data} layout="vertical" margin={{ left: 20 }}>
                         <CartesianGrid strokeDasharray="3 3" stroke="currentColor" strokeOpacity={0.04} horizontal={false} />
                         <XAxis type="number" tick={{ fontSize: 11, fill: "#86868b" }} tickLine={false} axisLine={false}
                           tickFormatter={(v: number) => `¥${v.toFixed(0)}`} />
                         <YAxis type="category" dataKey="dimension_key" tick={{ fontSize: 11, fill: "#86868b" }} tickLine={false} axisLine={false} width={80} />
                         <Tooltip contentStyle={{ background: "#3A3A3C", border: "1px solid rgba(255,255,255,0.1)", borderRadius: 8, fontSize: 12, padding: "6px 10px", color: "#FFFFFF" }}
                           formatter={((value: unknown) => [formatCurrency(Number(value) || 0), t("analytics.cost")]) as never} />
                         <Bar dataKey="total_cost_rmb" radius={[0, 4, 4, 0]}>
                           {attr.data.map((_: unknown, i: number) => <Cell key={i} fill={`rgba(0,122,255,${Math.max(0.04, 1 - i * 0.1)})`} />)}
                         </Bar>
                       </BarChart>
                     </ResponsiveContainer>
                   </AppleCard>
                   <AppleCard className="overflow-hidden overflow-x-auto max-h-80 overflow-y-auto">
                     <Table>
                       <TableHeader><TableRow><TableHead>{t("analytics.dimension")}</TableHead><TableHead>{t("analytics.sessionCount")}</TableHead><TableHead>{t("analytics.cost")}</TableHead><TableHead>{t("analytics.pctOfTotal")}</TableHead></TableRow></TableHeader>
                       <TableBody>
                         {attr.data.map((a: AttributionItem) => (
                           <TableRow key={a.dimension_key}>
                             <TableCell>{a.dimension_key}</TableCell>
                             <TableCell className="tabular-nums">{a.session_count ?? "-"}</TableCell>
                             <TableCell className="tabular-nums">{formatCurrency(a.total_cost_rmb)}</TableCell>
                             <TableCell className="tabular-nums">{formatPercentage(a.pct_of_total)}</TableCell>
                           </TableRow>
                         ))}
                       </TableBody>
                     </Table>
                   </AppleCard>
                 </div>}
              </div>
            ),
          },
          // ── 周期对比 ──
          {
            value: "comparison", label: t("analytics.tabs.comparison"),
            content: (
              <div className="space-y-4">
                <div className="flex items-center gap-3 flex-wrap">
                  <FilterSelect label={t("analytics.period")} value={period} onChange={setPeriod} options={[
                    { value: "week", label: t("analytics.periods.week") }, { value: "month", label: t("analytics.periods.month") },
                  ]} />
                  <FilterSelect label={t("analytics.metric")} value={metric} onChange={setMetric} options={[
                    { value: "cost", label: t("analytics.metrics.cost") }, { value: "sessions", label: t("analytics.metrics.sessions") }, { value: "tokens", label: t("analytics.metrics.tokens") },
                  ]} />
                  <FilterSelect label={t("analytics.groupBy")} value={groupBy} onChange={setGroupBy} options={[
                    { value: "project", label: t("analytics.groupings.project") }, { value: "model", label: t("analytics.groupings.model") },
                  ]} />
                </div>
                {comp.isLoading ? <AppleSkeleton variant="text" lines={5} /> :
                 comp.error ? <StatusDisplay variant="error" description={comp.error.message} onAction={() => comp.refetch()} /> :
                 !Array.isArray(comp.data) || comp.data.length === 0 ? <EmptyState icon={Inbox} title={t("analytics.noComparisonData")} /> :
                 <AppleCard noPadding className="overflow-hidden overflow-x-auto">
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
                           <TableCell className="tabular-nums">{c.current_period_value.toFixed(2)}</TableCell>
                           <TableCell className="tabular-nums">{c.previous_period_value.toFixed(2)}</TableCell>
                           <TableCell className="tabular-nums">{c.absolute_change.toFixed(2)}</TableCell>
                           <TableCell>
                             {c.percentage_change != null ? (
                               <AppleBadge variant={c.percentage_change > 0 ? "danger" : "success"}>
                                 {c.percentage_change > 0 ? "+" : ""}{c.percentage_change.toFixed(1)}%
                               </AppleBadge>
                             ) : (
                               <span className="text-caption" style={{ color: "var(--text-tertiary)" }}>—</span>
                             )}
                           </TableCell>
                           <TableCell>{c.direction}</TableCell>
                         </TableRow>
                       ))}
                     </TableBody>
                   </Table>
                 </AppleCard>}
              </div>
            ),
          },
          // ── 预测 ──
          {
            value: "forecast", label: t("analytics.tabs.forecast"),
            content: (
              <div className="space-y-4">
                <div className="flex items-center gap-3 flex-wrap">
                  <div className="flex flex-col gap-1">
                    <label className="text-caption" style={{ color: "var(--text-secondary)" }}>
                      {t("analytics.forecast.forecastDays")}
                    </label>
                    <AppleInput type="number" value={String(fcDays)} onChange={(e) => setFcDays(Number(e.target.value) || 30)} className="w-24" />
                  </div>
                  <FilterSelect label={t("analytics.forecast.method")} value={fcMethod} onChange={setFcMethod} options={
                    FORECAST_METHODS.map((m) => ({ value: m, label: m }))
                  } />
                </div>
                {forecast.isLoading ? <AppleSkeleton variant="chart" /> :
                 forecast.error ? <StatusDisplay variant="error" description={forecast.error.message} onAction={() => forecast.refetch()} /> :
                 !forecast.data?.predictions?.length ? <EmptyState icon={Inbox} title={t("analytics.noForecastData")} /> :
                 <>
                   <AppleCard className="p-5">
                     <ResponsiveContainer key={`forecast-chart-${activeTab === "forecast"}`} width="100%" height={280}>
                       <LineChart data={forecast.data.predictions}>
                         <CartesianGrid strokeDasharray="3 3" stroke="currentColor" strokeOpacity={0.04} vertical={false} />
                         <XAxis dataKey="date" tick={{ fontSize: 11, fill: "#86868b" }} tickLine={false} axisLine={false} />
                         <YAxis tick={{ fontSize: 11, fill: "#86868b" }} tickLine={false} axisLine={false} tickFormatter={(v: number) => `¥${v.toFixed(0)}`} width={50} />
                         <Tooltip contentStyle={{ background: "#3A3A3C", border: "1px solid rgba(255,255,255,0.1)", borderRadius: 8, fontSize: 12, padding: "6px 10px", color: "#FFFFFF" }}
                           formatter={((value: unknown) => [formatCurrency(Number(value) || 0), t("analytics.forecast.predictedCost")]) as any} />
                         <Line type="monotone" dataKey="predicted_cost" stroke="#007AFF" strokeWidth={2} strokeDasharray="6 4" dot={false} />
                         <Line type="monotone" dataKey="ci_lower" stroke="rgba(0,0,0,0.1)" strokeWidth={1} strokeDasharray="4" dot={false} />
                         <Line type="monotone" dataKey="ci_upper" stroke="rgba(0,0,0,0.1)" strokeWidth={1} strokeDasharray="4" dot={false} />
                       </LineChart>
                     </ResponsiveContainer>
                   </AppleCard>
                   {backtest.data && (
                     <AppleCard className="p-4">
                       <span className="text-caption" style={{ color: "var(--text-secondary)" }}>
                         {t("analytics.forecast.backtestResult")}: {JSON.stringify(backtest.data)}
                       </span>
                     </AppleCard>
                   )}
                 </>}
              </div>
            ),
          },
          // ── 异常检测 ──
          {
            value: "anomalies", label: t("analytics.tabs.anomalies"),
            content: (
              <div className="space-y-4">
                <div className="flex items-center gap-3 flex-wrap">
                  <FilterSelect label={t("analytics.anomaly.method")} value={anomMethod} onChange={setAnomMethod} options={
                    ANOMALY_METHODS.map((m) => ({ value: m, label: m }))
                  } />
                  <div className="flex flex-col gap-1">
                    <label className="text-caption" style={{ color: "var(--text-secondary)" }}>
                      {t("analytics.anomaly.threshold")}
                    </label>
                    <AppleInput type="number" value={String(anomThreshold)} onChange={(e) => setAnomThreshold(Number(e.target.value) || 2)} className="w-20" step={0.5} />
                  </div>
                  <div className="flex flex-col gap-1">
                    <label className="text-caption" style={{ color: "var(--text-secondary)" }}>
                      {t("analytics.anomaly.windowDays")}
                    </label>
                    <AppleInput type="number" value={String(anomWindow)} onChange={(e) => setAnomWindow(Number(e.target.value) || 30)} className="w-20" />
                  </div>
                </div>

                {/* 异常摘要 */}
                {anomSummary.isLoading ? <AppleSkeleton variant="card" /> :
                 anomSummary.error ? <StatusDisplay variant="error" description={anomSummary.error.message} onAction={() => anomSummary.refetch()} /> :
                 anomSummary.data ? (
                   <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
                     {(["severe", "moderate", "minor", "total"] as const).map((level, i) => (
                       <motion.div
                         key={level}
                         initial={{ opacity: 0, y: 6 }}
                         animate={{ opacity: 1, y: 0 }}
                         transition={{ duration: 0.25, delay: i * 0.05, ease: [0.25, 0.1, 0.25, 1] }}
                       >
                         <AppleCard className="p-4 text-center">
                           <span className="text-caption block" style={{ color: "var(--text-secondary)" }}>
                             {t(`analytics.anomaly.severityLevels.${level}`)}
                           </span>
                           <span className="text-title1 font-bold tabular-nums" style={{ color: "var(--text-primary)" }}>
                             {String(level === "total"
                               ? anomSummary.data.total_anomalies
                               : (anomSummary.data.by_severity[level] ?? 0))}
                           </span>
                         </AppleCard>
                       </motion.div>
                     ))}
                   </div>
                 ) : null}

                {/* 异常表格 */}
                {anom.isLoading ? <AppleSkeleton variant="text" lines={5} /> :
                 anom.error ? <StatusDisplay variant="error" description={anom.error.message} onAction={() => anom.refetch()} /> :
                 !Array.isArray(anom.data) || anom.data.length === 0 ? <EmptyState icon={Inbox} title={t("analytics.noAnomalies")} /> :
                 <AppleCard noPadding className="overflow-hidden overflow-x-auto">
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
                       {(anom.data as AnomalyResult[]).map((a, idx) => (
                         <TableRow key={a.session_id ?? a.date ?? `anomaly-${idx}`}>
                           <TableCell className="font-mono text-xs max-w-24 truncate">
                             {a.session_id ? a.session_id.slice(0, 12) + "..." : a.date ?? "-"}
                           </TableCell>
                           <TableCell>{a.metric ?? "-"}</TableCell>
                           <TableCell className="tabular-nums">{a.value.toFixed(2)}</TableCell>
                           <TableCell className="tabular-nums">{a.score.toFixed(2)}</TableCell>
                           <TableCell>{a.method ?? "-"}</TableCell>
                           <TableCell>
                             <AppleBadge variant={a.severity === "severe" ? "danger" : a.severity === "moderate" ? "warning" : "info"}>
                               {a.severity ?? "-"}
                             </AppleBadge>
                           </TableCell>
                           <TableCell className="tabular-nums">{formatCurrency(a.cost_rmb)}</TableCell>
                         </TableRow>
                       ))}
                     </TableBody>
                   </Table>
                 </AppleCard>}
              </div>
            ),
          },
        ]}
      />
    </motion.div>
  );
}
