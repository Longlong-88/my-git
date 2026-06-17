import { useState } from "react";
import { useQuery, useMutation } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { alertsApi } from "@/services/api";
import { PageHeader } from "@/components/page-header";
import { PageMeta } from "@/components/page-meta";
import { GlassCard } from "@/components/ui/glass-card";
import { GlassButton } from "@/components/ui/glass-button";
import { GlassBadge } from "@/components/ui/glass-badge";
import { GlassModal, GlassModalClose } from "@/components/ui/glass-modal";
import { GlassSkeleton } from "@/components/ui/glass-skeleton";
import { StatusDisplay } from "@/components/status-display";
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from "@/components/ui/table";
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from "@/components/ui/select";
import { formatCurrency, formatPercentage, formatDate } from "@/lib/format";
import { RefreshCw, Loader2 } from "lucide-react";
import type { AlertCheckResult, AlertItem } from "@/types/api";

const levelVariant: Record<string, "danger" | "warning" | "info"> = {
  critical: "danger",
  warning: "warning",
  info: "info",
};

export default function AlertsPage() {
  const { t } = useTranslation();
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

  const checkMutation = useMutation({
    mutationFn: () => alertsApi.check(),
    onSuccess: () => setCheckOpen(true),
  });

  return (
    <div className="space-y-6">
      <PageMeta titleKey="pageTitle.alerts" />
      <PageHeader
        title={t("nav.alerts")}
        actions={
          <GlassButton
            glassVariant="filled"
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
          </GlassButton>
        }
      />

      {/* 筛选栏 */}
      <GlassCard className="flex flex-wrap items-end gap-3 p-4">
        <div className="flex flex-col gap-1">
          <label className="text-xs text-muted-foreground">{t("alerts.alertLevel")}</label>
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
        <GlassButton
          glassVariant="outlined"
          size="sm"
          onClick={() => { setBudgetId(""); setAlertLevel(""); }}
        >
          {t("common.reset")}
        </GlassButton>
      </GlassCard>

      {/* 告警列表 */}
      {alerts.isLoading ? (
        <GlassSkeleton variant="text" lines={6} />
      ) : alerts.error ? (
        <StatusDisplay
          variant="error"
          title={t("common.networkError")}
          description={alerts.error.message}
          onAction={() => alerts.refetch()}
        />
      ) : !Array.isArray(alerts.data) || alerts.data.length === 0 ? (
        <StatusDisplay variant="empty" title={t("alerts.noAlerts")} description={t("alerts.noAlertsDesc")} />
      ) : (
        <GlassCard className="overflow-hidden">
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
              {(alerts.data as AlertItem[]).map((a) => (
                <TableRow key={a.id}>
                  <TableCell className="font-medium">{a.budget_name}</TableCell>
                  <TableCell>
                    <GlassBadge variant={levelVariant[a.alert_level] ?? "info"}>
                      {a.alert_level}
                    </GlassBadge>
                  </TableCell>
                  <TableCell className="max-w-48 truncate">{a.alert_title}</TableCell>
                  <TableCell className="text-xs">
                    {formatCurrency(a.current_spend)} / {formatCurrency(a.monthly_limit)}
                  </TableCell>
                  <TableCell>{formatPercentage(a.spend_pct)}</TableCell>
                  <TableCell className="text-xs text-muted-foreground">{a.channels_used ?? "-"}</TableCell>
                  <TableCell className="text-xs">{formatDate(a.triggered_at)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </GlassCard>
      )}

      {/* Check result modal */}
      <GlassModal
        open={checkOpen}
        onOpenChange={setCheckOpen}
        title={t("alerts.checkResult")}
        footer={
          <GlassModalClose>
            <GlassButton glassVariant="outlined" size="sm">{t("common.close")}</GlassButton>
          </GlassModalClose>
        }
      >
        {checkMutation.data ? (
          <div className="space-y-4">
            <h4 className="text-sm font-medium">{t("alerts.budgetThresholdCheck")}</h4>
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
                        <GlassBadge variant={b.status === "over" ? "danger" : b.status === "on_track" ? "warning" : "success"}>
                          {b.status}
                        </GlassBadge>
                      </TableCell>
                      <TableCell>{formatPercentage(b.spend_pct)}</TableCell>
                      <TableCell>{formatCurrency(b.current_spend)}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            ) : (
              <p className="text-sm text-muted-foreground">{t("alerts.allBudgetsNormal")}</p>
            )}

            <h4 className="text-sm font-medium mt-4">{t("alerts.dailySpikeCheck")}</h4>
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
                      <TableCell>{formatCurrency(s.today_cost)}</TableCell>
                      <TableCell>{formatCurrency(s.avg_daily_cost)}</TableCell>
                      <TableCell>
                        <GlassBadge variant={s.spike_ratio > 2 ? "danger" : "warning"}>
                          {s.spike_ratio.toFixed(1)}x
                        </GlassBadge>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            ) : (
              <p className="text-sm text-muted-foreground">{t("alerts.noSpikes")}</p>
            )}
          </div>
        ) : null}
      </GlassModal>
    </div>
  );
}
