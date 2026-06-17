import { useState } from "react";
import { useTranslation } from "react-i18next";
import {
  Route,
  Zap,
  BarChart3,
  Play,
} from "lucide-react";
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
  useRouterLog,
  useRoutingStats,
  useScoreComplexity,
  useRouteMutation,
} from "@/hooks/use-model-router";

function StatsCards({ stats }: { stats: NonNullable<ReturnType<typeof useRoutingStats>["data"]> }) {
  const { t } = useTranslation();
  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
      <GlassCard className="p-4 space-y-1">
        <p className="text-xs text-muted-foreground">{t("routing.totalDecisions")}</p>
        <p className="text-2xl font-semibold">{stats.total_routing_decisions}</p>
      </GlassCard>
      <GlassCard className="p-4 space-y-1">
        <p className="text-xs text-muted-foreground">{t("routing.modelsUsed")}</p>
        <p className="text-2xl font-semibold">{stats.by_model.length}</p>
      </GlassCard>
      <GlassCard className="p-4 space-y-1">
        <p className="text-xs text-muted-foreground">{t("routing.potentialSavings")}</p>
        <p className="text-2xl font-semibold text-emerald-400">
          ¥{stats.potential_savings_rmb.toFixed(4)}
        </p>
      </GlassCard>
      <GlassCard className="p-4 space-y-1">
        <p className="text-xs text-muted-foreground">{t("routing.cheapestModel")}</p>
        <p className="text-2xl font-semibold">
          {stats.by_model[0]?.model ?? "--"}
        </p>
      </GlassCard>
    </div>
  );
}

function ComplexityTester() {
  const { t } = useTranslation();
  const [prompt, setPrompt] = useState("");
  const [toolCount, setToolCount] = useState(0);
  const scoreMutation = useScoreComplexity();
  const routeMutation = useRouteMutation();

  const result = scoreMutation.data;
  const routeResult = routeMutation.data;

  return (
    <GlassCard className="p-5 space-y-4">
      <h3 className="text-sm font-medium flex items-center gap-2">
        <Zap className="size-4" />
        {t("routing.tester")}
      </h3>
      <div className="space-y-3">
        <textarea
          rows={4}
          placeholder={t("routing.promptPlaceholder")}
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          className="w-full rounded-lg border border-white/10 bg-[var(--glass-bg)] backdrop-blur-md px-3 py-2 text-sm placeholder:text-muted-foreground focus-visible:border-[var(--brand-accent)] focus-visible:ring-1 focus-visible:ring-[var(--brand-accent)]/20 outline-none transition-colors resize-y"
        />
        <div className="flex items-center gap-3">
          <label className="text-xs text-muted-foreground">
            {t("routing.toolCountLabel")}
          </label>
          <GlassInput
            type="number"
            value={toolCount}
            onChange={(e) =>
              setToolCount(Number((e.target as HTMLInputElement).value))
            }
            className="w-24"
          />
          <GlassButton
            size="sm"
            onClick={() => scoreMutation.mutate({ prompt_text: prompt, tool_count: toolCount })}
            disabled={!prompt || scoreMutation.isPending}
          >
            <Play className="size-4 mr-1" />
            {t("routing.scoreBtn")}
          </GlassButton>
        </div>
      </div>
      {result && (
        <div className="grid gap-2 sm:grid-cols-3 text-sm">
          <div>
            <span className="text-muted-foreground">{t("routing.complexityScore")}:</span>{" "}
            <span className="font-mono font-semibold">
              {result.complexity_score.toFixed(4)}
            </span>
          </div>
          <div>
            <span className="text-muted-foreground">{t("routing.estimatedTokens")}:</span>{" "}
            <span className="font-mono">{result.estimated_tokens}</span>
          </div>
          <div>
            <span className="text-muted-foreground">{t("routing.toolFactor")}:</span>{" "}
            <span className="font-mono">{result.tool_factor.toFixed(4)}</span>
          </div>
        </div>
      )}
      {result && (
        <GlassButton
          size="sm"
          glassVariant="outlined"
          onClick={() =>
            routeMutation.mutate({
              session_id: `test-${Date.now()}`,
              prompt_text: prompt,
              tool_count: toolCount,
            })
          }
          disabled={routeMutation.isPending}
        >
          <Route className="size-4 mr-1" />
          {t("routing.routeBtn")}
        </GlassButton>
      )}
      {routeResult && (
        <div className="rounded-lg border border-emerald-500/20 bg-emerald-500/5 p-3 text-sm space-y-1">
          <p>
            <span className="text-muted-foreground">{t("routing.recommendedModel")}:</span>{" "}
            <GlassBadge variant="info">{routeResult.model}</GlassBadge>
          </p>
          <p className="text-xs text-muted-foreground">{routeResult.reason}</p>
        </div>
      )}
    </GlassCard>
  );
}

