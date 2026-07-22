import { useState, useMemo, useCallback, memo } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { motion } from "framer-motion";
import {
  useOverview,
  useDailyTrends,
  useModelDistribution,
  useBudgets,
  useAnomalyDashboardSummary,
} from "@/hooks/use-dashboard";
import { useOverviewWS } from "@/hooks/useWebSocket";
import { PageMeta } from "@/components/page-meta";
import { StatusDisplay } from "@/components/status-display";
import { AppleCard } from "@/components/ui/apple-card";
import { AppleSkeleton } from "@/components/ui/apple-skeleton";
import { AppleBadge } from "@/components/ui/apple-badge";
import { AppleButton } from "@/components/ui/apple-button";
import { SegmentedControl } from "@/components/ui/segmented-control";
import { KpiStatCard } from "@/components/ui/kpi-stat-card";
import { BudgetProgressBar } from "@/components/budget-progress-bar";
import { CostTrendChart } from "@/components/charts/cost-trend-chart";
import { ModelDistributionChart } from "@/components/charts/model-distribution-chart";
import { formatCurrency, formatTokens } from "@/lib/format";
import {
  DollarSign, MessageSquare, Hash, Zap,
  AlertTriangle, Lightbulb, PieChart,
} from "lucide-react";

const PERIOD_OPTIONS = [
  { value: "7", label: "7 天" },
  { value: "30", label: "30 天" },
  { value: "90", label: "90 天" },
];

const MemoizedKpiStatCard = memo(KpiStatCard);

// ── 仪表盘主页 ────────────────────────────────────────────────────────────────

