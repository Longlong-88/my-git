import { useState } from "react";
import { useTranslation } from "react-i18next";
import { motion } from "framer-motion";
import { Route, Zap, BarChart3, Play, Lightbulb } from "lucide-react";
import { PageMeta } from "@/components/page-meta";
import { AppleCard } from "@/components/ui/apple-card";
import { AppleButton } from "@/components/ui/apple-button";
import { AppleInput } from "@/components/ui/apple-input";
import { AppleBadge } from "@/components/ui/apple-badge";
import { AppleTabs } from "@/components/ui/apple-tabs";
import { AppleSkeleton } from "@/components/ui/apple-skeleton";
import { StatusDisplay } from "@/components/status-display";
import {
  useRouterLog,
  useRoutingStats,
  useScoreComplexity,
  useRouteMutation,
} from "@/hooks/use-model-router";

// ── 统计卡片 ────────────────────────────────────────────────────────────────────

function StatsCards({ stats }: { stats: NonNullable<ReturnType<typeof useRoutingStats>["data"]> }) {
  const { t } = useTranslation();

  if (stats.total_routing_decisions === 0) {
    return (
      <StatusDisplay
        variant="empty"
        description={t("routing.statsEmpty")}
        className="py-10"
      />
    );
  }

  const cards = [
    { label: t("routing.totalDecisions"), value: stats.total_routing_decisions, icon: BarChart3, color: "var(--brand-accent)" },
    { label: t("routing.modelsUsed"), value: stats.by_model.length, icon: Route, color: "#5856d6" },
    { label: t("routing.potentialSavings"), value: `¥${stats.potential_savings_rmb.toFixed(4)}`, icon: Zap, color: "var(--color-success)" },
    { label: t("routing.cheapestModel"), value: stats.by_model[0]?.model ?? "--", icon: BarChart3, color: "var(--color-warning)" },
  ];

  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
      {cards.map((c, i) => (
        <motion.div
          key={c.label}
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.3, delay: i * 0.06, ease: [0.25, 0.1, 0.25, 1] }}
        >
          <AppleCard className="p-4 space-y-1">
            <div className="flex items-center justify-between">
              <p className="text-caption" style={{ color: "var(--text-secondary)" }}>{c.label}</p>
              <c.icon className="size-4" style={{ color: c.color }} />
            </div>
            <p className="text-title2 font-bold tabular-nums" style={{ color: "var(--text-primary)" }}>
              {c.value}
            </p>
          </AppleCard>
        </motion.div>
      ))}
    </div>
  );
}

// ── 复杂度测试器 ────────────────────────────────────────────────────────────────

function ComplexityTester() {
  const { t } = useTranslation();
  const [prompt, setPrompt] = useState("");
  const [toolCount, setToolCount] = useState(0);
  const scoreMutation = useScoreComplexity();
  const routeMutation = useRouteMutation();

  const result = scoreMutation.data;
  const routeResult = routeMutation.data;

  return (
    <AppleCard className="p-5 space-y-4">
      <h3 className="text-title2 flex items-center gap-2" style={{ color: "var(--text-primary)" }}>
        <Zap className="size-4" style={{ color: "var(--brand-accent)" }} />
        {t("routing.tester")}
      </h3>
      <div className="space-y-3">
        <textarea
          rows={4}
          placeholder={t("routing.promptPlaceholder")}
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          className="w-full rounded-[10px] px-3 py-2 text-body resize-y transition-colors outline-none"
          style={{ background: "var(--bg-surface-2)", color: "var(--text-primary)", border: "1px solid var(--border-subtle)" }}
        />
        <div className="flex items-center gap-3">
          <label className="text-caption" style={{ color: "var(--text-secondary)" }}>
            {t("routing.toolCountLabel")}
          </label>
          <AppleInput
            type="number"
            value={toolCount}
            onChange={(e) => setToolCount(Number((e.target as HTMLInputElement).value))}
            className="w-24"
          />
          <AppleButton
            size="sm"
            onClick={() => scoreMutation.mutate({ prompt_text: prompt, tool_count: toolCount })}
            disabled={!prompt || scoreMutation.isPending}
          >
            <Play className="size-4 mr-1" />
            {t("routing.scoreBtn")}
          </AppleButton>
        </div>
      </div>
      {result && (
        <div className="grid gap-2 sm:grid-cols-3 text-body">
          <div>
            <span style={{ color: "var(--text-tertiary)" }}>{t("routing.complexityScore")}:</span>{" "}
            <span className="font-mono font-semibold" style={{ color: "var(--text-primary)" }}>
              {result.complexity_score.toFixed(4)}
            </span>
          </div>
          <div>
            <span style={{ color: "var(--text-tertiary)" }}>{t("routing.estimatedTokens")}:</span>{" "}
            <span className="font-mono" style={{ color: "var(--text-primary)" }}>{result.estimated_tokens}</span>
          </div>
          <div>
            <span style={{ color: "var(--text-tertiary)" }}>{t("routing.toolFactor")}:</span>{" "}
            <span className="font-mono" style={{ color: "var(--text-primary)" }}>{result.tool_factor.toFixed(4)}</span>
          </div>
        </div>
      )}
      {result && (
        <AppleButton
          size="sm" variant="secondary"
          onClick={() => routeMutation.mutate({ session_id: `test-${Date.now()}`, prompt_text: prompt, tool_count: toolCount })}
          disabled={routeMutation.isPending}
        >
          <Route className="size-4 mr-1" />
          {t("routing.routeBtn")}
        </AppleButton>
      )}
      {routeResult && (
        <div className="rounded-lg p-3 text-body space-y-1" style={{ background: "var(--color-success)08", border: "1px solid var(--color-success)20" }}>
          <p>
            <span style={{ color: "var(--text-secondary)" }}>{t("routing.recommendedModel")}:</span>{" "}
            <AppleBadge variant="info">{routeResult.model}</AppleBadge>
          </p>
          <p className="text-caption" style={{ color: "var(--text-tertiary)" }}>{routeResult.reason}</p>
        </div>
      )}
    </AppleCard>
  );
}

