import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import {
  useAgentStatus,
  useAgentStats,
  useAgentPlans,
  useAgentHistory,
} from "@/hooks/use-agent";
import { agentApi } from "@/services/api";
import { PageHeader } from "@/components/page-header";
import { PageMeta } from "@/components/page-meta";
import { GlassCard } from "@/components/ui/glass-card";
import { GlassButton } from "@/components/ui/glass-button";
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
import { formatCurrency, formatDate } from "@/lib/format";
import { cn } from "@/lib/utils";
import type { AgentStatusResponse, AgentStatsResponse, AgentPlanItem, AgentExecutionItem } from "@/types/api";
import {
  Play, RefreshCw, Zap, CheckCircle2, Clock, Loader2,
  TrendingUp, Activity,
} from "lucide-react";

export default function AgentPage() {
  const { t } = useTranslation();
  const queryClient = useQueryClient();

  const [planFilter, setPlanFilter] = useState("");
  const [llmProvider, setLlmProvider] = useState("openai");

  const status = useAgentStatus();
  const stats = useAgentStats();
  const plans = useAgentPlans(planFilter || undefined);
  const history = useAgentHistory();

  const analyzeMutation = useMutation({
    mutationFn: () => agentApi.analyze({ use_llm: true, llm_provider: llmProvider }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["agentPlans"] });
      queryClient.invalidateQueries({ queryKey: ["agentStatus"] });
    },
  });

  const executeMutation = useMutation({
    mutationFn: ({ planId, actionIds }: { planId: number; actionIds: number[] }) =>
      agentApi.execute(planId, { action_ids: actionIds, dry_run: false }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["agentPlans"] });
      queryClient.invalidateQueries({ queryKey: ["agentHistory"] });
      queryClient.invalidateQueries({ queryKey: ["agentStats"] });
    },
  });

  const st = status.data as AgentStatusResponse | undefined;
  const sts = stats.data as AgentStatsResponse | undefined;

  return (
    <div className="space-y-6">
      <PageMeta titleKey="pageTitle.agent" />
      <PageHeader
        title={t("nav.agent")}
        actions={
          <div className="flex items-center gap-2">
            <Select value={llmProvider} onValueChange={(v) => setLlmProvider(v ?? "openai")}>
              <SelectTrigger className="w-28"><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectItem value="openai">OpenAI</SelectItem>
                <SelectItem value="anthropic">Anthropic</SelectItem>
                <SelectItem value="local">Local</SelectItem>
              </SelectContent>
            </Select>
            <GlassButton
              glassVariant="filled" size="sm"
              onClick={() => analyzeMutation.mutate()}
              disabled={analyzeMutation.isPending}
            >
              {analyzeMutation.isPending ? (
                <Loader2 className="size-3.5 mr-1 animate-spin" />
              ) : (
                <RefreshCw className="size-3.5 mr-1" />
              )}
              {t("agent.analyze")}
            </GlassButton>
          </div>
        }
      />

      {/* Status & Stats row */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-4">
        <GlassCard className="p-4 flex items-center gap-3">
          <div className={cn(
            "size-10 rounded-xl flex items-center justify-center",
            st?.status === "active" ? "bg-[var(--color-success)]/10" : "bg-muted/20",
          )}>
            <Activity className={cn(
              "size-5",
              st?.status === "active" ? "text-[var(--color-success)]" : "text-muted-foreground",
            )} />
          </div>
          <div>
            <span className="text-xs text-muted-foreground block">{t("agent.status")}</span>
            <span className="text-sm font-semibold">{st?.status ?? "-"}</span>
          </div>
        </GlassCard>

        <GlassCard className="p-4 flex items-center gap-3">
          <div className="size-10 rounded-xl bg-[var(--brand-accent)]/10 flex items-center justify-center">
            <Zap className="size-5 text-[var(--brand-accent)]" />
          </div>
          <div>
            <span className="text-xs text-muted-foreground block">{t("agent.totalExecutions")}</span>
            <span className="text-sm font-semibold">{sts?.total_executions ?? "-"}</span>
          </div>
        </GlassCard>

        <GlassCard className="p-4 flex items-center gap-3">
          <div className="size-10 rounded-xl bg-[var(--color-success)]/10 flex items-center justify-center">
            <CheckCircle2 className="size-5 text-[var(--color-success)]" />
          </div>
          <div>
            <span className="text-xs text-muted-foreground block">{t("agent.completed")}</span>
            <span className="text-sm font-semibold">{sts?.completed_count ?? "-"}</span>
          </div>
        </GlassCard>

        <GlassCard className="p-4 flex items-center gap-3">
          <div className="size-10 rounded-xl bg-[var(--color-warning)]/10 flex items-center justify-center">
            <Clock className="size-5 text-[var(--color-warning)]" />
          </div>
          <div>
            <span className="text-xs text-muted-foreground block">{t("agent.pending")}</span>
            <span className="text-sm font-semibold">{sts?.pending_count ?? "-"}</span>
          </div>
        </GlassCard>

        <GlassCard className="p-4 flex items-center gap-3">
          <div className="size-10 rounded-xl bg-[var(--color-success)]/10 flex items-center justify-center">
            <TrendingUp className="size-5 text-[var(--color-success)]" />
          </div>
          <div>
            <span className="text-xs text-muted-foreground block">{t("agent.totalSavings")}</span>
            <span className="text-sm font-semibold">{formatCurrency(sts?.total_savings_achieved_rmb ?? 0)}</span>
          </div>
        </GlassCard>
      </div>

      {/* 错误消息 */}
      {st?.last_error && (
        <GlassCard className="p-4 border border-[var(--color-danger)]/20 bg-[var(--color-danger)]/5">
          <span className="text-sm text-[var(--color-danger)]">{t("agent.lastError")}: {st.last_error}</span>
        </GlassCard>
      )}

      <GlassTabs
        defaultValue="plans"
        tabs={[
          {
            value: "plans", label: t("agent.tabs.plans"),
            content: (
              <div className="space-y-4">
                <div className="flex items-center gap-3">
                  <label className="text-xs text-muted-foreground">{t("agent.filter")}:</label>
                  <Select value={planFilter} onValueChange={(v) => setPlanFilter(v ?? "")}>
                    <SelectTrigger className="w-28"><SelectValue placeholder={t("agent.filterAll")} /></SelectTrigger>
                    <SelectContent>
                      <SelectItem value="">{t("agent.filterAll")}</SelectItem>
                      <SelectItem value="pending">{t("agent.filterPending")}</SelectItem>
                      <SelectItem value="approved">{t("agent.filterApproved")}</SelectItem>
                      <SelectItem value="executed">{t("agent.filterExecuted")}</SelectItem>
                      <SelectItem value="rejected">{t("agent.filterRejected")}</SelectItem>
                    </SelectContent>
                  </Select>
                </div>

                {plans.isLoading ? (
                  <GlassSkeleton variant="text" lines={5} />
                ) : plans.error ? (
                  <StatusDisplay variant="error" description={plans.error.message} onAction={() => plans.refetch()} />
                ) : !plans.data?.plans?.length ? (
                  <StatusDisplay variant="empty" title={t("agent.noPlans")} description={t("agent.noPlansDesc")} />
                ) : (
                  <GlassCard className="overflow-hidden">
                    <Table>
                      <TableHeader>
                        <TableRow>
                          <TableHead>{t("agent.planTable.id")}</TableHead>
                          <TableHead>{t("agent.planTable.title")}</TableHead>
                          <TableHead>{t("agent.planTable.status")}</TableHead>
                          <TableHead>{t("agent.planTable.actionCount")}</TableHead>
                          <TableHead>{t("agent.planTable.estimatedSavings")}</TableHead>
                          <TableHead>{t("agent.planTable.createdAt")}</TableHead>
                          <TableHead>{t("agent.planTable.actions")}</TableHead>
                        </TableRow>
                      </TableHeader>
                      <TableBody>
                        {plans.data.plans.map((plan: AgentPlanItem) => (
                          <TableRow key={plan.id}>
                            <TableCell className="font-mono text-xs">#{plan.id}</TableCell>
                            <TableCell className="font-medium max-w-36 truncate">{plan.title ?? "-"}</TableCell>
                            <TableCell>
                              <GlassBadge variant={
                                plan.status === "executed" ? "success" :
                                plan.status === "approved" ? "info" :
                                plan.status === "rejected" ? "danger" : "warning"
                              }>
                                {plan.status ?? "-"}
                              </GlassBadge>
                            </TableCell>
                            <TableCell>{plan.action_count ?? "-"}</TableCell>
                            <TableCell>{formatCurrency(plan.total_savings_estimate_rmb)}</TableCell>
                            <TableCell className="text-xs">{formatDate(plan.created_at)}</TableCell>
                            <TableCell>
                              {plan.status === "approved" && (
                                <GlassButton
                                  glassVariant="filled" size="sm"
                                  onClick={() => executeMutation.mutate({
                                    planId: plan.id,
                                    actionIds: [],
                                  })}
                                  disabled={executeMutation.isPending}
                                >
                                  <Play className="size-3 mr-1" />{t("agent.execute")}
                                </GlassButton>
                              )}
                            </TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  </GlassCard>
                )}
              </div>
            ),
          },
          {
            value: "history", label: t("agent.tabs.history"),
            content: (
              <div className="space-y-4">
                {history.isLoading ? (
                  <GlassSkeleton variant="text" lines={6} />
                ) : history.error ? (
                  <StatusDisplay variant="error" description={history.error.message} onAction={() => history.refetch()} />
                ) : !history.data?.executions?.length ? (
                  <StatusDisplay variant="empty" title={t("agent.noHistory")} />
                ) : (
                  <GlassCard className="overflow-hidden">
                    <Table>
                      <TableHeader>
                        <TableRow>
                          <TableHead>{t("agent.historyTable.planId")}</TableHead>
                          <TableHead>{t("agent.historyTable.action")}</TableHead>
                          <TableHead>{t("agent.historyTable.status")}</TableHead>
                          <TableHead>{t("agent.historyTable.savings")}</TableHead>
                          <TableHead>{t("agent.historyTable.executedAt")}</TableHead>
                          <TableHead>{t("agent.historyTable.detail")}</TableHead>
                        </TableRow>
                      </TableHeader>
                      <TableBody>
                        {history.data.executions.map((entry: AgentExecutionItem) => (
                          <TableRow key={entry.id}>
                            <TableCell className="font-mono text-xs">#{entry.plan_id ?? "-"}</TableCell>
                            <TableCell className="max-w-36 truncate">{"-"}</TableCell>
                            <TableCell>
                              <GlassBadge variant={
                                entry.status === "success" || entry.status === "completed" ? "success" :
                                entry.status === "failed" ? "danger" : "warning"
                              }>
                                {entry.status ?? "-"}
                              </GlassBadge>
                            </TableCell>
                            <TableCell>{formatCurrency(entry.savings_achieved_rmb)}</TableCell>
                            <TableCell className="text-xs">{formatDate(entry.executed_at)}</TableCell>
                            <TableCell className="text-xs text-muted-foreground max-w-32 truncate">
                              {"-"}
                            </TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  </GlassCard>
                )}
              </div>
            ),
          },
        ]}
      />
    </div>
  );
}
