import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { motion } from "framer-motion";
import { budgetsApi } from "@/services/api";
import { useBudgetsList, useBudgetProjectNames } from "@/hooks/use-budgets";
import { PageMeta } from "@/components/page-meta";
import { AppleCard } from "@/components/ui/apple-card";
import { AppleButton } from "@/components/ui/apple-button";
import { AppleInput } from "@/components/ui/apple-input";
import { AppleBadge } from "@/components/ui/apple-badge";
import { AppleModal, AppleModalClose } from "@/components/ui/apple-modal";
import { AppleSkeleton } from "@/components/ui/apple-skeleton";
import { StatusDisplay } from "@/components/status-display";
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from "@/components/ui/select";
import { formatCurrency, formatPercentage } from "@/lib/format";
import { cn } from "@/lib/utils";
import { notify } from "@/lib/toast";
import { Plus, Trash2, Loader2, Wallet, TrendingUp, Pencil, Calendar } from "lucide-react";
import type { BudgetItem } from "@/types/api";

const burnStatusVariant: Record<string, "success" | "warning" | "danger"> = {
  under: "success",
  on_track: "warning",
  over: "danger",
};

const burnStatusColor: Record<string, string> = {
  under: "var(--color-success)",
  on_track: "var(--color-warning)",
  over: "var(--color-danger)",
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
  const [modalMode, setModalMode] = useState<"create" | "edit">("create");
  const [editingId, setEditingId] = useState<number | null>(null);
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

  const budgets = useBudgetsList();

  const { data: projectNames } = useBudgetProjectNames();

  const toggleMutation = useMutation({
    mutationFn: ({ id, enabled }: { id: number; enabled: boolean }) =>
      budgetsApi.toggle(id, enabled),
    onSuccess: (_, { enabled }) => {
      queryClient.invalidateQueries({ queryKey: ["budgets"] });
      notify.success(enabled ? t("budgets.notify.enabled") : t("budgets.notify.disabled"));
    },
    onError: (err) => notify.error(err instanceof Error ? err.message : t("budgets.notify.toggleFailed")),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => budgetsApi.delete(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["budgets"] });
      notify.success(t("budgets.notify.deleted"));
    },
    onError: (err) => notify.error(err instanceof Error ? err.message : "删除失败"),
  });

  const handleCreate = async () => {
    if (!form.name.trim()) { setFormError(t("budgets.nameRequired")); return; }
    if (form.monthly_limit <= 0) { setFormError(t("budgets.limitRequired")); return; }
    setSubmitting(true);
    setFormError("");
    try {
      if (modalMode === "edit" && editingId != null) {
        await budgetsApi.update(editingId, {
          name: form.name.trim(),
          project_name: form.project_name || undefined,
          monthly_limit: form.monthly_limit,
          warning_pct: form.warning_pct,
          critical_pct: form.critical_pct,
          notification_channels: form.notification_channels || undefined,
        });
        notify.success(t("budgets.notify.updated"));
      } else {
        await budgetsApi.create({
          name: form.name.trim(),
          project_name: form.project_name || "",
          monthly_limit: form.monthly_limit,
          warning_pct: form.warning_pct,
          critical_pct: form.critical_pct,
          notification_channels: form.notification_channels || undefined,
        });
        notify.success(t("budgets.notify.created"));
      }
      queryClient.invalidateQueries({ queryKey: ["budgets"] });
      setCreateOpen(false);
      setEditingId(null);
      setForm({ name: "", project_name: "", monthly_limit: 100, warning_pct: 80, critical_pct: 100, notification_channels: "" });
    } catch (err) {
      const msg = err instanceof Error ? err.message : t("budgets.createFailed");
      setFormError(msg);
      notify.error(msg);
    } finally {
      setSubmitting(false);
    }
  };

  const openCreate = () => {
    setModalMode("create");
    setEditingId(null);
    setForm({ name: "", project_name: "", monthly_limit: 100, warning_pct: 80, critical_pct: 100, notification_channels: "" });
    setFormError("");
    setCreateOpen(true);
  };

  const openEdit = (b: BudgetItem) => {
    setModalMode("edit");
    setEditingId(b.id);
    setForm({
      name: b.name,
      project_name: b.project_name || "",
      monthly_limit: b.monthly_limit_rmb,
      warning_pct: b.warning_pct,
      critical_pct: b.critical_pct,
      notification_channels: b.notification_channels || "",
    });
    setFormError("");
    setCreateOpen(true);
  };

  const budgetList = (budgets.data as BudgetItem[]) ?? [];

  return (
    <motion.div
      className="space-y-6"
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.2, ease: [0.25, 0.1, 0.25, 1] }}
    >
      <PageMeta titleKey="pageTitle.budgets" />

      {/* ── 页面标题 + 操作 ── */}
      <div className="flex items-center justify-between flex-wrap gap-4">
        <div>
          <h1 className="text-display" style={{ color: "var(--text-primary)" }}>
            {t("nav.budgets")}
          </h1>
          <p className="text-body mt-1" style={{ color: "var(--text-tertiary)" }}>
            {budgetList.length} {t("budgets.createBudget")} · {t("budgets.noBudgetsDesc")}
          </p>
        </div>
        <AppleButton variant="primary" onClick={openCreate}>
          <Plus className="size-4 mr-1" />
          {t("budgets.createBudget")}
        </AppleButton>
      </div>

      {/* ── 预算卡片网格 ── */}
      {budgets.isLoading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <AppleSkeleton key={i} variant="card" />
          ))}
        </div>
      ) : budgets.error ? (
        <StatusDisplay
          variant="error"
          title={t("common.networkError")}
          description={budgets.error.message}
          onAction={() => budgets.refetch()}
        />
      ) : budgetList.length === 0 ? (
          <motion.div
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.3, ease: [0.25, 0.1, 0.25, 1] }}
        >
          <AppleCard className="p-10 text-center">
            <div className="size-14 rounded-2xl mx-auto mb-4 flex items-center justify-center" style={{ background: "var(--secondary)" }}>
              <Wallet className="size-7" style={{ color: "var(--text-tertiary)" }} strokeWidth={1.5} />
            </div>
            <h3 className="text-title2 mb-1" style={{ color: "var(--text-primary)" }}>
              {t("budgets.noBudgets")}
            </h3>
            <p className="text-body" style={{ color: "var(--text-tertiary)" }}>
              {t("budgets.noBudgetsDesc")}
            </p>
          </AppleCard>
        </motion.div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {budgetList.map((b: BudgetItem, i: number) => {
            const pct = Math.min(b.spend_pct / 100, 1);
            const barColor = gaugeColor(b.spend_pct / 100);
            const statusColor = burnStatusColor[b.status] ?? "var(--text-tertiary)";

            return (
              <motion.div
                key={b.id}
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.3, delay: i * 0.06, ease: [0.25, 0.1, 0.25, 1] }}
              >
                <AppleCard className="p-5 flex flex-col gap-3 group relative overflow-hidden">

                {/* Header */}
                <div className="flex items-center justify-between relative z-10">
                  <div className="min-w-0">
                    <span className="text-body font-semibold block truncate" style={{ color: "var(--text-primary)" }}>
                      {b.name}
                    </span>
                    {b.project_name && (
                      <span className="text-caption" style={{ color: "var(--text-tertiary)" }}>
                        {b.project_name}
                      </span>
                    )}
                    {b.period_start && b.period_end && (
                      <span className="text-caption flex items-center gap-1 mt-0.5" style={{ color: "var(--text-tertiary)" }}>
                        <Calendar className="size-3" />
                        {b.period_start} ~ {b.period_end}
                      </span>
                    )}
                  </div>
                  <AppleBadge variant={burnStatusVariant[b.status] ?? "neutral"}>
                    {burnStatusLabel[b.status] ?? b.status}
                  </AppleBadge>
                </div>

                {/* Progress bar */}
                <div className="relative z-10">
                  <div className="flex justify-between text-caption mb-1.5" style={{ color: "var(--text-secondary)" }}>
                    <span className="tabular-nums">
                      {formatCurrency(b.current_spend_rmb)} / {formatCurrency(b.monthly_limit_rmb)}
                    </span>
                    <span className="font-semibold tabular-nums" style={{ color: statusColor }}>
                      {formatPercentage(b.spend_pct)}
                    </span>
                  </div>
                  <div className="h-3 rounded-full overflow-hidden" style={{ background: "var(--secondary)" }}>
                    <motion.div
                      className={cn("h-full rounded-full", barColor)}
                      initial={{ width: 0 }}
                      animate={{ width: `${pct * 100}%` }}
                      transition={{ duration: 0.7, delay: 0.2, ease: [0.25, 0.1, 0.25, 1] }}
                    />
                  </div>
                </div>

                {/* 天数信息 */}
                {(b.days_elapsed != null) && (
                  <div className="flex gap-4 text-caption relative z-10" style={{ color: "var(--text-tertiary)" }}>
                    <span>{t("budgets.daysElapsed", { count: b.days_elapsed ?? 0 })}</span>
                    <span>{t("budgets.daysRemaining", { count: b.days_remaining ?? 0 })}</span>
                    <span className="ml-auto flex items-center gap-1" style={{ color: statusColor }}>
                      <TrendingUp className="size-3" />
                      {formatCurrency(b.current_spend_rmb)}
                    </span>
                  </div>
                )}

                {/* Actions */}
                <div className="flex items-center justify-between pt-2 relative z-10" style={{ borderTop: "1px solid var(--border-color)" }}>
                  <div className="flex items-center gap-2">
                    <button
                      role="switch"
                      aria-checked={b.enabled}
                      className={cn(
                        "relative inline-flex h-6 w-10 shrink-0 rounded-full border-2 border-transparent transition-colors cursor-pointer",
                        b.enabled ? "bg-[var(--brand-accent)]" : "bg-[var(--text-tertiary)]/30",
                      )}
                      onClick={() => toggleMutation.mutate({ id: b.id, enabled: !b.enabled })}
                      disabled={toggleMutation.isPending}
                    >
                      <span className={cn(
                        "pointer-events-none inline-block size-5 rounded-full bg-white shadow transition-transform",
                        b.enabled ? "translate-x-4" : "translate-x-0",
                      )} />
                    </button>
                    <span className="text-caption" style={{ color: "var(--text-tertiary)" }}>
                      {b.enabled ? t("common.enabled") : t("common.disabled")}
                    </span>
                  </div>
                  <AppleButton
                    variant="ghost"
                    size="sm"
                    onClick={() => openEdit(b)}
                    title="编辑预算"
                  >
                    <Pencil className="size-3.5" />
                  </AppleButton>
                  <AppleButton
                    variant="ghost"
                    size="sm"
                    style={{ color: "var(--color-danger)" }}
                    onClick={() => {
                      if (confirm(t("budgets.deleteConfirm", { name: b.name }))) {
                        deleteMutation.mutate(b.id);
                      }
                    }}
                    disabled={deleteMutation.isPending}
                  >
                    <Trash2 className="size-4" />
                  </AppleButton>
                </div>
                </AppleCard>
              </motion.div>
            );
          })}
        </div>
      )}

      {/* ── Create Modal ── */}
      <AppleModal
        open={createOpen}
        onOpenChange={setCreateOpen}
        title={modalMode === "edit" ? "编辑预算" : t("budgets.createBudget")}
        footer={
          <div className="flex items-center gap-2">
            <AppleModalClose>
              <AppleButton variant="secondary" size="sm">{t("common.cancel")}</AppleButton>
            </AppleModalClose>
            <AppleButton variant="primary" size="sm" onClick={handleCreate} disabled={submitting}>
              {submitting ? <><Loader2 className="size-4 mr-1 animate-spin" />{modalMode === "edit" ? "更新中..." : t("common.creating")}</> : modalMode === "edit" ? "保存修改" : t("common.create")}
            </AppleButton>
          </div>
        }
      >
        <div className="space-y-4">
          {formError && (
            <div className="p-2.5 rounded-lg text-caption" style={{ background: "var(--color-danger)14", color: "var(--color-danger)" }}>
              {formError}
            </div>
          )}
          <div className="flex flex-col gap-1.5">
            <label className="text-body font-medium" style={{ color: "var(--text-primary)" }}>{t("budgets.form.name")}</label>
            <AppleInput value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder={t("budgets.placeholders.name")} />
          </div>
          <div className="flex flex-col gap-1.5">
            <label className="text-body font-medium" style={{ color: "var(--text-primary)" }}>{t("budgets.form.project")}</label>
            <Select value={form.project_name} onValueChange={(v) => setForm({ ...form, project_name: v ?? "" })}>
              <SelectTrigger><SelectValue placeholder={t("budgets.placeholders.selectProject")} /></SelectTrigger>
              <SelectContent>
                <SelectItem value="">{t("budgets.noProject")}</SelectItem>
                {projectNames?.map((p) => <SelectItem key={p} value={p}>{p}</SelectItem>)}
              </SelectContent>
            </Select>
          </div>
          <div className="flex flex-col gap-1.5">
            <label className="text-body font-medium" style={{ color: "var(--text-primary)" }}>{t("budgets.form.monthlyLimit")}</label>
            <div className="relative">
              <span className="absolute left-3 top-1/2 -translate-y-1/2 text-body pointer-events-none" style={{ color: "var(--text-secondary)" }}>¥</span>
              <AppleInput type="number" value={String(form.monthly_limit)} onChange={(e) => setForm({ ...form, monthly_limit: Number(e.target.value) || 0 })} className="pl-8" />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div className="flex flex-col gap-1.5">
              <label className="text-body font-medium" style={{ color: "var(--text-primary)" }}>{t("budgets.form.warningPct")}</label>
              <AppleInput type="number" value={String(form.warning_pct)} onChange={(e) => setForm({ ...form, warning_pct: Number(e.target.value) || 0 })} />
            </div>
            <div className="flex flex-col gap-1.5">
              <label className="text-body font-medium" style={{ color: "var(--text-primary)" }}>{t("budgets.form.criticalPct")}</label>
              <AppleInput type="number" value={String(form.critical_pct)} onChange={(e) => setForm({ ...form, critical_pct: Number(e.target.value) || 0 })} />
            </div>
          </div>
          <div className="flex flex-col gap-1.5">
            <label className="text-body font-medium" style={{ color: "var(--text-primary)" }}>{t("budgets.form.notificationChannels")}</label>
            <AppleInput value={form.notification_channels} onChange={(e) => setForm({ ...form, notification_channels: e.target.value })} placeholder={t("budgets.placeholders.channels")} />
          </div>
        </div>
      </AppleModal>
    </motion.div>
  );
}
