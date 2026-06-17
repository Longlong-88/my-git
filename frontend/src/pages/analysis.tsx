import { useState } from "react";
import { useTranslation } from "react-i18next";
import {
  useRecommendations,
  useSavingsSummary,
  useSavingsTrend,
  useCostTrend,
  useMonthlyProjection,
  useAnalysisAnomalies,
  useRoutingStats,
  useRouterLog,
} from "@/hooks/use-analysis";
import { analysisApi } from "@/services/api";
import { PageHeader } from "@/components/page-header";
import { PageMeta } from "@/components/page-meta";
import { GlassCard } from "@/components/ui/glass-card";
import { GlassButton } from "@/components/ui/glass-button";
import { GlassInput } from "@/components/ui/glass-input";
import { GlassBadge } from "@/components/ui/glass-badge";
import { GlassTabs } from "@/components/ui/glass-tabs";
import { GlassSkeleton } from "@/components/ui/glass-skeleton";
import { StatusDisplay } from "@/components/status-display";
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from "@/components/ui/table";
import {
  XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, LineChart, Line, AreaChart, Area,
  PieChart, Pie, Cell, Legend,
} from "recharts";
import { formatCurrency } from "@/lib/format";
import { DATE_RANGES } from "@/lib/date-constants";
import { Play, TrendingUp, TrendingDown, Minus } from "lucide-react";
import type { AnomalyItem, RoutingStatsResponse, RouterLogEntry, ComplexityScoreResponse, RecommendationItem, SavingsTrendItem } from "@/types/api";

const DAY_OPTIONS = [7, 14, 30, 60, 90];
const PIE_COLORS = ["var(--brand-accent)", "#34c759", "#ff9500", "#5856d6", "#ff3b30"];

/** 后端异常接口返回的是按类别分组的对象，与 AnomalyItem[] 结构不同 */
interface AnomaliesByCategory {
  cost_anomalies?: AnomalyItem[];
  token_anomalies?: AnomalyItem[];
  tool_anomalies?: AnomalyItem[];
}

