import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { budgetsApi, projectsApi } from "@/services/api";
import { PageHeader } from "@/components/page-header";
import { PageMeta } from "@/components/page-meta";
import { GlassCard } from "@/components/ui/glass-card";
import { GlassButton } from "@/components/ui/glass-button";
import { GlassInput } from "@/components/ui/glass-input";
import { GlassBadge } from "@/components/ui/glass-badge";
import { GlassModal, GlassModalClose } from "@/components/ui/glass-modal";
import { GlassSkeleton } from "@/components/ui/glass-skeleton";
import { StatusDisplay } from "@/components/status-display";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { formatCurrency, formatPercentage } from "@/lib/format";
import { cn } from "@/lib/utils";
import { notify } from "@/lib/toast";
import { Plus, Trash2, Loader2 } from "lucide-react";
import type { BudgetItem } from "@/types/api";

const burnStatusVariant: Record<string, "success" | "warning" | "danger"> = {
  under: "success",
  on_track: "warning",
  over: "danger",
};

function gaugeColor(pct: number): string {
  if (pct >= 1) return "bg-[var(--color-danger)]";
  if (pct >= 0.8) return "bg-[var(--color-warning)]";
  return "bg-[var(--color-success)]";
}

export default function BudgetsPage() {
  const { t } = useTranslation();
  const queryClient = useQueryClient();

  const burnStatusLabel: Record<string, string> = {
    under: t("budgets.status.under"),
    on_track: t("budgets.status.on_track"),
    over: t("budgets.status.over"),
  };

  const [createOpen, setCreateOpen] = useState(false);
  const [form, setForm] = useState({
    name: "",
    project_name: "",
    monthly_limit: 100,
    warning_pct: 80,
    critical_pct: 100,
    notification_channels: "",
  });
  const [formError, setFormError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const budgets = useQuery({
    queryKey: ["budgets"],
    queryFn: () => budgetsApi.list(),
  });

  const { data: projectNames } = useQuery({
    queryKey: ["projectNames"],
    queryFn: () => projectsApi.names(),
  });

  const toggleMutation = useMutation({
    mutationFn: ({ id, enabled }: { id: number; enabled: boolean }) =>
      budgetsApi.toggle(id, enabled),
    onSuccess: (_, { enabled }) => {
      queryClient.invalidateQueries({ queryKey: ["budgets"] });
      notify.success(enabled ? "预算已启用" : "预算已禁用");
    },
    onError: (err) => notify.error(err instanceof Error ? err.message : "切换失败"),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => budgetsApi.delete(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["budgets"] });
      notify.success("预算已删除");
    },
    onError: (err) => notify.error(err instanceof Error ? err.message : "删除失败"),
  });

  const handleCreate = async () => {
    if (!form.name.trim()) {
      setFormError(t("budgets.nameRequired"));
      return;
    }
    if (form.monthly_limit <= 0) {
      setFormError(t("budgets.limitRequired"));
      return;
    }
    setSubmitting(true);
    setFormError("");
    try {
      await budgetsApi.create({
        name: form.name.trim(),
        project_name: form.project_name || undefined as unknown as string,
        monthly_limit: form.monthly_limit,
        warning_pct: form.warning_pct,
        critical_pct: form.critical_pct,
        notification_channels: form.notification_channels || undefined,
      });
      queryClient.invalidateQueries({ queryKey: ["budgets"] });
      notify.success("预算已创建");
      setCreateOpen(false);
      setForm({ name: "", project_name: "", monthly_limit: 100, warning_pct: 80, critical_pct: 100, notification_channels: "" });
    } catch (err) {
      const msg = err instanceof Error ? err.message : t("budgets.createFailed");
      setFormError(msg);
      notify.error(msg);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageMeta titleKey="pageTitle.budgets" />
      <PageHeader
        title={t("nav.budgets")}
        actions={
          <GlassButton glassVariant="filled" onClick={() => setCreateOpen(true)}>
            <Plus className="size-4 mr-1" />
            {t("budgets.createBudget")}
          </GlassButton>
        }
      />

      {/* 预算卡片 */}
      {budgets.isLoading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {Array.from({ length: 4 }).map((_, i) => (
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
        <StatusDisplay
          variant="empty"
          title={t("budgets.noBudgets")}
          description={t("budgets.noBudgetsDesc")}
        />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {budgets.data.map((b: BudgetItem) => (
            <GlassCard key={b.id} className="p-5 flex flex-col gap-3">
              {/* Header */}
              <div className="flex items-center justify-between">
                <div>
                  <span className="text-sm font-medium">{b.name}</span>
                  <span className="text-xs text-muted-foreground ml-2">
                    {b.project_name}
                  </span>
                </div>
                <GlassBadge variant={burnStatusVariant[b.status] ?? "neutral"}>
                  {burnStatusLabel[b.status] ?? b.status}
                </GlassBadge>
              </div>

              {/* Progress */}
              <div>
                <div className="flex justify-between text-xs text-muted-foreground mb-1.5">
                  <span>
                    {formatCurrency(b.current_spend_rmb)} / {formatCurrency(b.monthly_limit_rmb)}
                  </span>
                  <span className="font-medium">{formatPercentage(b.spend_pct)}</span>
                </div>
                <div className="h-3 rounded-full bg-muted/50 overflow-hidden">
                  <div
                    className={cn(
                      "h-full rounded-full transition-all duration-700",
                      gaugeColor(b.spend_pct),
                    )}
                    style={{ width: `${Math.min(b.spend_pct, 1) * 100}%` }}
                  />
                </div>
              </div>

              {/* 天数信息 */}
              {(b as { days_elapsed?: number; days_remaining?: number }).days_elapsed != null && (
                <div className="flex gap-4 text-xs text-muted-foreground">
                  <span>{t("budgets.daysElapsed", { count: ((b as unknown as { days_elapsed?: number }).days_elapsed ?? 0) })}</span>
                  <span>{t("budgets.daysRemaining", { count: ((b as unknown as { days_remaining?: number }).days_remaining ?? 0) })}</span>
                </div>
              )}

              {/* Actions */}
              <div className="flex items-center justify-between pt-2 border-t border-[var(--glass-border)]">
                <div className="flex items-center gap-2">
                  <button
                    role="switch"
                    aria-checked={b.enabled}
                    className={cn(
                      "relative inline-flex h-6 w-10 shrink-0 rounded-full border-2 border-transparent transition-colors cursor-pointer",
                      b.enabled ? "bg-[var(--brand-accent)]" : "bg-muted/50",
                    )}
                    onClick={() =>
                      toggleMutation.mutate({ id: b.id, enabled: !b.enabled })
                    }
                    disabled={toggleMutation.isPending}
                  >
                    <span
                      className={cn(
                        "pointer-events-none inline-block size-5 rounded-full bg-white shadow transition-transform",
                        b.enabled ? "translate-x-4" : "translate-x-0",
                      )}
                    />
                  </button>
                  <span className="text-xs text-muted-foreground">
                    {b.enabled ? t("common.enabled") : t("common.disabled")}
                  </span>
                </div>
                <GlassButton
                  glassVariant="ghost"
                  size="sm"
                  className="text-destructive hover:text-destructive"
                  onClick={() => {
                    if (confirm(t("budgets.deleteConfirm", { name: b.name }))) {
                      deleteMutation.mutate(b.id);
                    }
                  }}
                  disabled={deleteMutation.isPending}
                >
                  <Trash2 className="size-4" />
                </GlassButton>
              </div>
            </GlassCard>
          ))}
        </div>
      )}

      {/* Create Modal */}
      <GlassModal
        open={createOpen}
        onOpenChange={setCreateOpen}
        title={t("budgets.createBudget")}
        footer={
          <div className="flex items-center gap-2">
            <GlassModalClose>
              <GlassButton glassVariant="outlined" size="sm">
                {t("common.cancel")}
              </GlassButton>
            </GlassModalClose>
            <GlassButton
              glassVariant="filled"
              size="sm"
              onClick={handleCreate}
              disabled={submitting}
            >
              {submitting ? (
                <>
                  <Loader2 className="size-4 mr-1 animate-spin" />
                  {t("common.creating")}
                </>
              ) : (
                t("common.create")
              )}
            </GlassButton>
          </div>
        }
      >
        <div className="space-y-4">
          {formError && (
            <div className="p-2.5 rounded-lg bg-destructive/10 text-destructive text-sm">
              {formError}
            </div>
          )}
          <div className="flex flex-col gap-1.5">
            <label className="text-sm font-medium">{t("budgets.form.name")}</label>
            <GlassInput
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              placeholder={t("budgets.placeholders.name")}
            />
          </div>
          <div className="flex flex-col gap-1.5">
            <label className="text-sm font-medium">{t("budgets.form.project")}</label>
            <Select
              value={form.project_name}
              onValueChange={(v) => setForm({ ...form, project_name: v ?? "" })}
            >
              <SelectTrigger>
                <SelectValue placeholder={t("budgets.placeholders.selectProject")} />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="">{t("budgets.noProject")}</SelectItem>
                {projectNames?.map((p) => (
                  <SelectItem key={p} value={p}>{p}</SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="flex flex-col gap-1.5">
            <label className="text-sm font-medium">{t("budgets.form.monthlyLimit")}</label>
            <GlassInput
              type="number"
              value={String(form.monthly_limit)}
              onChange={(e) =>
                setForm({ ...form, monthly_limit: Number(e.target.value) || 0 })
              }
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div className="flex flex-col gap-1.5">
              <label className="text-sm font-medium">{t("budgets.form.warningPct")}</label>
              <GlassInput
                type="number"
                value={String(form.warning_pct)}
                onChange={(e) =>
                  setForm({ ...form, warning_pct: Number(e.target.value) || 0 })
                }
              />
            </div>
            <div className="flex flex-col gap-1.5">
              <label className="text-sm font-medium">{t("budgets.form.criticalPct")}</label>
              <GlassInput
                type="number"
                value={String(form.critical_pct)}
                onChange={(e) =>
                  setForm({ ...form, critical_pct: Number(e.target.value) || 0 })
                }
              />
            </div>
          </div>
          <div className="flex flex-col gap-1.5">
            <label className="text-sm font-medium">{t("budgets.form.notificationChannels")}</label>
            <GlassInput
              value={form.notification_channels}
              onChange={(e) =>
                setForm({ ...form, notification_channels: e.target.value })
              }
              placeholder={t("budgets.placeholders.channels")}
            />
          </div>
        </div>
      </GlassModal>
    </div>
  );
}