function RouterLogTable() {
  const { t } = useTranslation();
  const { data, isLoading, error } = useRouterLog(100);

  if (isLoading) return <GlassSkeleton variant="text" lines={6} />;
  if (error)
    return <StatusDisplay variant="error" description={t("common.networkError")} />;
  if (!data?.length)
    return <StatusDisplay variant="empty" description={t("routing.noLogs")} />;

  return (
    <div className="overflow-x-auto rounded-xl border border-white/10">
      <table className="w-full text-xs">
        <thead className="bg-white/5 text-muted-foreground">
          <tr>
            <th className="px-3 py-2 text-left">{t("routing.time")}</th>
            <th className="px-3 py-2 text-left">{t("routing.session")}</th>
            <th className="px-3 py-2 text-left">{t("routing.promptSnippet")}</th>
            <th className="px-3 py-2 text-right">{t("routing.score")}</th>
            <th className="px-3 py-2 text-left">{t("routing.model")}</th>
            <th className="px-3 py-2 text-right">{t("routing.savings")}</th>
          </tr>
        </thead>
        <tbody>
          {data.map((entry) => (
            <tr
              key={entry.id}
              className="border-t border-white/5 hover:bg-white/5"
            >
              <td className="px-3 py-2 text-muted-foreground">
                {entry.routed_at?.slice(0, 16) ?? "--"}
              </td>
              <td className="px-3 py-2 font-mono">
                {entry.session_id?.slice(0, 12) ?? "--"}
              </td>
              <td className="px-3 py-2 max-w-[220px] truncate">
                {entry.prompt_snippet ?? "--"}
              </td>
              <td className="px-3 py-2 text-right font-mono">
                {entry.complexity_score?.toFixed(3) ?? "--"}
              </td>
              <td className="px-3 py-2">
                <GlassBadge variant="info">
                  {entry.selected_model ?? "--"}
                </GlassBadge>
              </td>
              <td className="px-3 py-2 text-right font-mono text-emerald-400">
                {entry.would_have_cost_rmb_if_v4 != null &&
                entry.actual_estimated_cost_rmb != null
                  ? `¥${(
                      entry.would_have_cost_rmb_if_v4 -
                      entry.actual_estimated_cost_rmb
                    ).toFixed(6)}`
                  : "--"}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function ModelBreakdown({
  stats,
}: {
  stats: NonNullable<ReturnType<typeof useRoutingStats>["data"]>;
}) {
  const { t } = useTranslation();
  if (!stats.by_model.length) {
    return (
      <StatusDisplay variant="empty" description={t("routing.noData")} />
    );
  }
  const maxCount = Math.max(...stats.by_model.map((m) => m.count), 1);
  return (
    <GlassCard className="p-5 space-y-3">
      <h3 className="text-sm font-medium flex items-center gap-2">
        <BarChart3 className="size-4" />
        {t("routing.modelBreakdown")}
      </h3>
      <div className="space-y-2">
        {stats.by_model.map((m) => (
          <div key={m.model} className="space-y-1">
            <div className="flex justify-between text-xs">
              <span>{m.model}</span>
              <span className="text-muted-foreground">
                {m.count} {t("routing.decisions")} · ¥{m.actual_cost.toFixed(4)}
              </span>
            </div>
            <div className="h-1.5 rounded-full bg-white/10">
              <div
                className="h-full rounded-full bg-gradient-to-r from-indigo-500 to-purple-500"
                style={{
                  width: `${(m.count / maxCount) * 100}%`,
                }}
              />
            </div>
          </div>
        ))}
      </div>
    </GlassCard>
  );
}

export default function RoutingPage() {
  const { t } = useTranslation();
  const stats = useRoutingStats();
  const [tab, setTab] = useState("log");

  return (
    <div className="space-y-6">
      <PageMeta titleKey="pageTitle.routing" />
      <PageHeader
        title={t("routing.title")}
        description={t("routing.description")}
      />

      {stats.isLoading ? (
        <GlassSkeleton variant="text" lines={4} />
      ) : stats.error ? (
        <StatusDisplay variant="error" description={t("common.networkError")} />
      ) : stats.data ? (
        <>
          <StatsCards stats={stats.data} />
          <div className="grid gap-6 lg:grid-cols-3">
            <div className="lg:col-span-2">
              <ModelBreakdown stats={stats.data} />
            </div>
            <ComplexityTester />
          </div>
        </>
      ) : null}

      <GlassTabs
        value={tab}
        onValueChange={setTab}
        tabs={[
          { value: "log", label: t("routing.log"), content: <RouterLogTable /> },
          {
            value: "config",
            label: t("routing.config"),
            content: (
              <GlassCard className="p-5 space-y-3">
                <h3 className="text-sm font-medium">{t("routing.configTitle")}</h3>
                <p className="text-xs text-muted-foreground">
                  {t("routing.configHint")}
                </p>
                <div className="grid gap-2 sm:grid-cols-3 text-sm">
                  <div className="rounded-lg border border-white/10 p-3">
                    <p className="text-xs text-muted-foreground">{t("routing.localThreshold")}</p>
                    <p className="font-mono text-lg">0.30</p>
                    <p className="text-xs text-muted-foreground">deepseek-8b-local</p>
                  </div>
                  <div className="rounded-lg border border-white/10 p-3">
                    <p className="text-xs text-muted-foreground">{t("routing.flashThreshold")}</p>
                    <p className="font-mono text-lg">0.70</p>
                    <p className="text-xs text-muted-foreground">deepseek-v4-flash</p>
                  </div>
                  <div className="rounded-lg border border-white/10 p-3">
                    <p className="text-xs text-muted-foreground">{t("routing.proThreshold")}</p>
                    <p className="font-mono text-lg">&gt; 0.70</p>
                    <p className="text-xs text-muted-foreground">deepseek-v4-pro</p>
                  </div>
                </div>
              </GlassCard>
            ),
          },
        ]}
      />
    </div>
  );
}
