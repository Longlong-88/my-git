import { useTranslation } from "react-i18next";
import { motion } from "framer-motion";
import {
  useOverview,
  useDailyTrends,
  useModelDistribution,
  useBudgets,
} from "@/hooks/use-dashboard";
import { StatsCard } from "@/components/stats-card";
import { PageHeader } from "@/components/page-header";
import { StatusDisplay } from "@/components/status-display";
import { PageMeta } from "@/components/page-meta";
import { GlassSkeleton } from "@/components/ui/glass-skeleton";
import { CostTrendChart } from "@/components/charts/cost-trend-chart";
import { ModelDistributionChart } from "@/components/charts/model-distribution-chart";
import { BudgetGauge } from "@/components/charts/budget-gauge";
import { formatCurrency, formatTokens, formatPercentage } from "@/lib/format";
import { fadeInUp, staggerContainer } from "@/lib/animation";
import { DollarSign, MessageSquare, Hash, Zap, Database } from "lucide-react";

export default function DashboardPage() {
  const { t } = useTranslation();
  const overview = useOverview();
  const trends = useDailyTrends();
  const distribution = useModelDistribution();
  const budgets = useBudgets();

  const statsLoading = overview.isLoading;
  const statsError = overview.error;

  return (
    <motion.div
      className="space-y-6"
      variants={staggerContainer()}
      initial="initial"
      animate="animate"
    >
      <PageMeta titleKey="pageTitle.dashboard" />
      <motion.div variants={fadeInUp}>
        <PageHeader
          title={t("dashboard.title")}
          description={t("dashboard.description")}
        />
      </motion.div>

      {/* Stats Cards Row */}
      <motion.div variants={fadeInUp}>
        {statsLoading ? (
          <div className="grid grid-cols-1 md:grid-cols-3 xl:grid-cols-5 gap-4">
            {Array.from({ length: 5 }).map((_, i) => (
              <GlassSkeleton key={i} variant="card" />
            ))}
          </div>
        ) : statsError ? (
          <StatusDisplay
            variant="error"
            title={t("common.networkError")}
            description={statsError.message}
            onAction={() => overview.refetch()}
          />
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-3 xl:grid-cols-5 gap-4">
            <StatsCard
              testId="kpi-total-cost"
              title={t("dashboard.totalCost")}
              value={formatCurrency(overview.data?.total_cost_rmb ?? 0)}
              icon={<DollarSign className="size-4 text-[var(--brand-accent)]" />}
              accentColor="default"
            />
            <StatsCard
              testId="kpi-sessions"
              title={t("dashboard.totalSessions")}
              value={overview.data?.total_sessions != null
                ? overview.data.total_sessions.toLocaleString()
                : "0"}
              icon={<MessageSquare className="size-4 text-[var(--brand-accent)]" />}
              accentColor="blue"
            />
            <StatsCard
              testId="kpi-tokens"
              title={t("dashboard.totalTokens")}
              value={overview.data?.total_tokens != null
                ? formatTokens(overview.data.total_tokens)
                : "0"}
              icon={<Hash className="size-4 text-purple-500" />}
              accentColor="purple"
            />
            <StatsCard
              testId="kpi-efficiency"
              title={t("dashboard.avgEfficiency")}
              value={overview.data?.avg_tokens_per_rmb != null
                ? overview.data.avg_tokens_per_rmb.toFixed(0)
                : "0"}
              icon={<Zap className="size-4 text-[var(--color-success)]" />}
              accentColor="green"
              changeLabel={t("dashboard.vsLastPeriod")}
            />
            <StatsCard
              testId="kpi-cache-hit"
              title={t("dashboard.cacheHitRate")}
              value={overview.data?.cache_hit_rate != null
                ? formatPercentage(overview.data.cache_hit_rate)
                : "0%"}
              icon={<Database className="size-4 text-[var(--color-warning)]" />}
              accentColor="orange"
              changeLabel={t("dashboard.vsLastPeriod")}
            />
          </div>
        )}
      </motion.div>

      {/* Charts Row */}
      <motion.div
        variants={fadeInUp}
        className="grid grid-cols-1 lg:grid-cols-2 gap-6"
      >
        <CostTrendChart
          data={trends.data}
          loading={trends.isLoading}
          error={trends.error}
          onRetry={() => trends.refetch()}
        />
        <ModelDistributionChart
          data={distribution.data}
          loading={distribution.isLoading}
          error={distribution.error}
          onRetry={() => distribution.refetch()}
        />
      </motion.div>

      {/* Budget Overview */}
      <motion.div variants={fadeInUp}>
        <h3 className="text-sm font-medium text-muted-foreground mb-3">
          {t("dashboard.budgetOverview")}
        </h3>
        {budgets.isLoading ? (
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
            {Array.from({ length: 3 }).map((_, i) => (
              <GlassSkeleton key={i} variant="card" />
            ))}
          </div>
        ) : budgets.error ? (
          <StatusDisplay
            variant="error"
            title={t("common.networkError")}
            description={budgets.error.message}
            onAction={() => budgets.refetch()}
          />
        ) : !budgets.data?.length ? (
          <StatusDisplay variant="empty" />
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
            {budgets.data.slice(0, 6).map((b) => (
              <BudgetGauge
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
      </motion.div>
    </motion.div>
  );
}
