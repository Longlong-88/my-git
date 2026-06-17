import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import {
  useOptimizationRules,
  useRuleTemplates,
  useOptimizationLog,
  useSavingsByType,
  useAutoApplySummary,
  useAutoApplyCandidates,
} from "@/hooks/use-optimization";
import { optimizationApi } from "@/services/api";
import { PageHeader } from "@/components/page-header";
import { PageMeta } from "@/components/page-meta";
import { GlassCard } from "@/components/ui/glass-card";
import { GlassButton } from "@/components/ui/glass-button";
import { GlassInput } from "@/components/ui/glass-input";
import { GlassBadge } from "@/components/ui/glass-badge";
import { GlassModal, GlassModalClose } from "@/components/ui/glass-modal";
import { GlassTabs } from "@/components/ui/glass-tabs";
import { GlassSkeleton } from "@/components/ui/glass-skeleton";
import { StatusDisplay } from "@/components/status-display";
import { StatsCard } from "@/components/stats-card";
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from "@/components/ui/table";
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from "@/components/ui/select";
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, Cell,
} from "recharts";
import { formatCurrency } from "@/lib/format";
import { cn } from "@/lib/utils";
import { notify } from "@/lib/toast";
import {
  Plus, Trash2, Loader2, Gauge, ShieldCheck, Pencil, Lock, Play, CheckCircle,
} from "lucide-react";
import type { RuleItem, RuleCreate, RuleUpdate, RuleTemplate, OptimizationLogItem, AutoApplyCandidate, OptimizationSavingsItem } from "@/types/api";

const SEED_RULE_IDS = new Set([1, 2, 3, 4, 5, 6, 7, 8]);

const severityVariant: Record<string, "success" | "warning" | "danger" | "info"> = {
  low: "success",
  medium: "warning",
  high: "danger",
  critical: "danger",
};

const typeLabelKeys: Record<string, string> = {
  prompt_length: "optimization.typeLabels.prompt_length",
  model_selection: "optimization.typeLabels.model_selection",
  cache_miss: "optimization.typeLabels.cache_miss",
  tool_overuse: "optimization.typeLabels.tool_overuse",
  repetition: "optimization.typeLabels.repetition",
  usage_pattern: "optimization.typeLabels.usage_pattern",
  custom_sql: "optimization.typeLabels.custom_sql",
};

const BAR_COLORS = ["var(--brand-accent)", "#34c759", "#ff9500", "#5856d6", "#ff3b30"];