export default function AnalysisPage() {
  const { t } = useTranslation();
  const [days, setDays] = useState(DATE_RANGES.analysis);
  const [runningCycle, setRunningCycle] = useState(false);
  const [promptText, setPromptText] = useState("");
  const [toolCount, setToolCount] = useState(1);
  const [scoreResult, setScoreResult] = useState<ComplexityScoreResponse | null>(null);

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
    } catch { /* ignore */ }
  };

  const TrendIcon = ({ dir }: { dir?: string }) => {
    if (dir === "up") return <TrendingUp className="size-4 text-[var(--color-danger)]" />;
    if (dir === "down") return <TrendingDown className="size-4 text-[var(--color-success)]" />;
    return <Minus className="size-4 text-muted-foreground" />;
  };

  const ctData = costTrend.data;
  const projData = projection.data;
  const ssumData = savingsSummary.data;

  return (
    <div className="space-y-6">
      <PageMeta titleKey="pageTitle.analysis" />
      <PageHeader title={t("nav.analysis")} actions={
        <div className="flex items-center gap-2">
          <select value={days} onChange={(e) => setDays(Number(e.target.value))}
            className="glass-surface text-sm rounded-lg px-3 py-1.5 border border-[var(--glass-border)]">
            {DAY_OPTIONS.map((d) => <option key={d} value={d}>{d} {t("analysis.daysUnit")}</option>)}
          </select>
          <GlassButton glassVariant="filled" size="sm" onClick={handleRunCycle} disabled={runningCycle}>
            <Play className="size-3.5 mr-1" />{runningCycle ? t("analysis.running") : t("analysis.runAnalysis")}
          </GlassButton>
        </div>
      } />

      <GlassTabs defaultValue="recommendations" tabs={[
        {
          value: "recommendations", label: t("analysis.tabs.recommendations"),
          content: (
            <div className="space-y-3">
              {recs.isLoading ? <GlassSkeleton variant="text" lines={5} /> :
               recs.error ? <StatusDisplay variant="error" title={t("status.errorTitle")} description={recs.error.message} onAction={() => recs.refetch()} /> :
               !Array.isArray(recs.data) || recs.data.length === 0 ? <StatusDisplay variant="empty" title={t("analysis.noRecommendations")} /> :
               (recs.data as RecommendationItem[]).map((r) => (
                 <GlassCard key={r.title} className="p-4 flex items-start gap-4">
                   <GlassBadge variant={r.priority === "high" ? "danger" : r.priority === "medium" ? "warning" : "info"}>
                     {r.priority ?? "info"}
                   </GlassBadge>
                   <div className="flex-1 min-w-0">
                     <span className="text-sm font-medium block">{r.title ?? "-"}</span>
                     <span className="text-xs text-muted-foreground">{r.description ?? ""}</span>
                   </div>
                   {r.potential_savings > 0 && (
                     <span className="text-sm font-medium text-[var(--color-success)] shrink-0">
                       {formatCurrency(r.potential_savings)}
                     </span>
                   )}
                 </GlassCard>
               ))}
            </div>
          ),
        },
        {
          value: "savings", label: t("analysis.tabs.savings"),
          content: (
            <div className="space-y-6">
              {savingsSummary.isLoading ? <GlassSkeleton variant="card" /> :
               savingsSummary.error ? <StatusDisplay variant="error" description={savingsSummary.error.message} onAction={() => savingsSummary.refetch()} /> :
               ssumData ? (
                 <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                   <StatCard label={t("analysis.statCards.totalSpend")} value={formatCurrency(ssumData.total_spend_rmb)} />
                   <StatCard label={t("analysis.statCards.potentialSavings")} value={formatCurrency(ssumData.total_potential_savings_rmb)} accent />
                   <StatCard label={t("analysis.statCards.appliedSavings")} value={formatCurrency(ssumData.total_applied_savings_rmb)} accent />
                 </div>
               ) : null}
              <GlassCard className="p-4">
                <h4 className="text-sm font-medium text-muted-foreground mb-3">{t("analysis.cumulativeSavingsTrend")}</h4>
                {savingsTrend.isLoading ? <GlassSkeleton variant="chart" /> :
                 savingsTrend.error ? <StatusDisplay variant="error" description={savingsTrend.error.message} /> :
                 !Array.isArray(savingsTrend.data) ? <StatusDisplay variant="empty" title={t("common.noData")} /> :
                 <ResponsiveContainer width="100%" height={240}>
                   <AreaChart data={savingsTrend.data as SavingsTrendItem[]}>
                     <defs><linearGradient id="savingsGrad" x1="0" y1="0" x2="0" y2="1"><stop offset="5%" stopColor="var(--color-success)" stopOpacity={0.3}/><stop offset="95%" stopColor="var(--color-success)" stopOpacity={0.02}/></linearGradient></defs>
                     <CartesianGrid strokeDasharray="3 3" stroke="var(--glass-border)" vertical={false} />
                     <XAxis dataKey="date" tick={{ fontSize: 11 }} tickLine={false} axisLine={false} />
                     <YAxis tick={{ fontSize: 11 }} tickLine={false} axisLine={false} tickFormatter={(v: number) => `¥${v.toFixed(0)}`} width={50} />
                     <Tooltip contentStyle={{ background: "var(--glass-bg)", backdropFilter: "var(--glass-blur)", border: "1px solid var(--glass-border)", borderRadius: 12, fontSize: 12 }}
                       formatter={((value: unknown) => [formatCurrency(Number(value) || 0), t("common.savings")]) as never} />
                     <Area type="monotone" dataKey="cumulative_savings" stroke="var(--color-success)" strokeWidth={2} fill="url(#savingsGrad)" dot={false} />
                   </AreaChart>
                 </ResponsiveContainer>}
              </GlassCard>
            </div>
          ),
        },
        {
          value: "trend", label: t("analysis.tabs.trend"),
          content: (
            <div className="space-y-4">
              {costTrend.isLoading ? <GlassSkeleton variant="chart" /> :
               costTrend.error ? <StatusDisplay variant="error" description={costTrend.error.message} onAction={() => costTrend.refetch()} /> :
               ctData ? (
                 <>
                   <div className="flex items-center gap-3">
                     <TrendIcon dir={ctData.direction} />
                     <span className="text-sm">{t("analysis.trendDirection")}: <strong>{ctData.direction ?? "-"}</strong></span>
                     {ctData.daily_slope_rmb != null && <span className="text-sm">{t("analysis.slope")}: <strong>{ctData.daily_slope_rmb.toFixed(4)}</strong></span>}
                     {ctData.volatility != null && <span className="text-sm">{t("analysis.volatility")}: <strong>{(ctData.volatility * 100).toFixed(1)}%</strong></span>}
                   </div>
                   <GlassCard className="p-4">
                     <ResponsiveContainer width="100%" height={260}>
                       <LineChart data={ctData.data_points ?? []}>
                         <CartesianGrid strokeDasharray="3 3" stroke="var(--glass-border)" vertical={false} />
                         <XAxis dataKey="date" tick={{ fontSize: 11 }} tickLine={false} axisLine={false} />
                         <YAxis tick={{ fontSize: 11 }} tickLine={false} axisLine={false} tickFormatter={(v: number) => `¥${v.toFixed(0)}`} width={50} />
                         <Tooltip contentStyle={{ background: "var(--glass-bg)", backdropFilter: "var(--glass-blur)", border: "1px solid var(--glass-border)", borderRadius: 12, fontSize: 12 }}
                           formatter={((value: unknown) => [formatCurrency(Number(value) || 0), t("common.cost")]) as never} />
                         <Line type="monotone" dataKey="cost" stroke="var(--brand-accent)" strokeWidth={2} dot={false} />
                       </LineChart>
                     </ResponsiveContainer>
                   </GlassCard>
                 </>
               ) : null}
            </div>
          ),
        },
        {
          value: "anomalies", label: t("analysis.tabs.anomalies"),
          content: (
            <div className="space-y-4">
              {projection.isLoading ? <GlassSkeleton variant="card" /> :
               projection.error ? null :
               projData ? (
                 <GlassCard className="p-4">
                   <h4 className="text-sm font-medium text-muted-foreground mb-2">{t("analysis.monthlyProjection")}</h4>
                   <span className="text-2xl font-semibold">{formatCurrency(projData.projected_monthly_rmb)}</span>
                   {projData.confidence_low != null && projData.confidence_high != null && (
                     <span className="text-xs text-muted-foreground ml-2">
                       {t("analysis.range")}: {formatCurrency(projData.confidence_low)} ~ {formatCurrency(projData.confidence_high)}
                     </span>
                   )}
                 </GlassCard>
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
                 return anomalies.isLoading ? <GlassSkeleton variant="text" lines={5} /> :
                  anomalies.error ? <StatusDisplay variant="error" description={anomalies.error.message} onAction={() => anomalies.refetch()} /> :
                  flatAnomalies.length === 0 ? <StatusDisplay variant="empty" title={t("analysis.noAnomalies")} /> :
                  <GlassCard className="overflow-hidden">
                    <Table>
                      <TableHeader><TableRow><TableHead>{t("analysis.anomalyTable.session")}</TableHead><TableHead>{t("analysis.anomalyTable.type")}</TableHead><TableHead>{t("analysis.anomalyTable.metric")}</TableHead><TableHead>{t("analysis.anomalyTable.value")}</TableHead><TableHead>{t("analysis.anomalyTable.zScore")}</TableHead><TableHead>{t("analysis.anomalyTable.severity")}</TableHead></TableRow></TableHeader>
                      <TableBody>
                        {flatAnomalies.map((a) => (
                          <TableRow key={`${a.session_id}-${a.anomaly_type}`}>
                            <TableCell className="font-mono text-xs">{a.session_id.slice(0, 12)}</TableCell>
                            <TableCell>{a.anomaly_type}</TableCell>
                            <TableCell>{a.metric ?? "-"}</TableCell>
                            <TableCell>{a.value.toFixed(2)}</TableCell>
                            <TableCell>{a.score.toFixed(2)}</TableCell>
                            <TableCell><GlassBadge variant={a.severity === "major" ? "danger" : a.severity === "moderate" ? "warning" : "info"}>{a.severity ?? "-"}</GlassBadge></TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  </GlassCard>;
               })()}
            </div>
          ),
        },
      ]} />

      <h3 className="text-base font-semibold mt-2">{t("analysis.routingAnalysis")}</h3>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <GlassCard className="p-4">
          <h4 className="text-sm font-medium text-muted-foreground mb-3">{t("analysis.routingStats")}</h4>
          {routingStats.isLoading ? <GlassSkeleton variant="chart" /> :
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
                       {pieData.map((_, i) => <Cell key={i} fill={PIE_COLORS[i % PIE_COLORS.length]} />)}
                     </Pie>
                     <Tooltip contentStyle={{ background: "var(--glass-bg)", backdropFilter: "var(--glass-blur)", border: "1px solid var(--glass-border)", borderRadius: 12, fontSize: 12 }} />
                     <Legend />
                   </PieChart>
                 </ResponsiveContainer>
               );
             })()
           ) : null}
        </GlassCard>
        <GlassCard className="p-4">
          <h4 className="text-sm font-medium text-muted-foreground mb-3">{t("analysis.routingLog")}</h4>
          {routerLog.isLoading ? <GlassSkeleton variant="text" lines={6} /> :
           routerLog.error ? <StatusDisplay variant="error" description={routerLog.error.message} /> :
           !Array.isArray(routerLog.data) || routerLog.data.length === 0 ? <StatusDisplay variant="empty" title={t("analysis.noLogs")} /> :
           <>
             <div className="grid grid-cols-12 gap-2 text-xs text-muted-foreground pb-2 border-b border-[var(--glass-border)] mb-1">
               <span className="col-span-3">{t("common.time")}</span>
               <span className="col-span-3">{t("common.model")}</span>
               <span className="col-span-6">{t("analysis.decisionReason")}</span>
             </div>
             <div className="max-h-56 overflow-y-auto space-y-0.5">
               {(routerLog.data as RouterLogEntry[]).map((entry) => (
                 <div key={entry.id} className="grid grid-cols-12 gap-2 text-xs py-1.5 border-b border-[var(--glass-border)] last:border-0 items-center">
                   <span className="col-span-3 font-mono">{String(entry.routed_at ?? "-").slice(0, 16)}</span>
                   <span className="col-span-3 truncate" title={entry.selected_model ?? undefined}>{entry.selected_model ?? "-"}</span>
                   <span className="col-span-6 text-muted-foreground truncate" title={entry.decision_reason ?? undefined}>{entry.decision_reason ?? ""}</span>
                 </div>
               ))}
             </div>
           </>}
        </GlassCard>
      </div>

      {/* Complexity Scorer */}
      <GlassCard className="p-5">
        <h4 className="text-sm font-medium mb-3">{t("analysis.complexityScorer")}</h4>
        <div className="flex flex-wrap items-end gap-3">
          <div className="flex-1 min-w-48">
            <label className="text-xs text-muted-foreground block mb-1">{t("analysis.promptLabel")}</label>
            <GlassInput value={promptText} onChange={(e) => setPromptText(e.target.value)} placeholder="输入 Prompt 内容..." />
          </div>
          <div className="w-24">
            <label className="text-xs text-muted-foreground block mb-1">{t("analysis.toolCountLabel")}</label>
            <GlassInput type="number" value={String(toolCount)} onChange={(e) => setToolCount(Number(e.target.value) || 0)} />
          </div>
          <GlassButton glassVariant="filled" size="sm" onClick={handleScore} disabled={!promptText}>{t("analysis.score")}</GlassButton>
        </div>
        {scoreResult && (
          <div className="mt-3 flex items-center gap-4 text-sm">
            <span>{t("analysis.complexity")}: <strong>{scoreResult.complexity_score ?? "-"}</strong></span>
            {(scoreResult as { model?: string }).model ? <span>{t("analysis.recommendedModel")}: <strong>{(scoreResult as { model?: string }).model}</strong></span> : null}
          </div>
        )}
      </GlassCard>
    </div>
  );
}

function StatCard({ label, value, accent }: { label: string; value: string; accent?: boolean }) {
  return (
    <GlassCard className="p-4 flex flex-col gap-1">
      <span className="text-xs text-muted-foreground">{label}</span>
      <span className={`text-xl font-semibold ${accent ? "text-[var(--color-success)]" : ""}`}>{value}</span>
    </GlassCard>
  );
}