// ── 路由日志表格 ────────────────────────────────────────────────────────────────

function RouterLogTable() {
  const { t } = useTranslation();
  const { data, isLoading, error } = useRouterLog(100);

  if (isLoading) return <AppleSkeleton variant="text" lines={6} />;
  if (error) return <StatusDisplay variant="error" description={t("common.networkError")} />;
  if (!data?.length) return <StatusDisplay variant="empty" description={t("routing.noLogs")} />;

  return (
    <AppleCard noPadding className="overflow-hidden overflow-x-auto">
      <table className="w-full text-xs">
        <thead>
          <tr style={{ borderBottom: "1px solid var(--border-color)" }}>
            <th className="px-3 py-2 text-left text-caption" style={{ color: "var(--text-tertiary)" }}>{t("routing.time")}</th>
            <th className="px-3 py-2 text-left text-caption" style={{ color: "var(--text-tertiary)" }}>{t("routing.session")}</th>
            <th className="px-3 py-2 text-left text-caption" style={{ color: "var(--text-tertiary)" }}>{t("routing.promptSnippet")}</th>
            <th className="px-3 py-2 text-right text-caption" style={{ color: "var(--text-tertiary)" }}>{t("routing.score")}</th>
            <th className="px-3 py-2 text-left text-caption" style={{ color: "var(--text-tertiary)" }}>{t("routing.model")}</th>
            <th className="px-3 py-2 text-right text-caption" style={{ color: "var(--text-tertiary)" }}>{t("routing.savings")}</th>
          </tr>
        </thead>
        <tbody>
          {data.map((entry) => (
            <tr key={entry.id} className="hover:bg-[var(--secondary)]/40 transition-colors" style={{ borderTop: "1px solid var(--border-color)" }}>
              <td className="px-3 py-2 tabular-nums" style={{ color: "var(--text-tertiary)" }}>{entry.routed_at?.slice(0, 16) ?? "--"}</td>
              <td className="px-3 py-2 font-mono">{entry.session_id?.slice(0, 12) ?? "--"}</td>
              <td className="px-3 py-2 max-w-[220px] truncate">{entry.prompt_snippet ?? "--"}</td>
              <td className="px-3 py-2 text-right font-mono tabular-nums">{entry.complexity_score?.toFixed(3) ?? "--"}</td>
              <td className="px-3 py-2"><AppleBadge variant="info">{entry.selected_model ?? "--"}</AppleBadge></td>
              <td className="px-3 py-2 text-right font-mono tabular-nums" style={{ color: "var(--color-success)" }}>
                {entry.would_have_cost_rmb_if_v4 != null && entry.actual_estimated_cost_rmb != null
                  ? `¥${(entry.would_have_cost_rmb_if_v4 - entry.actual_estimated_cost_rmb).toFixed(6)}`
                  : "--"}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </AppleCard>
  );
}

// ── 模型分布 ────────────────────────────────────────────────────────────────────

function ModelBreakdown({ stats }: { stats: NonNullable<ReturnType<typeof useRoutingStats>["data"]> }) {
  const { t } = useTranslation();
  if (!stats.by_model.length) return <StatusDisplay variant="empty" description={t("routing.noData")} />;
  const maxCount = Math.max(...stats.by_model.map((m) => m.count), 1);
  return (
    <AppleCard className="p-5 space-y-3">
      <h3 className="text-title2 flex items-center gap-2" style={{ color: "var(--text-primary)" }}>
        <BarChart3 className="size-4" style={{ color: "var(--brand-accent)" }} />
        {t("routing.modelBreakdown")}
      </h3>
      <div className="space-y-2">
        {stats.by_model.map((m) => (
          <div key={m.model} className="space-y-1">
            <div className="flex justify-between text-caption">
              <span style={{ color: "var(--text-primary)" }}><AppleBadge variant="info">{m.model}</AppleBadge></span>
              <span style={{ color: "var(--text-tertiary)" }}>
                {m.count} {t("routing.decisions")} · ¥{m.actual_cost.toFixed(4)}
              </span>
            </div>
            <div className="h-2 rounded-full" style={{ background: "var(--secondary)" }}>
              <div
                className="h-full rounded-full bg-gradient-to-r from-[var(--brand-accent)] to-[#5856d6]"
                style={{ width: `${(m.count / maxCount) * 100}%` }}
              />
            </div>
          </div>
        ))}
      </div>
    </AppleCard>
  );
}

// ── 路由页面 ────────────────────────────────────────────────────────────────────

export default function RoutingPage() {
  const { t } = useTranslation();
  const stats = useRoutingStats();
  const [tab, setTab] = useState("log");

  return (
    <motion.div
      className="space-y-4"
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.2, ease: [0.25, 0.1, 0.25, 1] }}
    >
      <PageMeta titleKey="pageTitle.routing" />

      {/* ── 页面标题 ── */}
      <div>
        <h1 className="text-display" style={{ color: "var(--text-primary)" }}>
          {t("routing.title")}
        </h1>
        <p className="text-body mt-1" style={{ color: "var(--text-tertiary)" }}>
          {t("routing.description")}
        </p>
      </div>

      {/* ── 智能路由提示条 ── */}
      <AppleCard
        className="p-4 flex items-start gap-3"
        style={{ background: "var(--brand-accent)06", border: "1px solid var(--brand-accent)18" }}
      >
        <Lightbulb className="size-5 shrink-0 mt-0.5" style={{ color: "var(--brand-accent)" }} />
        <div>
          <p className="text-body font-medium" style={{ color: "var(--text-primary)" }}>
            {t("routing.infoBannerTitle")}
          </p>
          <p className="text-caption mt-0.5" style={{ color: "var(--text-secondary)" }}>
            {t("routing.infoBannerDesc")}
          </p>
        </div>
      </AppleCard>

      {stats.isLoading ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <motion.div
              key={i}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.3, delay: i * 0.06, ease: [0.25, 0.1, 0.25, 1] }}
            >
              <AppleSkeleton variant="card" />
            </motion.div>
          ))}
        </div>
      ) : stats.error ? (
        <StatusDisplay variant="error" description={t("common.networkError")} />
      ) : stats.data ? (
        <>
          <StatsCards stats={stats.data} />
          <div className="grid gap-4 lg:grid-cols-3">
            <div className="lg:col-span-2">
              <ModelBreakdown stats={stats.data} />
            </div>
            <ComplexityTester />
          </div>
        </>
      ) : null}

      <AppleTabs
        value={tab}
        onValueChange={setTab}
        tabs={[
          { value: "log", label: t("routing.log"), content: <RouterLogTable /> },
          {
            value: "config",
            label: t("routing.config"),
            content: (
              <AppleCard className="p-5 space-y-3">
                <h3 className="text-title2" style={{ color: "var(--text-primary)" }}>{t("routing.configTitle")}</h3>
                <p className="text-caption" style={{ color: "var(--text-tertiary)" }}>{t("routing.configHint")}</p>
                <div className="grid gap-2 sm:grid-cols-3 text-body">
                  {[
                    { label: t("routing.localThreshold"), threshold: "0.30", model: "deepseek-8b-local", color: "var(--color-success)" },
                    { label: t("routing.flashThreshold"), threshold: "0.70", model: "deepseek-v4-flash", color: "var(--color-warning)" },
                    { label: t("routing.proThreshold"), threshold: "> 0.70", model: "deepseek-v4-pro", color: "var(--brand-accent)" },
                  ].map((item) => (
                    <div key={item.label} className="rounded-lg p-3" style={{ border: "1px solid var(--border-color)" }}>
                      <p className="text-caption" style={{ color: "var(--text-secondary)" }}>{item.label}</p>
                      <p className="font-mono text-title1" style={{ color: item.color }}>{item.threshold}</p>
                      <p className="text-caption" style={{ color: "var(--text-tertiary)" }}>{item.model}</p>
                    </div>
                  ))}
                </div>
              </AppleCard>
            ),
          },
        ]}
      />
    </motion.div>
  );
}
