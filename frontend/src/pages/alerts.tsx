import { useState, useCallback } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { motion } from "framer-motion";
import { alertsApi } from "@/services/api";
import { useAlertsWS } from "@/hooks/useWebSocket";
import { PageMeta } from "@/components/page-meta";
import { AppleCard } from "@/components/ui/apple-card";
import { AppleButton } from "@/components/ui/apple-button";
import { AppleBadge } from "@/components/ui/apple-badge";
import { AppleModal, AppleModalClose } from "@/components/ui/apple-modal";
import { AppleSkeleton } from "@/components/ui/apple-skeleton";
import { StatusDisplay } from "@/components/status-display";
import { EmptyState } from "@/components/empty-state";
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from "@/components/ui/table";
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from "@/components/ui/select";
import { formatCurrency, formatPercentage, formatDate } from "@/lib/format";
import { notify } from "@/lib/toast";
import { RefreshCw, Loader2, Bell, Filter } from "lucide-react";
import type { AlertCheckResult, AlertItem } from "@/types/api";

const levelVariant: Record<string, "danger" | "warning" | "info"> = {
  critical: "danger",
  warning: "warning",
  info: "info",
};

// ── 告警页面 ────────────────────────────────────────────────────────────────────

export default function AlertsPage() {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const [budgetId, setBudgetId] = useState("");
  const [alertLevel, setAlertLevel] = useState("");
  const [checkOpen, setCheckOpen] = useState(false);

  const alerts = useQuery({
    queryKey: ["alerts", budgetId, alertLevel],
    queryFn: () =>
      alertsApi.list({
        budget_id: budgetId ? Number(budgetId) : undefined,
        alert_level: alertLevel || undefined,
        limit: 100,
      }),
  });

  // WebSocket 实时告警推送 — 收到新告警自动刷新列表
  const handleAlertMessage = useCallback((msg: { type: string; [key: string]: unknown }) => {
    if (msg.type === "new_alert" || msg.type === "alert_triggered") {
      queryClient.invalidateQueries({ queryKey: ["alerts"] });
      notify.info(
        typeof msg.message === "string" ? msg.message : t("alerts.newAlertReceived"),
      );
    }
  }, [queryClient, t]);

  const { isConnected } = useAlertsWS({ onMessage: handleAlertMessage });

  const checkMutation = useMutation({
    mutationFn: () => alertsApi.check(),
    onSuccess: () => setCheckOpen(true),
  });

  const alertList = Array.isArray(alerts.data) ? (alerts.data as AlertItem[]) : [];

  return (
    <motion.div
      className="space-y-6"
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.2, ease: [0.25, 0.1, 0.25, 1] }}
    >
      <PageMeta titleKey="pageTitle.alerts" />

      {/* ── 页面标题 + 操作 ── */}
      <div className="flex items-center justify-between flex-wrap gap-4">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="text-display" style={{ color: "var(--text-primary)" }}>
              {t("nav.alerts")}
            </h1>
            {/* WebSocket 实时状态 */}
            <span
              className="inline-flex items-center gap-1.5 text-caption font-medium"
              style={{ color: isConnected ? "var(--color-success)" : "var(--text-tertiary)" }}
            >
              <span
                className="size-2 rounded-full inline-block"
                style={{
                  background: isConnected ? "var(--color-success)" : "var(--text-tertiary)",
                  boxShadow: isConnected ? "0 0 6px var(--color-success)" : "none",
                }}
              />
              {isConnected ? t("alerts.realtime") : t("alerts.realtimeDisconnected")}
            </span>
          </div>
          <p className="text-body mt-1" style={{ color: "var(--text-tertiary)" }}>
            {t("alerts.noAlertsDesc")}
          </p>
        </div>

        <AppleButton
          variant="primary"
          size="sm"
          onClick={() => checkMutation.mutate()}
          disabled={checkMutation.isPending}
        >
          {checkMutation.isPending ? (
            <Loader2 className="size-3.5 mr-1 animate-spin" />
          ) : (
            <RefreshCw className="size-3.5 mr-1" />
          )}
          {t("alerts.checkAlerts")}
        </AppleButton>
      </div>

      {/* ── 筛选栏 ── */}
      <motion.div
        initial={{ opacity: 0, y: 6 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.25, delay: 0.05, ease: [0.25, 0.1, 0.25, 1] }}
      >
        <AppleCard className="flex flex-wrap items-end gap-3 p-4">
          <div className="size-8 rounded-lg flex items-center justify-center shrink-0" style={{ background: "var(--brand-accent)14" }}>
            <Filter className="size-4" style={{ color: "var(--brand-accent)" }} strokeWidth={1.75} />
          </div>
          <div className="flex flex-col gap-1">
            <label className="text-caption font-medium" style={{ color: "var(--text-secondary)" }}>
              {t("alerts.alertLevel")}
            </label>
            <Select value={alertLevel} onValueChange={(v) => setAlertLevel(v ?? "")}>
              <SelectTrigger className="w-32">
                <SelectValue placeholder={t("alerts.all")} />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="">{t("alerts.all")}</SelectItem>
                <SelectItem value="critical">{t("alerts.critical")}</SelectItem>
                <SelectItem value="warning">{t("alerts.warning")}</SelectItem>
                <SelectItem value="info">{t("alerts.info")}</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <AppleButton
            variant="secondary"
            size="sm"
            onClick={() => { setBudgetId(""); setAlertLevel(""); }}
          >
            {t("common.reset")}
          </AppleButton>
        </AppleCard>
      </motion.div>

      {/* ── 告警列表 ── */}
      {alerts.isLoading ? (
        <div className="space-y-3">
          {Array.from({ length: 6 }).map((_, i) => (
            <AppleSkeleton key={i} variant="text" />
          ))}
        </div>
      ) : alerts.error ? (
        <StatusDisplay
          variant="error"
          title={t("common.networkError")}
          description={alerts.error.message}
          onAction={() => alerts.refetch()}
        />
      ) : alertList.length === 0 ? (
        <EmptyState icon={Bell} title={t("alerts.noAlerts")} />
      ) : (
        <motion.div
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.3, delay: 0.1, ease: [0.25, 0.1, 0.25, 1] }}
        >
          <AppleCard className="overflow-x-auto">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>{t("alerts.table.budget")}</TableHead>
                  <TableHead>{t("alerts.table.level")}</TableHead>
                  <TableHead>{t("alerts.table.title")}</TableHead>
                  <TableHead>{t("alerts.table.costLimit")}</TableHead>
                  <TableHead>{t("alerts.table.usageRate")}</TableHead>
                  <TableHead>{t("alerts.table.channels")}</TableHead>
                  <TableHead>{t("alerts.table.triggerTime")}</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {alertList.map((a, i) => (
                  <TableRow
                    key={a.id}
                    className="animate-fade-in"
                    style={{ animationDelay: `${i * 40}ms` }}
                  >
                    <TableCell className="font-medium">{a.budget_name}</TableCell>
                    <TableCell>
                      <AppleBadge variant={levelVariant[a.alert_level] ?? "info"}>
                        {a.alert_level}
                      </AppleBadge>
                    </TableCell>
                    <TableCell className="max-w-48 truncate">{a.alert_title}</TableCell>
                    <TableCell className="text-xs tabular-nums">
                      {formatCurrency(a.current_spend)} / {formatCurrency(a.monthly_limit)}
                    </TableCell>
                    <TableCell className="tabular-nums">{formatPercentage(a.spend_pct)}</TableCell>
                    <TableCell className="text-xs font-mono" style={{ color: "var(--text-tertiary)" }}>
                      {a.channels_used ?? "-"}
                    </TableCell>
                    <TableCell className="text-xs tabular-nums">{formatDate(a.triggered_at)}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </AppleCard>
        </motion.div>
      )}

      {/* ── 检查结果 Modal ── */}
      <AppleModal
        open={checkOpen}
        onOpenChange={setCheckOpen}
        title={t("alerts.checkResult")}
        footer={
          <AppleModalClose>
            <AppleButton variant="secondary" size="sm">{t("common.close")}</AppleButton>
          </AppleModalClose>
        }
      >
        {checkMutation.data ? (
          <div className="space-y-5">
            {/* 预算阈值检查 */}
            <div>
              <h4 className="text-title2 mb-3" style={{ color: "var(--text-primary)" }}>
                {t("alerts.budgetThresholdCheck")}
              </h4>
              {((checkMutation.data as AlertCheckResult).budgets?.length ?? 0) > 0 ? (
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>{t("alerts.table.budget")}</TableHead>
                      <TableHead>{t("common.status")}</TableHead>
                      <TableHead>{t("alerts.table.usageRate")}</TableHead>
                      <TableHead>{t("alerts.table.costLimit")}</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {(checkMutation.data as AlertCheckResult).budgets.map((b, i) => (
                      <TableRow key={i}>
                        <TableCell>{b.budget_name}</TableCell>
                        <TableCell>
                          <AppleBadge variant={b.status === "over" ? "danger" : b.status === "on_track" ? "warning" : "success"}>
                            {b.status}
                          </AppleBadge>
                        </TableCell>
                        <TableCell className="tabular-nums">{formatPercentage(b.spend_pct)}</TableCell>
                        <TableCell className="tabular-nums">{formatCurrency(b.current_spend)}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              ) : (
                <p className="text-body" style={{ color: "var(--text-tertiary)" }}>
                  {t("alerts.allBudgetsNormal")}
                </p>
              )}
            </div>

            {/* 每日异常峰值检查 */}
            <div>
              <h4 className="text-title2 mb-3" style={{ color: "var(--text-primary)" }}>
                {t("alerts.dailySpikeCheck")}
              </h4>
              {((checkMutation.data as AlertCheckResult).spikes?.length ?? 0) > 0 ? (
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>{t("alerts.spikeTable.budget")}</TableHead>
                      <TableHead>{t("alerts.spikeTable.todayCost")}</TableHead>
                      <TableHead>{t("alerts.spikeTable.avgDailyCost")}</TableHead>
                      <TableHead>{t("alerts.spikeTable.spikeRatio")}</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {(checkMutation.data as AlertCheckResult).spikes.map((s, i) => (
                      <TableRow key={i}>
                        <TableCell>{s.budget_name}</TableCell>
                        <TableCell className="tabular-nums">{formatCurrency(s.today_cost)}</TableCell>
                        <TableCell className="tabular-nums">{formatCurrency(s.avg_daily_cost)}</TableCell>
                        <TableCell>
                          <AppleBadge variant={s.spike_ratio > 2 ? "danger" : "warning"}>
                            {s.spike_ratio.toFixed(1)}x
                          </AppleBadge>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              ) : (
                <p className="text-body" style={{ color: "var(--text-tertiary)" }}>
                  {t("alerts.noSpikes")}
                </p>
              )}
            </div>
          </div>
        ) : null}
      </AppleModal>
    </motion.div>
  );
}