export default function OptimizationPage() {
  const { t } = useTranslation();
  const queryClient = useQueryClient();

  // Modal state
  const [modalOpen, setModalOpen] = useState(false);
  const [editingRule, setEditingRule] = useState<RuleItem | null>(null);
  const [form, setForm] = useState<RuleCreate>({
    rule_name: "", rule_type: "prompt_length", condition_sql: "",
    threshold: 0, suggestion: "", severity: "medium",
  });
  const [formError, setFormError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [testResult, setTestResult] = useState<{ valid: boolean; total_violations: number; error: string | null } | null>(null);

  // Data queries
  const rules = useOptimizationRules();
  const templates = useRuleTemplates();
  const optLog = useOptimizationLog();
  const savingsByType = useSavingsByType();
  const autoSummary = useAutoApplySummary();
  const autoCandidates = useAutoApplyCandidates();

  // Mutations
  const toggleMutation = useMutation({
    mutationFn: ({ id, enabled }: { id: number; enabled: boolean }) => optimizationApi.toggleRule(id, enabled),
    onSuccess: (_, { enabled }) => {
      queryClient.invalidateQueries({ queryKey: ["rules"] });
      notify.success(enabled ? "规则已启用" : "规则已禁用");
    },
    onError: (err) => notify.error(err instanceof Error ? err.message : "切换规则失败"),
  });
  const deleteMutation = useMutation({
    mutationFn: (id: number) => optimizationApi.deleteRule(id),
    onSuccess: () => { queryClient.invalidateQueries({ queryKey: ["rules"] }); notify.success("规则已删除"); },
    onError: (err) => notify.error(err instanceof Error ? err.message : "删除规则失败"),
  });
  const markAppliedMutation = useMutation({
    mutationFn: (logId: number) => optimizationApi.markApplied(logId),
    onSuccess: () => { queryClient.invalidateQueries({ queryKey: ["optimizationLog"] }); notify.success("已标记为已应用"); },
    onError: (err) => notify.error(err instanceof Error ? err.message : "标记应用失败"),
  });

  // Stats
  const enabledCount = (rules.data as RuleItem[])?.filter((r) => r.enabled).length ?? 0;
  const customCount = (rules.data as RuleItem[])?.filter((r) => !SEED_RULE_IDS.has(r.id)).length ?? 0;

  const openCreate = () => {
    setEditingRule(null);
    setForm({ rule_name: "", rule_type: "token_waste", condition_sql: "", threshold: 0, suggestion: "", severity: "medium" });
    setTestResult(null);
    setFormError("");
    setModalOpen(true);
  };

  const openEdit = (rule: RuleItem) => {
    if (SEED_RULE_IDS.has(rule.id)) return;
    setEditingRule(rule);
    setForm({
      rule_name: rule.name,
      rule_type: rule.type,
      condition_sql: "", // Not available from list response
      threshold: rule.threshold,
      suggestion: rule.suggestion,
      severity: rule.severity,
    });
    setTestResult(null);
    setFormError("");
    setModalOpen(true);
  };

  const handleSave = async () => {
    if (!form.rule_name.trim()) { setFormError(t("optimization.nameRequired")); return; }
    setSubmitting(true);
    setFormError("");
    try {
      if (editingRule) {
        const updateBody: RuleUpdate = {
          rule_name: form.rule_name, rule_type: form.rule_type,
          threshold: form.threshold, suggestion: form.suggestion,
          severity: form.severity,
        };
        if (form.condition_sql) updateBody.condition_sql = form.condition_sql;
        await optimizationApi.updateRule(editingRule.id, updateBody);
      } else {
        await optimizationApi.createRule(form);
      }
      queryClient.invalidateQueries({ queryKey: ["rules"] });
      notify.success(editingRule ? "规则已更新" : "规则已创建");
      setModalOpen(false);
    } catch (err) {
      const msg = err instanceof Error ? err.message : t("optimization.saveFailed");
      setFormError(msg);
      notify.error(msg);
    } finally {
      setSubmitting(false);
    }
  };

  const handleTest = async () => {
    try {
      const result = await optimizationApi.testRule(form);
      setTestResult({ valid: result.valid, total_violations: result.total_violations, error: result.error });
      notify.info("规则测试完成");
    } catch (err) {
      const msg = err instanceof Error ? err.message : t("optimization.testFailed");
      setTestResult({ valid: false, total_violations: 0, error: msg });
      notify.error(msg);
    }
  };

  return (
    <div className="space-y-6">
      <PageMeta titleKey="pageTitle.optimization" />
      <PageHeader
        title={t("nav.optimization")}
        actions={
          <GlassButton glassVariant="filled" size="sm" onClick={openCreate}>
            <Plus className="size-4 mr-1" />{t("optimization.createRule")}
          </GlassButton>
        }
      />

      {/* 统计行 */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-4">
        <StatsCard
          title={t("optimization.stats.totalRules")}
          value={(rules.data as RuleItem[])?.length ?? 0}
          icon={<Gauge className="size-4 text-[var(--brand-accent)]" />}
          accentColor="blue"
        />
        <StatsCard
          title={t("optimization.stats.enabled")}
          value={enabledCount}
          icon={<ShieldCheck className="size-4 text-[var(--color-success)]" />}
          accentColor="green"
        />
        <StatsCard
          title={t("optimization.stats.customRules")}
          value={customCount}
          icon={<Pencil className="size-4 text-purple-500" />}
          accentColor="purple"
        />
      </div>

      {/* Rules Table */}
      {rules.isLoading ? <GlassSkeleton variant="text" lines={6} /> :
       rules.error ? <StatusDisplay variant="error" title={t("common.networkError")} description={rules.error.message} onAction={() => rules.refetch()} /> :
       !Array.isArray(rules.data) || rules.data.length === 0 ? <StatusDisplay variant="empty" title={t("optimization.noRules")} /> :
       <GlassCard className="overflow-hidden">
         <Table>
           <TableHeader>
             <TableRow>
               <TableHead>{t("optimization.table.ruleName")}</TableHead>
               <TableHead>{t("optimization.table.type")}</TableHead>
               <TableHead>{t("optimization.table.severity")}</TableHead>
               <TableHead>{t("optimization.table.suggestion")}</TableHead>
               <TableHead>{t("optimization.table.status")}</TableHead>
               <TableHead>{t("optimization.table.actions")}</TableHead>
             </TableRow>
           </TableHeader>
           <TableBody>
             {(rules.data as RuleItem[]).map((r) => {
               const isSeed = SEED_RULE_IDS.has(r.id);
               return (
                 <TableRow key={r.id}>
                   <TableCell className="flex items-center gap-1.5">
                     {isSeed && <Lock className="size-3 text-muted-foreground" />}
                     <span className="font-medium text-sm">{r.name}</span>
                   </TableCell>
                   <TableCell>
                     <GlassBadge variant="info">{t(typeLabelKeys[r.type] ?? r.type)}</GlassBadge>
                   </TableCell>
                   <TableCell>
                     <GlassBadge variant={severityVariant[r.severity] ?? "info"}>
                       {r.severity}
                     </GlassBadge>
                   </TableCell>
                   <TableCell className="max-w-48 truncate text-xs">{r.suggestion ?? "-"}</TableCell>
                   <TableCell>
                     <button
                       role="switch"
                       aria-checked={r.enabled}
                       className={cn(
                         "relative inline-flex h-5 w-9 shrink-0 rounded-full border-2 border-transparent transition-colors cursor-pointer",
                         r.enabled ? "bg-[var(--brand-accent)]" : "bg-muted/50",
                       )}
                       onClick={() => toggleMutation.mutate({ id: r.id, enabled: !r.enabled })}
                     >
                       <span className={cn("pointer-events-none inline-block size-4 rounded-full bg-white shadow transition-transform", r.enabled ? "translate-x-4" : "translate-x-0")} />
                     </button>
                   </TableCell>
                   <TableCell>
                     <div className="flex items-center gap-1">
                       <GlassButton
                         glassVariant="ghost" size="sm"
                         className={isSeed ? "opacity-30 cursor-not-allowed" : ""}
                         onClick={() => openEdit(r)}
                         disabled={isSeed}
                       >
                         <Pencil className="size-3.5" />
                       </GlassButton>
                       <GlassButton
                         glassVariant="ghost" size="sm"
                         className={isSeed ? "opacity-30 cursor-not-allowed text-destructive" : "text-destructive"}
                         onClick={() => { if (!isSeed && confirm(t("optimization.deleteConfirm", { name: r.name }))) deleteMutation.mutate(r.id); }}
                         disabled={isSeed}
                       >
                         <Trash2 className="size-3.5" />
                       </GlassButton>
                     </div>
                   </TableCell>
                 </TableRow>
               );
             })}
           </TableBody>
         </Table>
       </GlassCard>}

      {/* Tabs: Templates / Log / Auto Apply */}
      <GlassTabs
        defaultValue="templates"
        tabs={[
          {
            value: "templates", label: t("optimization.tabs.templates"),
            content: (
              <>
                {templates.isLoading ? <GlassSkeleton variant="text" lines={4} /> :
                 templates.error ? <StatusDisplay variant="error" description={templates.error.message} onAction={() => templates.refetch()} /> :
                 !Array.isArray(templates.data) || templates.data.length === 0 ? <StatusDisplay variant="empty" title={t("optimization.noTemplates")} /> :
                 <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                   {(templates.data as RuleTemplate[]).map((tpl) => (
                     <GlassCard key={tpl.name} className="p-4 flex flex-col gap-2">
                       <div className="flex items-center justify-between">
                         <span className="font-medium text-sm">{tpl.name}</span>
                         <GlassBadge variant="info">{tpl.rule_type}</GlassBadge>
                       </div>
                       <p className="text-xs text-muted-foreground">{tpl.description}</p>
                       <GlassButton glassVariant="outlined" size="sm" className="self-start mt-1"
                         onClick={() => {
                           setForm({
                             rule_name: tpl.name || "",
                             rule_type: tpl.rule_type || "prompt_length",
                             condition_sql: tpl.condition_sql || "",
                             threshold: tpl.threshold || 0,
                             suggestion: tpl.suggestion || "",
                             severity: tpl.severity || "medium",
                           });
                           setEditingRule(null);
                           setTestResult(null);
                           setFormError("");
                           setModalOpen(true);
                         }}>
                         {t("optimization.useTemplate")}
                       </GlassButton>
                     </GlassCard>
                   ))}
                 </div>}
              </>
            ),
          },
          {
            value: "log", label: t("optimization.tabs.log"),
            content: (
              <>
                {optLog.isLoading ? <GlassSkeleton variant="text" lines={6} /> :
                 optLog.error ? <StatusDisplay variant="error" description={optLog.error.message} onAction={() => optLog.refetch()} /> :
                 !Array.isArray(optLog.data) || optLog.data.length === 0 ? <StatusDisplay variant="empty" title={t("optimization.noLogs")} /> :
                 <GlassCard className="overflow-hidden">
                   <Table>
                     <TableHeader>
                       <TableRow>
                         <TableHead>{t("optimization.logTable.time")}</TableHead>
                         <TableHead>{t("optimization.logTable.rule")}</TableHead>
                         <TableHead>{t("optimization.logTable.session")}</TableHead>
                         <TableHead>{t("optimization.logTable.finding")}</TableHead>
                         <TableHead>{t("optimization.logTable.severity")}</TableHead>
                         <TableHead>{t("optimization.logTable.savings")}</TableHead>
                         <TableHead>{t("optimization.logTable.applied")}</TableHead>
                       </TableRow>
                     </TableHeader>
                     <TableBody>
                       {(optLog.data as OptimizationLogItem[]).map((entry) => (
                         <TableRow key={entry.id}>
                           <TableCell className="text-xs">{entry.created_at ?? "-"}</TableCell>
                           <TableCell>{entry.rule_name ?? "-"}</TableCell>
                           <TableCell className="font-mono text-xs max-w-20 truncate">{entry.session_id.slice(0, 10)}...</TableCell>
                           <TableCell className="text-xs max-w-32 truncate">{entry.pattern ?? "-"}</TableCell>
                           <TableCell>
                             <GlassBadge variant={severityVariant[entry.severity] ?? "info"}>
                               {entry.severity ?? "-"}
                             </GlassBadge>
                           </TableCell>
                           <TableCell className="text-[var(--color-success)]">{formatCurrency(entry.savings_rmb)}</TableCell>
                           <TableCell>
                             {entry.was_applied ? (
                               <GlassBadge variant="success">{t("optimization.logTable.applied")}</GlassBadge>
                             ) : (
                               <GlassButton
                                 glassVariant="outlined" size="sm"
                                 onClick={() => markAppliedMutation.mutate(entry.id)}
                                 disabled={markAppliedMutation.isPending}
                               >
                                 <CheckCircle className="size-3 mr-1" />{t("optimization.markApplied")}
                               </GlassButton>
                             )}
                           </TableCell>
                         </TableRow>
                       ))}
                     </TableBody>
                   </Table>
                 </GlassCard>}
              </>
            ),
          },
          {
            value: "auto", label: t("optimization.tabs.autoApply"),
            content: (
              <div className="space-y-4">
                {/* Auto Apply Summary */}
                {autoSummary.isLoading ? <GlassSkeleton variant="card" /> :
                 autoSummary.error ? <StatusDisplay variant="error" description={autoSummary.error.message} /> :
                 autoSummary.data ? (
                   <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
                     {([{k: "total", label: t("optimization.autoApplyCards.total")}, {k: "applied", label: t("optimization.autoApplyCards.applied")}, {k: "unapplied", label: t("optimization.autoApplyCards.unapplied")}, {k: "pending_savings", label: t("optimization.autoApplyCards.pendingSavings")}] as const).map(({k, label}) => (
                       <GlassCard key={k} className="p-3 text-center">
                         <span className="text-xs text-muted-foreground block">{label}</span>
                         <span className="text-lg font-semibold">
                           {k === "pending_savings" ? formatCurrency(autoSummary.data[k] as number) : String(autoSummary.data[k] ?? 0)}
                         </span>
                       </GlassCard>
                     ))}
                   </div>
                 ) : null}

                {/* Candidates */}
                {autoCandidates.isLoading ? <GlassSkeleton variant="text" lines={4} /> :
                 autoCandidates.error ? <StatusDisplay variant="error" description={autoCandidates.error.message} /> :
                 !Array.isArray(autoCandidates.data) || autoCandidates.data.length === 0 ? <StatusDisplay variant="empty" title={t("optimization.noCandidates")} /> :
                 <GlassCard className="overflow-hidden">
                   <Table>
                     <TableHeader>
                       <TableRow>
                         <TableHead>{t("optimization.ruleTableHeader.candidatesRule")}</TableHead>
                         <TableHead>{t("optimization.ruleTableHeader.candidatesSession")}</TableHead>
                         <TableHead>{t("optimization.ruleTableHeader.candidatesSavings")}</TableHead>
                         <TableHead>{t("optimization.ruleTableHeader.candidatesConfidence")}</TableHead>
                       </TableRow>
                     </TableHeader>
                     <TableBody>
                       {(autoCandidates.data as AutoApplyCandidate[]).map((c) => (
                         <TableRow key={c.log_id}>
                           <TableCell>{c.rule_name ?? "-"}</TableCell>
                           <TableCell className="font-mono text-xs">{c.session_id.slice(0, 12)}...</TableCell>
                           <TableCell className="text-[var(--color-success)]">{formatCurrency(c.potential_savings_rmb)}</TableCell>
                           <TableCell>{(c.confidence * 100).toFixed(1)}%</TableCell>
                         </TableRow>
                       ))}
                     </TableBody>
                   </Table>
                 </GlassCard>}

                <GlassButton
                  glassVariant="filled"
                  onClick={() => optimizationApi.autoApply({ dry_run: false }).then(() => {
                    queryClient.invalidateQueries({ queryKey: ["autoApplyCandidates"] });
                    queryClient.invalidateQueries({ queryKey: ["autoApplySummary"] });
                    notify.success("自动应用完成");
                  }).catch((err: unknown) => notify.error(err instanceof Error ? err.message : "自动应用失败"))}
                >
                  <Play className="size-4 mr-1" />{t("optimization.autoApply")}
                </GlassButton>
              </div>
            ),
          },
        ]}
      />

      {/* Savings by Type chart */}
      <GlassCard className="p-4">
        <h4 className="text-sm font-medium text-muted-foreground mb-3">{t("optimization.savingsByType")}</h4>
        {savingsByType.isLoading ? <GlassSkeleton variant="chart" /> :
         savingsByType.error ? <StatusDisplay variant="error" description={savingsByType.error.message} /> :
         !Array.isArray(savingsByType.data) || savingsByType.data.length === 0 ? <StatusDisplay variant="empty" title={t("optimization.noData")} /> :
         <ResponsiveContainer width="100%" height={240}>
           <BarChart data={savingsByType.data as OptimizationSavingsItem[]} layout="vertical" margin={{ left: 60 }}>
             <CartesianGrid strokeDasharray="3 3" stroke="var(--glass-border)" horizontal={false} />
             <XAxis type="number" tick={{ fontSize: 11 }} tickLine={false} axisLine={false}
               tickFormatter={(v: number) => `¥${v.toFixed(0)}`} />
             <YAxis type="category" dataKey="rule_type" tick={{ fontSize: 11 }} tickLine={false} axisLine={false} width={80} />
             <Tooltip contentStyle={{ background: "var(--glass-bg)", backdropFilter: "var(--glass-blur)", border: "1px solid var(--glass-border)", borderRadius: 12, fontSize: 12 }}
               formatter={((value: unknown) => [formatCurrency(Number(value) || 0), t("common.savings")]) as never} />
             <Bar dataKey="total_savings" radius={[0, 4, 4, 0]}>
               {(savingsByType.data as OptimizationSavingsItem[]).map((_, i) => <Cell key={i} fill={BAR_COLORS[i % BAR_COLORS.length]} />)}
             </Bar>
           </BarChart>
         </ResponsiveContainer>}
      </GlassCard>

      {/* Create/Edit Modal */}
      <GlassModal
        open={modalOpen}
        onOpenChange={setModalOpen}
        title={editingRule ? t("optimization.editRule") : t("optimization.createRule")}
        footer={
          <div className="flex items-center gap-2">
            <GlassModalClose>
              <GlassButton glassVariant="outlined" size="sm">{t("common.cancel")}</GlassButton>
            </GlassModalClose>
            <GlassButton glassVariant="ghost" size="sm" onClick={handleTest} disabled={submitting}>
              {t("optimization.testRule")}
            </GlassButton>
            <GlassButton glassVariant="filled" size="sm" onClick={handleSave} disabled={submitting}>
              {submitting ? <><Loader2 className="size-4 mr-1 animate-spin" />{t("common.saving")}</> : t("common.save")}
            </GlassButton>
          </div>
        }
      >
        <div className="space-y-4 max-h-[60vh] overflow-y-auto pr-1">
          {formError && <div className="p-2.5 rounded-lg bg-destructive/10 text-destructive text-sm">{formError}</div>}
          {testResult && (
            <div className={cn("p-2.5 rounded-lg text-sm", testResult.valid ? "bg-[var(--color-success)]/10 text-[var(--color-success)]" : "bg-destructive/10 text-destructive")}>
              {testResult.valid ? t("optimization.violationsDetected", { count: testResult.total_violations }) : `错误：${testResult.error}`}
            </div>
          )}

          <div className="flex flex-col gap-1.5">
            <label className="text-sm font-medium">{t("optimization.form.ruleName")}</label>
            <GlassInput value={form.rule_name} onChange={(e) => setForm({ ...form, rule_name: e.target.value })} placeholder={t("optimization.form.namePlaceholder")} />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div className="flex flex-col gap-1.5">
              <label className="text-sm font-medium">{t("optimization.form.type")}</label>
              <Select value={form.rule_type} onValueChange={(v) => setForm({ ...form, rule_type: v ?? "prompt_length" })}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>
                  {Object.entries(typeLabelKeys).map(([k]) => <SelectItem key={k} value={k}>{t(typeLabelKeys[k])}</SelectItem>)}
                </SelectContent>
              </Select>
            </div>
            <div className="flex flex-col gap-1.5">
              <label className="text-sm font-medium">{t("optimization.form.severity")}</label>
              <Select value={form.severity} onValueChange={(v) => setForm({ ...form, severity: v ?? "medium" })}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="low">{t("severity.low")}</SelectItem>
                  <SelectItem value="medium">{t("severity.medium")}</SelectItem>
                  <SelectItem value="high">{t("severity.high")}</SelectItem>
                  <SelectItem value="critical">{t("severity.critical")}</SelectItem>
                </SelectContent>
              </Select>
            </div>
          </div>

          <div className="flex flex-col gap-1.5">
            <label className="text-sm font-medium">{t("optimization.form.sqlCondition")}</label>
            <GlassInput value={form.condition_sql} onChange={(e) => setForm({ ...form, condition_sql: e.target.value })} placeholder={t("optimization.form.sqlPlaceholder")} />
          </div>

          <div className="flex flex-col gap-1.5">
            <label className="text-sm font-medium">{t("optimization.form.threshold")}</label>
            <GlassInput type="number" value={String(form.threshold)} onChange={(e) => setForm({ ...form, threshold: Number(e.target.value) || 0 })} />
          </div>

          <div className="flex flex-col gap-1.5">
            <label className="text-sm font-medium">{t("optimization.form.suggestionLabel")}</label>
            <GlassInput value={form.suggestion} onChange={(e) => setForm({ ...form, suggestion: e.target.value })} placeholder={t("optimization.form.suggestionPlaceholder")} />
          </div>
        </div>
      </GlassModal>
    </div>
  );
}
