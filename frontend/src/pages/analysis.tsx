import { useState } from "react";
import { useTranslation } from "react-i18next";
import { motion } from "framer-motion";
import {
  useRecommendations,
  useSavingsSummary,
  useSavingsTrend,
  useCostTrend,
  useMonthlyProjection,
  useAnalysisAnomalies,
} from "@/hooks/use-analysis";
import { useRoutingStats, useRouterLog } from "@/hooks/use-model-router";
import { analysisApi } from "@/services/api";
import { notify } from "@/lib/toast";
import { PageMeta } from "@/components/page-meta";
import { AppleCard } from "@/components/ui/apple-card";
import { AppleButton } from "@/components/ui/apple-button";
import { AppleInput } from "@/components/ui/apple-input";
import { AppleBadge } from "@/components/ui/apple-badge";
import { AppleTabs } from "@/components/ui/apple-tabs";
import { KpiCard } from "@/components/ui/kpi-card";
import { AppleSkeleton } from "@/components/ui/apple-skeleton";
import { StatusDisplay } from "@/components/status-display";
import { EmptyState } from "@/components/empty-state";
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from "@/components/ui/table";
import {
  XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, AreaChart, Area,
  PieChart, Pie, Cell, Legend,
} from "recharts";
import { formatCurrency } from "@/lib/format";
import { DATE_RANGES } from "@/lib/date-constants";
import { CHART_COLORS_5 } from "@/lib/chart-colors";
import {
  Play, TrendingUp, TrendingDown, Minus,
  BarChart3, PieChart as PieChartIcon, Activity, Inbox,
} from "lucide-react";
import type { AnomalyItem, AnomaliesByCategory, RoutingStatsResponse, RouterLogEntry, ComplexityScoreResponse, RecommendationItem, SavingsTrendItem } from "@/types/api";

const DAY_OPTIONS = [7, 14, 30, 60, 90];

// ── i18n 辅助函数 ────────────────────────────────────────────────────────────────

function translateTitle(t: (key: string, opts?: { defaultValue?: string }) => string, r: RecommendationItem): string {
  if (r.title_key) {
    const translated = t(`analysis.recommendationTitles.${r.title_key}`, { defaultValue: "" });
    if (translated) return translated;
  }
  return r.title ?? "-";
}

function translateDescription(t: (key: string, opts?: { defaultValue?: string }) => string, r: RecommendationItem): string {
  if (r.pattern_key && r.pattern_params) {
    const translated = t(`analysis.recommendationPatterns.${r.pattern_key}`, { defaultValue: "" });
    if (translated) {
      let result = translated;
      for (const [k, v] of Object.entries(r.pattern_params)) {
        result = result.replaceAll(`{${k}}`, String(v));
      }
      return result;
    }
  }
  return r.description ?? "";
}

// ── 趋势方向图标 ────────────────────────────────────────────────────────────────

function TrendIcon({ dir }: { dir?: string }) {
  if (dir === "up") return <TrendingUp className="size-4" style={{ color: "var(--color-danger)" }} />;
  if (dir === "down") return <TrendingDown className="size-4" style={{ color: "var(--color-success)" }} />;
  return <Minus className="size-4" style={{ color: "var(--text-tertiary)" }} />;
}

// ── 分析页面 ────────────────────────────────────────────────────────────────────

