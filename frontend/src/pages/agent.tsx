import { useState, useCallback } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { motion } from "framer-motion";
import {
  useAgentStatus,
  useAgentStats,
  useAgentPlans,
  useAgentHistory,
} from "@/hooks/use-agent";
import { useAgentWS } from "@/hooks/useWebSocket";
import { agentApi } from "@/services/api";
import { PageMeta } from "@/components/page-meta";
import { AppleCard } from "@/components/ui/apple-card";
import { AppleButton } from "@/components/ui/apple-button";
import { AppleBadge } from "@/components/ui/apple-badge";
import { AppleTabs } from "@/components/ui/apple-tabs";
import { AppleSkeleton } from "@/components/ui/apple-skeleton";
import { KpiCard } from "@/components/ui/kpi-card";
import { StatusDisplay } from "@/components/status-display";
import { EmptyState } from "@/components/empty-state";
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from "@/components/ui/table";
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from "@/components/ui/select";
import { formatCurrency, formatDate } from "@/lib/format";
import { notify } from "@/lib/toast";
import type { AgentStatusResponse, AgentStatsResponse, AgentPlanItem, AgentExecutionItem } from "@/types/api";
import {
  Play, RefreshCw, Loader2, Bot,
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

  // WebSocket 实时接收 Agent 执行进度
  const handleAgentMessage = useCallback((msg: { type: string; [key: string]: unknown }) => {
    switch (msg.type) {
      case "plan_created":
        queryClient.invalidateQueries({ queryKey: ["agentPlans"] });
        notify.info(typeof msg.message === "string" ? msg.message : "新优化计划已生成");
        break;
      case "execution_progress":
        queryClient.invalidateQueries({ queryKey: ["agentStatus"] });
        break;
      case "execution_completed":
        queryClient.invalidateQueries({ queryKey: ["agentPlans"] });
        queryClient.invalidateQueries({ queryKey: ["agentHistory"] });
        queryClient.invalidateQueries({ queryKey: ["agentStats"] });
        notify.success(typeof msg.message === "string" ? msg.message : "优化计划执行完成");
        break;
      case "execution_failed":
        queryClient.invalidateQueries({ queryKey: ["agentHistory"] });
        notify.error(typeof msg.message === "string" ? msg.message : "优化计划执行失败");
        break;
    }
  }, [queryClient]);

  const { isConnected: wsConnected } = useAgentWS(undefined, { onMessage: handleAgentMessage });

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

  const kpiCards = [
    { label: t("agent.status"), value: st?.status ?? "-" },
    { label: t("agent.totalExecutions"), value: sts?.total_executions ?? "-" },
    { label: t("agent.completed"), value: sts?.completed_count ?? "-" },
    { label: t("agent.pending"), value: sts?.pending_count ?? "-" },
    { label: t("agent.totalSavings"), value: formatCurrency(sts?.total_savings_achieved_rmb ?? 0) },
  ];

  return (
    <motion.div
      className="space-y-6"
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.2, ease: [0.25, 0.1, 0.25, 1] }}
    >
      <PageMeta titleKey="pageTitle.agent" />

      {/* ── 页面标题 + 操作 ── */}
      <div className="flex items-center justify-between flex-wrap gap-4">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="text-display" style={{ color: "var(--text-primary)" }}>
              {t("nav.agent")}
            </h1>
            {/* WebSocket 实时状态 */}
            {wsConnected && (
              <span
                className="inline-flex items-center gap-1 text-caption font-medium"
                style={{ color: "var(--color-success)" }}
              >
                <span
                  className="size-1.5 rounded-full inline-block animate-pulse-soft"
                  style={{ background: "var(--color-success)", boxShadow: "0 0 6px var(--color-success)" }}
                />
                Live
              </span>
            )}
          </div>
          <p className="text-body mt-1" style={{ color: "var(--text-tertiary)" }}>
            {t("agent.analyze")} · {t("agent.tabs.plans")} · {t("agent.tabs.history")}
          </p>
        </div>
        <div className="flex items-end gap-2">
          <div className="flex flex-col gap-1">
            <label className="text-caption font-medium" style={{ color: "var(--text-secondary)" }}>
              {t("agent.llmProvider")}
            </label>
            <Select value={llmProvider} onValueChange={(v) => setLlmProvider(v ?? "openai")}>
              <SelectTrigger className="w-28"><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectItem value="openai">OpenAI</SelectItem>
                <SelectItem value="anthropic">Anthropic</SelectItem>
                <SelectItem value="local">Local</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <AppleButton
            variant="filled" size="sm"
            onClick={() => analyzeMutation.mutate()}
            disabled={analyzeMutation.isPending}
          >
            {analyzeMutation.isPending ? (
              <Loader2 className="size-3.5 mr-1 animate-spin" />
            ) : (
              <RefreshCw className="size-3.5 mr-1" />
            )}
            {t("agent.analyze")}
          </AppleButton>
        </div>
      </div>

      {/* ── 状态卡片行 ── */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-4">
        {kpiCards.map((card, i) => (
          <motion.div
            key={card.label}
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.3, delay: i * 0.05, ease: [0.25, 0.1, 0.25, 1] }}
          >
            <KpiCard label={card.label} value={card.value} />
          </motion.div>
        ))}
      </div>

      {/* 错误消息 */}
      {st?.last_error && (
        <motion.div initial={{ opacity: 0, y: 4 }} animate={{ opacity: 1, y: 0 }}>
          <div className="p-4 rounded-xl text-body" style={{ background: "var(--color-danger)08", border: "1px solid var(--color-danger)20", color: "var(--color-danger)" }}>
            <Bot className="size-4 inline mr-1.5" />
            {t("agent.lastError")}: {st.last_error}
          </div>
        </motion.div>
      )}

      {/* ── Tabs：计划 / 历史 ── */}
      <AppleTabs
        defaultValue="plans"
        tabs={[
          {
            value: "plans", label: t("agent.tabs.plans"),
            content: (
              <div className="space-y-4">
                <div className="flex items-center gap-3">
                  <label className="text-caption" style={{ color: "var(--text-secondary)" }}>
                    {t("agent.filter")}:
                  </label>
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
                  <AppleSkeleton variant="text" lines={5} />
                ) : plans.error ? (
                  <StatusDisplay variant="error" description={plans.error.message} onAction={() => plans.refetch()} />
                ) : !plans.data?.plans?.length ? (
                  <EmptyState icon={Bot} title={t("agent.noPlans")} description={t("agent.noPlansDesc")} />
                ) : (
                  <AppleCard noPadding className="overflow-hidden overflow-x-auto">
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
                              <AppleBadge variant={
                                plan.status === "executed" ? "success" :
                                plan.status === "approved" ? "info" :
                                plan.status === "rejected" ? "danger" : "warning"
                              }>
                                {plan.status ?? "-"}
                              </AppleBadge>
                            </TableCell>
                            <TableCell className="tabular-nums">{plan.action_count ?? "-"}</TableCell>
                            <TableCell className="tabular-nums">{formatCurrency(plan.total_savings_estimate_rmb)}</TableCell>
                            <TableCell className="text-xs tabular-nums">{formatDate(plan.created_at)}</TableCell>
                            <TableCell>
                              {plan.status === "approved" && (
                                <AppleButton
                                  variant="filled" size="sm"
                                  onClick={() => executeMutation.mutate({ planId: plan.id, actionIds: [] })}
                                  disabled={executeMutation.isPending}
                                >
                                  <Play className="size-3 mr-1" />{t("agent.execute")}
                                </AppleButton>
                              )}
                            </TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  </AppleCard>
                )}
              </div>
            ),
          },
          {
            value: "history", label: t("agent.tabs.history"),
            content: (
              <div className="space-y-4">
                {history.isLoading ? (
                  <AppleSkeleton variant="text" lines={6} />
                ) : history.error ? (
                  <StatusDisplay variant="error" description={history.error.message} onAction={() => history.refetch()} />
                ) : !history.data?.executions?.length ? (
                  <EmptyState icon={Bot} title={t("agent.noHistory")} />
                ) : (
                  <AppleCard noPadding className="overflow-hidden overflow-x-auto">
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
                              <AppleBadge variant={
                                entry.status === "success" || entry.status === "completed" ? "success" :
                                entry.status === "failed" ? "danger" : "warning"
                              }>
                                {entry.status ?? "-"}
                              </AppleBadge>
                            </TableCell>
                            <TableCell className="tabular-nums">{formatCurrency(entry.savings_achieved_rmb)}</TableCell>
                            <TableCell className="text-xs tabular-nums">{formatDate(entry.executed_at)}</TableCell>
                            <TableCell className="text-xs max-w-32 truncate" style={{ color: "var(--text-tertiary)" }}>
                              {"-"}
                            </TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  </AppleCard>
                )}
              </div>
            ),
          },
        ]}
      />
    </motion.div>
  );
}