export default function DashboardPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const [period, setPeriod] = useState("30");

  const overview = useOverview();
  const trends = useDailyTrends();
  const distribution = useModelDistribution();
  const budgets = useBudgets();
  const anomalySummary = useAnomalyDashboardSummary();

  useOverviewWS();

  const handlePeriodChange = useCallback((v: string) => setPeriod(v), []);

  const statsLoading = overview.isLoading;
  const statsError = overview.error;
  const overviewData = overview.data;

  const isNewUser = !statsLoading && !statsError && overviewData?.total_sessions === 0;

  const trendLabel = useMemo(() => {
    if (!trends.data?.length || trends.data.length < 2) return undefined;
    const recent = trends.data.slice(-7);
    const prev = trends.data.slice(-14, -7);
    const recentSum = recent.reduce((s, d) => s + (d.total_cost || 0), 0);
    const prevSum = prev.reduce((s, d) => s + (d.total_cost || 0), 0);
    if (prevSum === 0) return undefined;
    const change = ((recentSum - prevSum) / prevSum) * 100;
    return {
      direction: (change > 0 ? "up" : "down") as "up" | "down",
      label: `${change > 0 ? "+" : ""}${change.toFixed(1)}% vs 上周`,
    };
  }, [trends.data]);

  return (
    <motion.div
      className="space-y-6"
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3, ease: [0.0, 0.0, 0.2, 1] }}
    >
      <PageMeta titleKey="pageTitle.dashboard" />

      {/* ── 页面标题 + 日期选择器 ── */}
      <div className="flex items-center justify-between flex-wrap gap-4">
        <div>
          <h1 className="text-[24px] font-bold tracking-[-0.02em]" style={{ color: "var(--text-primary)" }}>
            {t("dashboard.title")}
          </h1>
          <p className="text-[14px] mt-1" style={{ color: "var(--text-tertiary)" }}>
            {t("dashboard.description")}
          </p>
        </div>
        <SegmentedControl options={PERIOD_OPTIONS} value={period} onChange={handlePeriodChange} />
      </div>

      {/* ── 新用户引导横幅 ── */}
      {isNewUser && (
        <motion.div
          initial={{ opacity: 0, y: -8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4, delay: 0.1 }}
        >
          <AppleCard
            variant="default"
            className="p-5"
            style={{
              border: "1px solid rgba(10, 132, 255, 0.25)",
              background: "linear-gradient(135deg, rgba(10,132,255,0.06), rgba(94,92,230,0.04))",
            }}
          >
            <div className="flex items-center gap-4 flex-wrap">
              <div
                className="size-12 rounded-2xl flex items-center justify-center shrink-0"
                style={{ background: "linear-gradient(135deg, rgba(10,132,255,0.15), rgba(94,92,230,0.12))" }}
              >
                <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" style={{ color: "var(--accent-blue)" }}>
                  <path d="M12 2C6.5 2 2 6.5 2 12s4.5 10 10 10 10-4.5 10-10S17.5 2 12 2z" />
                  <path d="M12 6v6l4 2" />
                </svg>
              </div>
              <div className="flex-1 min-w-0">
                <h3 className="text-[15px] font-semibold mb-1" style={{ color: "var(--text-primary)" }}>
                  {t("onboarding.welcomeTitle", "开始追踪你的 AI 成本")}
                </h3>
                <p className="text-[13px]" style={{ color: "var(--text-secondary)" }}>
                  {t("onboarding.welcomeDesc", "3 分钟完成接入设置，实时查看 AI 模型调用成本和用量分析。")}
                </p>
              </div>
              <div className="flex items-center gap-2 shrink-0">
                <AppleButton
                  size="sm"
                  onClick={() => navigate("/onboarding")}
                >
                  {t("onboarding.startGuide", "开始接入")}
                </AppleButton>
                <Link to="/settings#integration">
                  <AppleButton variant="secondary" size="sm">
                    {t("onboarding.laterSettings", "稍后设置")}
                  </AppleButton>
                </Link>
              </div>
            </div>
          </AppleCard>
        </motion.div>
      )}

      {/* ── KPI 行：4 列 ── */}
      {statsLoading ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {Array.from({ length: 4 }).map((_, i) => <AppleSkeleton key={i} variant="card" />)}
        </div>
      ) : statsError ? (
        <StatusDisplay variant="error" title={t("common.networkError")} description={statsError.message} onAction={() => overview.refetch()} />
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <MemoizedKpiStatCard
            testId="kpi-total-cost"
            title={t("dashboard.totalCost")}
            value={formatCurrency(overviewData?.total_cost_rmb ?? 0)}
            icon={DollarSign}
            color="var(--accent-blue)"
            trend={trendLabel}
          />
          <MemoizedKpiStatCard
            testId="kpi-sessions"
            title={t("dashboard.totalSessions")}
            value={overviewData?.total_sessions != null ? overviewData.total_sessions.toLocaleString() : "0"}
            icon={MessageSquare}
            color="#5856d6"
          />
          <MemoizedKpiStatCard
            testId="kpi-tokens"
            title={t("dashboard.totalTokens")}
            value={overviewData?.total_tokens != null ? formatTokens(overviewData.total_tokens) : "0"}
            icon={Hash}
            color="var(--accent-purple)"
          />
          <MemoizedKpiStatCard
            testId="kpi-efficiency"
            title={t("dashboard.avgEfficiency")}
            value={overviewData?.avg_tokens_per_rmb != null ? `${overviewData.avg_tokens_per_rmb.toFixed(0)}` : "0"}
            subtitle={t("dashboard.tokensPerRMB")}
            icon={Zap}
            color="var(--accent-green)"
          />
        </div>
      )}

      {/* ── 图表行：费用趋势 (8/12) + 模型分布 (4/12) ── */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2">
          <CostTrendChart
            data={trends.data}
            loading={trends.isLoading}
            error={trends.error}
            onRetry={() => trends.refetch()}
          />
        </div>
        <ModelDistributionChart
          data={distribution.data}
          loading={distribution.isLoading}
          error={distribution.error}
          onRetry={() => distribution.refetch()}
        />
      </div>

      {/* ── 预算概览：3 列进度条卡片 ── */}
      <AppleCard variant="flush">
        <div className="p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-[17px] font-semibold tracking-[-0.01em]" style={{ color: "var(--text-primary)" }}>
              {t("dashboard.budgetOverview")}
            </h3>
            {budgets.data?.length != null && budgets.data.length > 0 && (
              <span className="text-[12px]" style={{ color: "var(--text-tertiary)" }}>
                {budgets.data.length} 个预算
              </span>
            )}
          </div>

          {budgets.isLoading ? (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
              {Array.from({ length: 3 }).map((_, i) => <AppleSkeleton key={i} variant="card" />)}
            </div>
          ) : budgets.error ? (
            <StatusDisplay variant="error" title={t("common.networkError")} description={budgets.error.message} onAction={() => budgets.refetch()} />
          ) : !budgets.data?.length ? (
            <div className="py-8 text-center">
              <p className="text-[12px]" style={{ color: "var(--text-tertiary)" }}>{t("budgets.noBudgets")}</p>
            </div>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
              {budgets.data.slice(0, 6).map((b) => (
                <BudgetProgressBar
                  key={b.id}
                  name={b.name}
                  projectName={b.project_name}
                  spent={b.current_spend_rmb}
                  limit={b.monthly_limit_rmb}
                  spendPct={b.spend_pct}
                  status={b.status}
                />
              ))}
            </div>
          )}
        </div>
      </AppleCard>

      {/* ── 底部洞察行：3 个卡片 ── */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <AppleCard variant="compact">
          <div className="flex items-center gap-2 mb-3">
            <div className="size-8 rounded-lg flex items-center justify-center" style={{
              background: anomalySummary.data?.has_severe_anomalies
                ? "rgba(255,69,58,0.12)"
                : anomalySummary.data?.has_anomalies
                  ? "rgba(255,149,0,0.12)"
                  : "rgba(48,209,88,0.12)"
            }}>
              <AlertTriangle className="size-4" style={{
                color: anomalySummary.data?.has_severe_anomalies
                  ? "var(--accent-red)"
                  : anomalySummary.data?.has_anomalies
                    ? "var(--accent-orange)"
                    : "var(--accent-green)"
              }} strokeWidth={1.75} />
            </div>
            <h3 className="text-[17px] font-semibold tracking-[-0.01em]" style={{ color: "var(--text-primary)" }}>异常检测</h3>
            {anomalySummary.data && anomalySummary.data.total_count > 0 && (
              <span className="ml-auto text-xs font-medium px-2 py-0.5 rounded-full" style={{
                background: anomalySummary.data.has_severe_anomalies
                  ? "rgba(255,69,58,0.15)"
                  : "rgba(255,149,0,0.15)",
                color: anomalySummary.data.has_severe_anomalies
                  ? "var(--accent-red)"
                  : "var(--accent-orange)"
              }}>
                {anomalySummary.data.total_count}
              </span>
            )}
          </div>

          {anomalySummary.isLoading ? (
            <div className="space-y-2">
              <AppleSkeleton variant="text" />
              <AppleSkeleton variant="text" />
            </div>
          ) : anomalySummary.error ? (
            <p className="text-[14px]" style={{ color: "var(--text-tertiary)" }}>
              加载异常数据失败
            </p>
          ) : !anomalySummary.data?.has_anomalies ? (
            <p className="text-[14px]" style={{ color: "var(--text-tertiary)" }}>
              {anomalySummary.data?.summary || "暂无异常，系统运行正常"}
            </p>
          ) : (
            <div className="space-y-3">
              <p className="text-[14px]" style={{ color: "var(--text-secondary)" }}>
                {anomalySummary.data.summary}
              </p>

              {anomalySummary.data.display_anomalies?.slice(0, 2).map((anomaly, idx) => (
                <div key={idx} className="p-2 rounded-lg" style={{
                  background: anomaly.severity === "severe"
                    ? "rgba(255,69,58,0.08)"
                    : "rgba(255,149,0,0.08)"
                }}>
                  <div className="flex items-center justify-between mb-1">
                    <span className="text-xs font-medium" style={{
                      color: anomaly.severity === "severe"
                        ? "var(--accent-red)"
                        : "var(--accent-orange)"
                    }}>
                      {anomaly.date}
                    </span>
                    <AppleBadge variant={anomaly.severity === "severe" ? "danger" : "warning"}>
                      {anomaly.severity === "severe" ? "严重" : "中等"}
                    </AppleBadge>
                  </div>
                  <p className="text-[13px]" style={{ color: "var(--text-primary)" }}>
                    {anomaly.title}
                  </p>
                  {anomaly.contributors?.length > 0 && (
                    <div className="mt-1 text-[12px]" style={{ color: "var(--text-tertiary)" }}>
                      主要贡献: {anomaly.contributors.map(c => `${c.project}/${c.model}`).join(", ")}
                    </div>
                  )}
                </div>
              ))}

              <Link to="/analytics" state={{ activeTab: "anomalies" }}>
                <AppleButton variant="secondary" size="sm" className="w-full mt-1">
                  查看全部异常 →
                </AppleButton>
              </Link>
            </div>
          )}
        </AppleCard>

        <AppleCard variant="compact">
          <div className="flex items-center gap-2 mb-3">
            <div className="size-8 rounded-lg flex items-center justify-center" style={{ background: "rgba(10,132,255,0.12)" }}>
              <PieChart className="size-4" style={{ color: "var(--accent-blue)" }} strokeWidth={1.75} />
            </div>
            <h3 className="text-[17px] font-semibold tracking-[-0.01em]" style={{ color: "var(--text-primary)" }}>成本归因</h3>
          </div>
          {distribution.data && distribution.data.length > 0 ? (
            <div className="space-y-2">
              {distribution.data.slice(0, 3).map((d, i) => (
                <div key={i} className="flex items-center justify-between">
                  <span className="text-[14px] truncate max-w-[60%]" style={{ color: "var(--text-secondary)" }}>{d.model}</span>
                  <span className="text-[14px] font-medium tabular-nums" style={{ color: "var(--text-primary)" }}>{formatCurrency(d.total_cost)}</span>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-[14px]" style={{ color: "var(--text-tertiary)" }}>暂无数据</p>
          )}
        </AppleCard>

        <AppleCard variant="compact">
          <div className="flex items-center gap-2 mb-3">
            <div className="size-8 rounded-lg flex items-center justify-center" style={{ background: "rgba(48,209,88,0.12)" }}>
              <Lightbulb className="size-4" style={{ color: "var(--accent-green)" }} strokeWidth={1.75} />
            </div>
            <h3 className="text-[17px] font-semibold tracking-[-0.01em]" style={{ color: "var(--text-primary)" }}>优化建议</h3>
          </div>
          <p className="text-[14px]" style={{ color: "var(--text-tertiary)" }}>前往优化页面查看自动化规则和成本节省建议</p>
        </AppleCard>
      </div>
    </motion.div>
  );
}