export default function AnalysisPage() {
  const { t } = useTranslation();
  const [days, setDays] = useState(DATE_RANGES.analysis);
  const [runningCycle, setRunningCycle] = useState(false);
  const [promptText, setPromptText] = useState("");
  const [toolCount, setToolCount] = useState(1);
  const [scoreResult, setScoreResult] = useState<ComplexityScoreResponse | null>(null);
  const [activeTab, setActiveTab] = useState("recommendations");

  const recs = useRecommendations();
  const savingsSummary = useSavingsSummary();
  const savingsTrend = useSavingsTrend(days);
  const costTrend = useCostTrend(days);
  const projection = useMonthlyProjection(days);
  const anomalies = useAnalysisAnomalies();
  const routingStats = useRoutingStats();
  const routerLog = useRouterLog();

  const handleRunCycle = async () => {
    setRunningCycle(true);
    try {
      await analysisApi.runCycle();
      recs.refetch(); savingsSummary.refetch(); costTrend.refetch();
    } finally { setRunningCycle(false); }
  };

  const handleScore = async () => {
    try {
      const result = await analysisApi.scoreComplexity(promptText, toolCount);
      setScoreResult(result);
    } catch {
      notify.error("复杂度评分请求失败，请稍后重试");
    }
  };

  const ctData = costTrend.data;
  const projData = projection.data;
  const ssumData = savingsSummary.data;

  return (
    <motion.div
      className="space-y-6"
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.2, ease: [0.25, 0.1, 0.25, 1] }}
    >
      <PageMeta titleKey="pageTitle.analysis" />

      {/* ── 页面标题 + 操作 ── */}
      <div className="flex items-center justify-between flex-wrap gap-4">
        <div>
          <h1 className="text-display" style={{ color: "var(--text-primary)" }}>
            {t("nav.analysis")}
          </h1>
          <p className="text-body mt-1" style={{ color: "var(--text-tertiary)" }}>
            {t("analysis.runAnalysis")} · {t("analysis.tabs.recommendations")} · {t("analysis.routingAnalysis")}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select value={days} onChange={(e) => setDays(Number(e.target.value))}
            className="text-body rounded-[10px] px-3 py-1.5 h-9 text-[14px] outline-none"
            style={{ background: "var(--bg-surface-2)", color: "var(--text-primary)", border: "1px solid var(--border-subtle)" }}>
            {DAY_OPTIONS.map((d) => <option key={d} value={d}>{d} {t("analysis.daysUnit")}</option>)}
          </select>
          <AppleButton variant="filled" size="sm" onClick={handleRunCycle} disabled={runningCycle}>
            <Play className="size-3.5 mr-1" />{runningCycle ? t("analysis.running") : t("analysis.runAnalysis")}
          </AppleButton>
        </div>
      </div>

      {/* ── Tab 内容区 ── */}
      <AppleTabs defaultValue="recommendations" onValueChange={setActiveTab} tabs={[
        {
          value: "recommendations", label: t("analysis.tabs.recommendations"),
          content: (
            <div className="space-y-3">
              {recs.isLoading ? <AppleSkeleton variant="text" lines={5} /> :
               recs.error ? <StatusDisplay variant="error" title={t("status.errorTitle")} description={recs.error.message} onAction={() => recs.refetch()} /> :
               !Array.isArray(recs.data) || recs.data.length === 0 ? <EmptyState icon={Inbox} title={t("analysis.noRecommendations")} /> :
               (recs.data as RecommendationItem[]).map((r, i) => (
                 <motion.div
                   key={r.title}
                   initial={{ opacity: 0, y: 4 }}
                   animate={{ opacity: 1, y: 0 }}
                   transition={{ duration: 0.25, delay: i * 0.04, ease: [0.25, 0.1, 0.25, 1] }}
                 >
                   <AppleCard className="p-4 flex items-start gap-4">
                     <AppleBadge variant={r.priority === "high" ? "danger" : r.priority === "medium" ? "warning" : "info"}>
                       {t(`analysis.recommendationPriority.${r.priority}`, r.priority ?? "info")}
                     </AppleBadge>
                     <div className="flex-1 min-w-0">
                       <span className="text-body font-semibold block" style={{ color: "var(--text-primary)" }}>
                         {translateTitle(t, r)}
                       </span>
                       <span className="text-caption" style={{ color: "var(--text-tertiary)" }}>
                         {translateDescription(t, r)}
                       </span>
                     </div>
                     {r.potential_savings > 0 && (
                       <span className="text-body font-semibold shrink-0 tabular-nums" style={{ color: "var(--color-success)" }}>
                         {formatCurrency(r.potential_savings)}
                       </span>
                     )}
                   </AppleCard>
                 </motion.div>
               ))}
            </div>
          ),
        },
        {
          value: "savings", label: t("analysis.tabs.savings"),
          content: (
            <div className="space-y-6">
              {savingsSummary.isLoading ? <AppleSkeleton variant="card" /> :
               savingsSummary.error ? <StatusDisplay variant="error" description={savingsSummary.error.message} onAction={() => savingsSummary.refetch()} /> :
               ssumData ? (
                 <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                   <KpiCard label={t("analysis.statCards.totalSpend")} value={formatCurrency(ssumData.total_spend_rmb)} />
                   <KpiCard label={t("analysis.statCards.potentialSavings")} value={formatCurrency(ssumData.total_potential_savings_rmb)} trend="up" accent />
                   <KpiCard label={t("analysis.statCards.appliedSavings")} value={formatCurrency(ssumData.total_applied_savings_rmb)} trend="up" accent />
                 </div>
               ) : null}
              <motion.div
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.3, delay: 0.1, ease: [0.25, 0.1, 0.25, 1] }}
              >
                <AppleCard className="p-5">
                  <h4 className="text-title2 mb-4" style={{ color: "var(--text-primary)" }}>
                    {t("analysis.cumulativeSavingsTrend")}
                  </h4>
                  {savingsTrend.isLoading ? <AppleSkeleton variant="chart" /> :
                   savingsTrend.error ? <StatusDisplay variant="error" description={savingsTrend.error.message} /> :
                   !Array.isArray(savingsTrend.data) || savingsTrend.data.length === 0 ? <EmptyState icon={Inbox} title={t("common.noData")} /> :
                   <ResponsiveContainer key={`savings-chart-${activeTab === "savings"}`} width="100%" height={240}>
                     <AreaChart data={savingsTrend.data as SavingsTrendItem[]}>
                       <defs>
                         <linearGradient id="savingsGrad" x1="0" y1="0" x2="0" y2="1">
                           <stop offset="5%" stopColor="#30d158" stopOpacity={0.3} />
                           <stop offset="95%" stopColor="#30d158" stopOpacity={0.02} />
                         </linearGradient>
                       </defs>
                       <CartesianGrid strokeDasharray="3 3" stroke="currentColor" strokeOpacity={0.04} vertical={false} />
                       <XAxis dataKey="date" tick={{ fontSize: 11, fill: "#86868b" }} tickLine={false} axisLine={false} />
                       <YAxis tick={{ fontSize: 11, fill: "#86868b" }} tickLine={false} axisLine={false} tickFormatter={(v: number) => `¥${v.toFixed(0)}`} width={50} />
                       <Tooltip contentStyle={{ background: "#3A3A3C", border: "1px solid rgba(255,255,255,0.1)", borderRadius: 8, fontSize: 12, padding: "6px 10px", color: "#FFFFFF" }}
                         formatter={((value: unknown) => [formatCurrency(Number(value) || 0), t("common.savings")]) as never} />
                       <Area type="monotone" dataKey="cumulative_savings" stroke="#30d158" strokeWidth={2} fill="url(#savingsGrad)" dot={false} />
                     </AreaChart>
                   </ResponsiveContainer>}
                </AppleCard>
              </motion.div>
            </div>
          ),
        },
        {
          value: "trend", label: t("analysis.tabs.trend"),
          content: (
            <div className="space-y-4">
              {costTrend.isLoading ? <AppleSkeleton variant="chart" /> :
               costTrend.error ? <StatusDisplay variant="error" description={costTrend.error.message} onAction={() => costTrend.refetch()} /> :
               ctData ? (
                 <>
                   <motion.div
                     initial={{ opacity: 0, y: 4 }}
                     animate={{ opacity: 1, y: 0 }}
                     transition={{ duration: 0.25, ease: [0.25, 0.1, 0.25, 1] }}
                     className="flex items-center gap-4 flex-wrap"
                   >
                     <div className="flex items-center gap-2">
                       <TrendIcon dir={ctData.direction} />
                       <span className="text-body" style={{ color: "var(--text-secondary)" }}>
                         {t("analysis.trendDirection")}: <strong style={{ color: "var(--text-primary)" }}>{t(`analysis.trendDirection_${ctData.direction}`, ctData.direction ?? "-")}</strong>
                       </span>
                     </div>
                     {ctData.daily_slope_rmb != null && (
                       <span className="text-body" style={{ color: "var(--text-secondary)" }}>
                         {t("analysis.slope")}: <strong style={{ color: "var(--text-primary)" }}>{ctData.daily_slope_rmb.toFixed(4)}</strong>
                       </span>
                     )}
                     {ctData.volatility != null && (
                       <span className="text-body" style={{ color: "var(--text-secondary)" }}>
                         {t("analysis.volatility")}: <strong style={{ color: "var(--text-primary)" }}>{(ctData.volatility * 100).toFixed(1)}%</strong>
                       </span>
                     )}
                   </motion.div>
                   <AppleCard className="p-5">
                     <h4 className="text-title2 mb-4" style={{ color: "var(--text-primary)" }}>
                       {t("dashboard.costTrend")}
                     </h4>
                     <ResponsiveContainer key={`trend-chart-${activeTab === "trend"}`} width="100%" height={280}>
                       <AreaChart
                         data={ctData.data_points ?? []}
                         margin={{ top: 8, right: 8, left: -8, bottom: 0 }}
                       >
                         <defs>
                           <linearGradient id="analysisCostGrad" x1="0" y1="0" x2="0" y2="1">
                             <stop offset="0%" stopColor="#007AFF" stopOpacity={0.30} />
                             <stop offset="50%" stopColor="#007AFF" stopOpacity={0.10} />
                             <stop offset="100%" stopColor="#007AFF" stopOpacity={0.02} />
                           </linearGradient>
                         </defs>
                         <CartesianGrid strokeDasharray="3 3" stroke="currentColor" strokeOpacity={0.04} vertical={false} />
                         <XAxis dataKey="date" tick={{ fontSize: 11, fill: "#86868b" }} tickLine={false} axisLine={false} />
                         <YAxis tick={{ fontSize: 11, fill: "#86868b" }} tickLine={false} axisLine={false} tickFormatter={(v: number) => `¥${v.toFixed(0)}`} width={50} />
                         <Tooltip contentStyle={{ background: "#3A3A3C", border: "1px solid rgba(255,255,255,0.1)", borderRadius: 8, fontSize: 12, padding: "6px 10px", color: "#FFFFFF" }}
                           formatter={((value: unknown) => [formatCurrency(Number(value) || 0), t("common.cost")]) as never} />
                         <Area
                           type="monotone"
                           dataKey="cost"
                           stroke="#007AFF"
                           strokeWidth={2.5}
                           fill="url(#analysisCostGrad)"
                           dot={false}
                           activeDot={{ r: 5, fill: "#007AFF", stroke: "white", strokeWidth: 2.5 }}
                         />
                       </AreaChart>
                     </ResponsiveContainer>
                   </AppleCard>
                 </>
               ) : null}
            </div>
          ),
        },
        {
          value: "anomalies", label: t("analysis.tabs.anomalies"),
          content: (
            <div className="space-y-4">
              {projection.isLoading ? <AppleSkeleton variant="card" /> :
               projection.error ? <StatusDisplay variant="error" description={projection.error.message} onAction={() => projection.refetch()} /> :
               projData ? (
                 <AppleCard className="p-5">
                   <h4 className="text-caption font-medium mb-2" style={{ color: "var(--text-secondary)" }}>
                     {t("analysis.monthlyProjection")}
                   </h4>
                   <div className="flex items-baseline gap-3">
                     <span className="text-title1 font-bold tabular-nums" style={{ color: "var(--text-primary)" }}>
                       {formatCurrency(projData.projected_monthly_rmb)}
                     </span>
                     {projData.confidence_low != null && projData.confidence_high != null && (
                       <span className="text-caption" style={{ color: "var(--text-tertiary)" }}>
                         {t("analysis.range")}: {formatCurrency(projData.confidence_low)} ~ {formatCurrency(projData.confidence_high)}
                       </span>
                     )}
                   </div>
                 </AppleCard>
               ) : null}
              {(() => {
                 const adata = anomalies.data as AnomaliesByCategory | undefined;
                 const flatAnomalies: (AnomalyItem & { anomaly_type: string })[] = adata
                   ? [
                       ...(adata.cost_anomalies ?? []).map((a) => ({ ...a, anomaly_type: "cost" })),
                       ...(adata.token_anomalies ?? []).map((a) => ({ ...a, anomaly_type: "token" })),
                       ...(adata.tool_anomalies ?? []).map((a) => ({ ...a, anomaly_type: "tool" })),
                     ]
                   : [];
                 return anomalies.isLoading ? <AppleSkeleton variant="text" lines={5} /> :
                  anomalies.error ? <StatusDisplay variant="error" description={anomalies.error.message} onAction={() => anomalies.refetch()} /> :
                  flatAnomalies.length === 0 ? <EmptyState icon={Inbox} title={t("analysis.noAnomalies")} /> :
                  <AppleCard noPadding className="overflow-hidden overflow-x-auto">
                    <Table>
                      <TableHeader><TableRow><TableHead>{t("analysis.anomalyTable.session")}</TableHead><TableHead>{t("analysis.anomalyTable.type")}</TableHead><TableHead>{t("analysis.anomalyTable.metric")}</TableHead><TableHead>{t("analysis.anomalyTable.value")}</TableHead><TableHead>{t("analysis.anomalyTable.zScore")}</TableHead><TableHead>{t("analysis.anomalyTable.severity")}</TableHead></TableRow></TableHeader>
                      <TableBody>
                        {flatAnomalies.map((a) => (
                          <TableRow key={`${a.session_id}-${a.anomaly_type}`}>
                            <TableCell className="font-mono text-xs">{a.session_id.slice(0, 12)}</TableCell>
                            <TableCell>{t(`analysis.anomalyType.${a.anomaly_type}`, a.anomaly_type)}</TableCell>
                            <TableCell>{a.metric ?? "-"}</TableCell>
                            <TableCell className="tabular-nums">{a.value.toFixed(2)}</TableCell>
                            <TableCell className="tabular-nums">{a.score.toFixed(2)}</TableCell>
                            <TableCell><AppleBadge variant={a.severity === "major" ? "danger" : a.severity === "moderate" ? "warning" : "info"}>{t(`analysis.anomalySeverity.${a.severity}`, a.severity ?? "-")}</AppleBadge></TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  </AppleCard>;
               })()}
            </div>
          ),
        },
      ]} />

      {/* ── 路由分析区 ── */}
      <motion.div
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.3, delay: 0.15, ease: [0.25, 0.1, 0.25, 1] }}
        className="space-y-4"
      >
        <div className="flex items-center gap-2">
          <div className="size-8 rounded-lg flex items-center justify-center" style={{ background: "var(--brand-accent)14" }}>
            <Activity className="size-4" style={{ color: "var(--brand-accent)" }} strokeWidth={1.75} />
          </div>
          <h3 className="text-title2" style={{ color: "var(--text-primary)" }}>
            {t("analysis.routingAnalysis")}
          </h3>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* 路由统计 — 饼图 */}
          <AppleCard className="p-5">
            <h4 className="text-body font-medium mb-4" style={{ color: "var(--text-secondary)" }}>
              <BarChart3 className="size-4 inline mr-1.5" style={{ color: "var(--brand-accent)" }} />
              {t("analysis.routingStats")}
            </h4>
            {routingStats.isLoading ? <AppleSkeleton variant="chart" /> :
             routingStats.error ? <StatusDisplay variant="error" description={routingStats.error.message} /> :
             routingStats.data ? (
               (() => {
                 const rsData = routingStats.data as RoutingStatsResponse;
                 const models = rsData.by_model ?? [];
                 const pieData = models.map((m) => ({ name: m.model, value: m.count }));
                 return (
                   <ResponsiveContainer width="100%" height={240}>
                     <PieChart>
                       <Pie data={pieData} cx="50%" cy="50%" outerRadius={90} innerRadius={50} paddingAngle={2} dataKey="value" nameKey="name">
                         {pieData.map((_, i) => <Cell key={i} fill={CHART_COLORS_5[i % CHART_COLORS_5.length]} />)}
                       </Pie>
                       <Tooltip contentStyle={{ background: "#3A3A3C", border: "1px solid rgba(255,255,255,0.1)", borderRadius: 8, fontSize: 12, padding: "6px 10px", color: "#FFFFFF" }} />
                       <Legend />
                     </PieChart>
                   </ResponsiveContainer>
                 );
               })()
             ) : null}
          </AppleCard>

          {/* 路由日志 */}
          <AppleCard className="p-5">
            <h4 className="text-body font-medium mb-4" style={{ color: "var(--text-secondary)" }}>
              <PieChartIcon className="size-4 inline mr-1.5" style={{ color: "var(--text-tertiary)" }} />
              {t("analysis.routingLog")}
            </h4>
            {routerLog.isLoading ? <AppleSkeleton variant="text" lines={6} /> :
             routerLog.error ? <StatusDisplay variant="error" description={routerLog.error.message} /> :
             !Array.isArray(routerLog.data) || routerLog.data.length === 0 ? <EmptyState icon={Inbox} title={t("analysis.noLogs")} /> :
             <>
               <div className="overflow-x-auto">
                 <div className="grid grid-cols-12 gap-2 text-caption pb-2 mb-1 min-w-[420px]" style={{ color: "var(--text-tertiary)", borderBottom: "1px solid var(--border-color)" }}>
                   <span className="col-span-3">{t("common.time")}</span>
                   <span className="col-span-3">{t("common.model")}</span>
                   <span className="col-span-6">{t("analysis.decisionReason")}</span>
                 </div>
                 <div className="max-h-56 overflow-y-auto space-y-0.5">
                   {(routerLog.data as RouterLogEntry[]).map((entry) => (
                     <div key={entry.id} className="grid grid-cols-12 gap-2 text-xs py-1.5 items-center min-w-[420px]" style={{ borderBottom: "1px solid var(--border-color)" }}>
                       <span className="col-span-3 font-mono" style={{ color: "var(--text-secondary)" }}>{String(entry.routed_at ?? "-").slice(0, 16)}</span>
                       <span className="col-span-3 truncate" style={{ color: "var(--text-primary)" }} title={entry.selected_model ?? undefined}>{entry.selected_model ?? "-"}</span>
                       <span className="col-span-6 truncate" style={{ color: "var(--text-tertiary)" }} title={entry.decision_reason ?? undefined}>{entry.decision_reason ?? ""}</span>
                     </div>
                   ))}
                 </div>
               </div>
             </>}
          </AppleCard>
        </div>
      </motion.div>

      {/* ── Complexity Scorer ── */}
      <motion.div
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.3, delay: 0.2, ease: [0.25, 0.1, 0.25, 1] }}
      >
        <AppleCard className="p-5">
          <h4 className="text-title2 mb-4" style={{ color: "var(--text-primary)" }}>
            {t("analysis.complexityScorer")}
          </h4>
          <div className="flex flex-wrap items-end gap-3">
            <div className="flex-1 min-w-48">
              <label className="text-caption block mb-1" style={{ color: "var(--text-secondary)" }}>
                {t("analysis.promptLabel")}
              </label>
              <AppleInput value={promptText} onChange={(e) => setPromptText(e.target.value)} placeholder="输入 Prompt 内容..." />
            </div>
            <div className="w-24">
              <label className="text-caption block mb-1" style={{ color: "var(--text-secondary)" }}>
                {t("analysis.toolCountLabel")}
              </label>
              <AppleInput type="number" value={String(toolCount)} onChange={(e) => setToolCount(Number(e.target.value) || 0)} />
            </div>
            <AppleButton variant="filled" size="sm" onClick={handleScore} disabled={!promptText}>
              {t("analysis.score")}
            </AppleButton>
          </div>
          {scoreResult && (
            <motion.div
              initial={{ opacity: 0, y: 4 }}
              animate={{ opacity: 1, y: 0 }}
              className="mt-4 flex items-center gap-4 text-body flex-wrap"
              style={{ color: "var(--text-primary)" }}
            >
              <span>{t("analysis.complexity")}: <strong>{scoreResult.complexity_score ?? "-"}</strong></span>
              {(scoreResult as { model?: string }).model ? (
                <span>{t("analysis.recommendedModel")}: <strong>{(scoreResult as { model?: string }).model}</strong></span>
              ) : null}
            </motion.div>
          )}
        </AppleCard>
      </motion.div>
    </motion.div>
  );
}
