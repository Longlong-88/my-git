import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { motion } from "framer-motion";
import {
  useOptimizationRules,
  useRuleTemplates,
  useOptimizationLog,
  useSavingsByType,
  useAutoApplySummary,
  useAutoApplyCandidates,
} from "@/hooks/use-optimization";
import { optimizationApi } from "@/services/api";
import { PageMeta } from "@/components/page-meta";
import { AppleCard } from "@/components/ui/apple-card";
import { AppleButton } from "@/components/ui/apple-button";
import { AppleInput } from "@/components/ui/apple-input";
import { AppleBadge } from "@/components/ui/apple-badge";
import { AppleModal, AppleModalClose } from "@/components/ui/apple-modal";
import { AppleTabs } from "@/components/ui/apple-tabs";
import { AppleSkeleton } from "@/components/ui/apple-skeleton";
import { StatusDisplay } from "@/components/status-display";
import { KpiCard } from "@/components/ui/kpi-card";
import { EmptyState } from "@/components/empty-state";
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
import { CHART_COLORS_5 } from "@/lib/chart-colors";
import {
  Inbox, Plus, Trash2, Loader2, Pencil, Lock, Play, Zap,
  Eye, RotateCcw, SquareCheck, History,
} from "lucide-react";
import type { RuleItem, RuleCreate, RuleUpdate, RuleTemplate, OptimizationLogItem, AutoApplyCandidate, OptimizationSavingsItem, ExecuteResult, OptimizationActionItem, BatchExecuteResult } from "@/types/api";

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

function useRuleDisplayName(t: ReturnType<typeof useTranslation>["t"]) {
  return (name: string) => t(`optimization.ruleNames.${name}`, name);
}

function useTemplateDisplayName(t: ReturnType<typeof useTranslation>["t"]) {
  return (name: string) => t(`optimization.templateNames.${name}`, name);
}

function useTemplateDescription(t: ReturnType<typeof useTranslation>["t"]) {
  return (name: string) => t(`optimization.templateDescriptions.${name}`, name);
}

function usePatternDisplay(t: ReturnType<typeof useTranslation>["t"]) {
  return (entry: { pattern?: string; pattern_key?: string | null; pattern_params?: Record<string, string | number> | null }) => {
    if (entry.pattern_key) {
      const key = `analysis.recommendationPatterns.${entry.pattern_key}`;
      const params = entry.pattern_params ?? {};
      return t(key, { ...params, defaultValue: entry.pattern ?? "" });
    }
    return entry.pattern ?? "-";
  };
}

export default function OptimizationPage() {
  const { t } = useTranslation();
  const ruleDisplayName = useRuleDisplayName(t);
  const templateDisplayName = useTemplateDisplayName(t);
  const templateDescription = useTemplateDescription(t);
  const patternDisplay = usePatternDisplay(t);
  const queryClient = useQueryClient();

  const [modalOpen, setModalOpen] = useState(false);
  const [editingRule, setEditingRule] = useState<RuleItem | null>(null);
  const [form, setForm] = useState<RuleCreate>({
    rule_name: "", rule_type: "prompt_length", condition_sql: "",
    threshold: 0, suggestion: "", severity: "medium",
  });
  const [formError, setFormError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [testResult, setTestResult] = useState<{ valid: boolean; total_violations: number; error: string | null } | null>(null);
  // 操作执行状态
  const [selectedLogIds, setSelectedLogIds] = useState<Set<number>>(new Set());
  const [previewModalOpen, setPreviewModalOpen] = useState(false);
  const [previewResult, setPreviewResult] = useState<ExecuteResult | null>(null);
  const [executingLogId, setExecutingLogId] = useState<number | null>(null);
  const [batchExecuting, setBatchExecuting] = useState(false);
  const [actionHistory, setActionHistory] = useState<OptimizationActionItem[]>([]);
  const [historyLoading, setHistoryLoading] = useState(false);

  const rules = useOptimizationRules();
  const templates = useRuleTemplates();
  const optLog = useOptimizationLog();
  const savingsByType = useSavingsByType();
  const autoSummary = useAutoApplySummary();
  const autoCandidates = useAutoApplyCandidates();

  const toggleMutation = useMutation({
    mutationFn: ({ id, enabled }: { id: number; enabled: boolean }) => optimizationApi.toggleRule(id, enabled),
    onSuccess: (_, { enabled }) => {
      queryClient.invalidateQueries({ queryKey: ["rules"] });
      notify.success(enabled ? t("optimization.notify.ruleEnabled") : t("optimization.notify.ruleDisabled"));
    },
    onError: (err) => notify.error(err instanceof Error ? err.message : t("optimization.notify.toggleFailed")),
  });
  const deleteMutation = useMutation({
    mutationFn: (id: number) => optimizationApi.deleteRule(id),
    onSuccess: () => { queryClient.invalidateQueries({ queryKey: ["rules"] }); notify.success(t("optimization.notify.ruleDeleted")); },
    onError: (err) => notify.error(err instanceof Error ? err.message : t("optimization.notify.deleteFailed")),
  });
  const executeMutation = useMutation({
    mutationFn: ({ logId, dryRun }: { logId: number; dryRun: boolean }) =>
      optimizationApi.executeFinding(logId, dryRun),
    onSuccess: (data, { dryRun }) => {
      if (dryRun) {
        setPreviewResult(data);
      } else {
        queryClient.invalidateQueries({ queryKey: ["optimizationLog"] });
        queryClient.invalidateQueries({ queryKey: ["autoApplySummary"] });
        setPreviewModalOpen(false);
        notify.success(t("optimization.notify.executeSuccess", { action: data.action_type }));
      }
    },
    onError: (err) => notify.error(err instanceof Error ? err.message : t("optimization.notify.executeFailed")),
  });
  const previewMutation = useMutation({
    mutationFn: (logId: number) => optimizationApi.previewExecution(logId),
    onSuccess: (data) => {
      setPreviewResult(data);
      setPreviewModalOpen(true);
    },
    onError: (err) => notify.error(err instanceof Error ? err.message : t("optimization.notify.previewFailed")),
  });
  const batchExecuteMutation = useMutation({
    mutationFn: (body: { log_ids: number[]; dry_run: boolean }) =>
      optimizationApi.batchExecute(body),
    onSuccess: (data: BatchExecuteResult) => {
      queryClient.invalidateQueries({ queryKey: ["optimizationLog"] });
      queryClient.invalidateQueries({ queryKey: ["autoApplySummary"] });
      setSelectedLogIds(new Set());
      setBatchExecuting(false);
      notify.success(t("optimization.notify.batchSuccess", { executed: data.executed, total: data.total_actions }));
    },
    onError: (err) => {
      setBatchExecuting(false);
      notify.error(err instanceof Error ? err.message : t("optimization.notify.batchFailed"));
    },
  });

  const loadActionHistory = async () => {
    setHistoryLoading(true);
    try {
      const data = await optimizationApi.actionHistory(50, 0);
      setActionHistory(data);
    } catch {
      notify.error(t("optimization.notify.historyFailed"));
    } finally {
      setHistoryLoading(false);
    }
  };

  const handlePreview = (logId: number) => {
    setExecutingLogId(logId);
    previewMutation.mutate(logId);
  };

  const handleExecute = (logId: number) => {
    setExecutingLogId(logId);
    executeMutation.mutate({ logId, dryRun: false });
  };

  const handleBatchPreview = async () => {
    if (selectedLogIds.size === 0) return;
    setBatchExecuting(true);
    batchExecuteMutation.mutate({ log_ids: [...selectedLogIds], dry_run: true });
  };

  const handleBatchExecute = async () => {
    if (selectedLogIds.size === 0) return;
    setBatchExecuting(true);
    batchExecuteMutation.mutate({ log_ids: [...selectedLogIds], dry_run: false });
  };

  const toggleSelectLog = (logId: number) => {
    setSelectedLogIds((prev) => {
      const next = new Set(prev);
      if (next.has(logId)) next.delete(logId); else next.add(logId);
      return next;
    });
  };

  const toggleSelectAll = (logs: OptimizationLogItem[]) => {
    const unapplied = logs.filter((l) => !l.was_applied);
    if (selectedLogIds.size === unapplied.length && unapplied.length > 0) {
      setSelectedLogIds(new Set());
    } else {
      setSelectedLogIds(new Set(unapplied.map((l) => l.id)));
    }
  };

  const enabledCount = (rules.data as RuleItem[])?.filter((r) => r.enabled).length ?? 0;
  const customCount = (rules.data as RuleItem[])?.filter((r) => !SEED_RULE_IDS.has(r.id)).length ?? 0;

  const openCreate = () => {
    setEditingRule(null);
    setForm({ rule_name: "", rule_type: "prompt_length", condition_sql: "", threshold: 0, suggestion: "", severity: "medium" });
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
      condition_sql: "",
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
      notify.success(editingRule ? t("optimization.notify.ruleUpdated") : t("optimization.notify.ruleCreated"));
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
      notify.info(t("optimization.notify.ruleTested"));
    } catch (err) {
      const msg = err instanceof Error ? err.message : t("optimization.testFailed");
      setTestResult({ valid: false, total_violations: 0, error: msg });
      notify.error(msg);
    }
  };

  return (
    <motion.div
      className="space-y-6"
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.2, ease: [0.25, 0.1, 0.25, 1] }}
    >
      <PageMeta titleKey="pageTitle.optimization" />

      {/* ── 页面标题 + 操作 ── */}
      <div className="flex items-center justify-between flex-wrap gap-4">
        <div>
          <h1 className="text-display" style={{ color: "var(--text-primary)" }}>
            {t("nav.optimization")}
          </h1>
          <p className="text-body mt-1" style={{ color: "var(--text-tertiary)" }}>
            {enabledCount} {t("optimization.stats.enabled")} · {customCount} {t("optimization.stats.customRules")}
          </p>
        </div>
        <AppleButton variant="primary" size="sm" onClick={openCreate}>
          <Plus className="size-4 mr-1" />{t("optimization.createRule")}
        </AppleButton>
      </div>

      {/* ── 统计行 ── */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-4">
        <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.3, delay: 0.05, ease: [0.25, 0.1, 0.25, 1] }}>
          <KpiCard
            label={t("optimization.stats.totalRules")}
            value={(rules.data as RuleItem[])?.length ?? 0}
            accent
            accentColor="blue"
          />
        </motion.div>
        <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.3, delay: 0.1, ease: [0.25, 0.1, 0.25, 1] }}>
          <KpiCard
            label={t("optimization.stats.enabled")}
            value={enabledCount}
            accent
            accentColor="green"
          />
        </motion.div>
        <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.3, delay: 0.15, ease: [0.25, 0.1, 0.25, 1] }}>
          <KpiCard
            label={t("optimization.stats.customRules")}
            value={customCount}
            accent
            accentColor="purple"
          />
        </motion.div>
      </div>

      {/* ── 规则表格 ── */}
      {rules.isLoading ? <AppleSkeleton variant="text" lines={6} /> :
       rules.error ? <StatusDisplay variant="error" title={t("common.networkError")} description={rules.error.message} onAction={() => rules.refetch()} /> :
       !Array.isArray(rules.data) || rules.data.length === 0 ? <EmptyState icon={Inbox} title={t("optimization.noRules")} /> :
       <motion.div
         initial={{ opacity: 0, y: 8 }}
         animate={{ opacity: 1, y: 0 }}
         transition={{ duration: 0.3, delay: 0.15, ease: [0.25, 0.1, 0.25, 1] }}
       >
         <AppleCard noPadding className="overflow-hidden overflow-x-auto">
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
                       {isSeed && <Lock className="size-3" style={{ color: "var(--text-tertiary)" }} />}
                       <span className="font-medium text-body" style={{ color: "var(--text-primary)" }}>{ruleDisplayName(r.name)}</span>
                     </TableCell>
                     <TableCell>
                       <AppleBadge variant="info">{t(typeLabelKeys[r.type] ?? r.type)}</AppleBadge>
                     </TableCell>
                     <TableCell>
                       <AppleBadge variant={severityVariant[r.severity] ?? "info"}>
                         {t(`severity.${r.severity}`, r.severity)}
                       </AppleBadge>
                     </TableCell>
                     <TableCell className="max-w-48 truncate text-caption">{r.suggestion ?? "-"}</TableCell>
                     <TableCell>
                       <button
                         role="switch"
                         aria-checked={r.enabled}
                         className={cn(
                           "relative inline-flex h-5 w-9 shrink-0 rounded-full border-2 border-transparent transition-colors cursor-pointer",
                           r.enabled ? "bg-[var(--brand-accent)]" : "bg-[var(--text-tertiary)]/30",
                         )}
                         onClick={() => toggleMutation.mutate({ id: r.id, enabled: !r.enabled })}
                       >
                         <span className={cn("pointer-events-none inline-block size-4 rounded-full bg-white shadow transition-transform", r.enabled ? "translate-x-4" : "translate-x-0")} />
                       </button>
                     </TableCell>
                     <TableCell>
                       <div className="flex items-center gap-1">
                         <AppleButton
                           variant="ghost" size="sm"
                           className={isSeed ? "opacity-30 cursor-not-allowed" : ""}
                           onClick={() => openEdit(r)}
                           disabled={isSeed}
                         >
                           <Pencil className="size-3.5" />
                         </AppleButton>
                         <AppleButton
                           variant="ghost" size="sm"
                           className={isSeed ? "opacity-30 cursor-not-allowed" : ""}
                           style={!isSeed ? { color: "var(--color-danger)" } : undefined}
                           onClick={() => { if (!isSeed && confirm(t("optimization.deleteConfirm", { name: ruleDisplayName(r.name) }))) deleteMutation.mutate(r.id); }}
                           disabled={isSeed}
                         >
                           <Trash2 className="size-3.5" />
                         </AppleButton>
                       </div>
                     </TableCell>
                   </TableRow>
                 );
               })}
             </TableBody>
           </Table>
         </AppleCard>
       </motion.div>}

      {/* ── Tabs: Templates / Log / Auto Apply ── */}
      <AppleTabs
        defaultValue="templates"
        tabs={[
          {
            value: "templates", label: t("optimization.tabs.templates"),
            content: (
              <>
                {templates.isLoading ? <AppleSkeleton variant="text" lines={4} /> :
                 templates.error ? <StatusDisplay variant="error" description={templates.error.message} onAction={() => templates.refetch()} /> :
                 !Array.isArray(templates.data) || templates.data.length === 0 ? <EmptyState icon={Inbox} title={t("optimization.noTemplates")} /> :
                 <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                   {(templates.data as RuleTemplate[]).map((tpl, i) => (
                     <AppleCard key={i} className="p-4 flex flex-col gap-2">
                       <div className="flex items-center justify-between">
                         <span className="text-body font-semibold" style={{ color: "var(--text-primary)" }}>{templateDisplayName(tpl.name)}</span>
                         <AppleBadge variant="info">{t(typeLabelKeys[tpl.rule_type] ?? tpl.rule_type)}</AppleBadge>
                       </div>
                       <p className="text-caption" style={{ color: "var(--text-tertiary)" }}>{templateDescription(tpl.name ?? "")}</p>
                       <AppleButton variant="ghost" size="sm" className="self-start mt-1"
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
                       </AppleButton>
                     </AppleCard>
                   ))}
                 </div>}
              </>
            ),
          },
          {
            value: "log", label: t("optimization.tabs.log"),
            content: (
              <>
                {optLog.isLoading ? <AppleSkeleton variant="text" lines={6} /> :
                 optLog.error ? <StatusDisplay variant="error" description={optLog.error.message} onAction={() => optLog.refetch()} /> :
                 !Array.isArray(optLog.data) || optLog.data.length === 0 ? <EmptyState icon={Inbox} title={t("optimization.noLogs")} /> :
                 <>
                   {/* 批量操作工具栏 */}
                   {((optLog.data as OptimizationLogItem[]).filter((l) => !l.was_applied).length > 0) && (
                     <div className="flex items-center gap-2 mb-3 flex-wrap">
                       <AppleButton variant="ghost" size="sm" onClick={() => toggleSelectAll(optLog.data as OptimizationLogItem[])}>
                         <SquareCheck className="size-3.5 mr-1" />
                         {selectedLogIds.size > 0 ? t("optimization.deselectAll") : t("optimization.selectAllUnapplied")}
                       </AppleButton>
                       {selectedLogIds.size > 0 && (
                         <>
                           <span className="text-caption" style={{ color: "var(--text-secondary)" }}>
                             {t("optimization.selectedCount", { count: selectedLogIds.size })}
                           </span>
                           <AppleButton variant="secondary" size="sm"
                             onClick={handleBatchPreview}
                             disabled={batchExecuting}>
                             <Eye className="size-3.5 mr-1" />{t("optimization.batchPreview")}
                           </AppleButton>
                           <AppleButton variant="primary" size="sm"
                             onClick={handleBatchExecute}
                             disabled={batchExecuting}>
                             {batchExecuting ? <Loader2 className="size-3.5 mr-1 animate-spin" /> : <Play className="size-3.5 mr-1" />}
                             {t("optimization.batchExecute")}
                           </AppleButton>
                         </>
                       )}
                     </div>
                   )}
                   <AppleCard noPadding className="overflow-hidden overflow-x-auto">
                     <Table>
                       <TableHeader>
                         <TableRow>
                           <TableHead className="w-8"></TableHead>
                           <TableHead>{t("optimization.logTable.time")}</TableHead>
                           <TableHead>{t("optimization.logTable.rule")}</TableHead>
                           <TableHead>{t("optimization.logTable.session")}</TableHead>
                           <TableHead>{t("optimization.logTable.finding")}</TableHead>
                           <TableHead>{t("optimization.logTable.severity")}</TableHead>
                           <TableHead>{t("optimization.logTable.savings")}</TableHead>
                           <TableHead>{t("optimization.logTable.actions")}</TableHead>
                         </TableRow>
                       </TableHeader>
                       <TableBody>
                         {(optLog.data as OptimizationLogItem[]).map((entry) => (
                           <TableRow key={entry.id}>
                             <TableCell>
                               {!entry.was_applied && (
                                 <input
                                   type="checkbox"
                                   className="size-4 rounded border-[var(--border-primary)] cursor-pointer"
                                   checked={selectedLogIds.has(entry.id)}
                                   onChange={() => toggleSelectLog(entry.id)}
                                 />
                               )}
                             </TableCell>
                             <TableCell className="text-xs tabular-nums">{entry.created_at ?? "-"}</TableCell>
                             <TableCell>{ruleDisplayName(entry.rule_name ?? "-")}</TableCell>
                             <TableCell className="font-mono text-xs max-w-20 truncate">{entry.session_id.slice(0, 10)}...</TableCell>
                             <TableCell className="text-xs max-w-32 truncate">{patternDisplay(entry)}</TableCell>
                             <TableCell>
                               <AppleBadge variant={severityVariant[entry.severity] ?? "info"}>
                                 {entry.severity ? t(`severity.${entry.severity}`, entry.severity) : "-"}
                               </AppleBadge>
                             </TableCell>
                             <TableCell style={{ color: "var(--color-success)" }} className="tabular-nums">
                               {formatCurrency(entry.savings_rmb)}
                             </TableCell>
                             <TableCell>
                               {entry.was_applied ? (
                                 <AppleBadge variant="success">{t("optimization.logTable.applied")}</AppleBadge>
                               ) : (
                                 <div className="flex items-center gap-1">
                                   <AppleButton variant="ghost" size="sm"
                                     onClick={() => handlePreview(entry.id)}
                                     disabled={previewMutation.isPending && executingLogId === entry.id}>
                                     <Eye className="size-3 mr-1" />{t("optimization.preview")}
                                   </AppleButton>
                                   <AppleButton variant="primary" size="sm"
                                     onClick={() => handleExecute(entry.id)}
                                     disabled={executeMutation.isPending && executingLogId === entry.id}>
                                     {executeMutation.isPending && executingLogId === entry.id
                                       ? <Loader2 className="size-3 mr-1 animate-spin" />
                                       : <Play className="size-3 mr-1" />}
                                     {t("optimization.execute")}
                                   </AppleButton>
                                 </div>
                               )}
                             </TableCell>
                           </TableRow>
                         ))}
                       </TableBody>
                     </Table>
                   </AppleCard>
                 </>}
              </>
            ),
          },
          {
            value: "auto", label: t("optimization.tabs.autoApply"),
            content: (
              <div className="space-y-4">
                {autoSummary.isLoading ? <AppleSkeleton variant="card" /> :
                 autoSummary.error ? <StatusDisplay variant="error" description={autoSummary.error.message} /> :
                 autoSummary.data ? (
                   <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
                     {([{k: "total", label: t("optimization.autoApplyCards.total")}, {k: "applied", label: t("optimization.autoApplyCards.applied")}, {k: "unapplied", label: t("optimization.autoApplyCards.unapplied")}, {k: "pending_savings", label: t("optimization.autoApplyCards.pendingSavings")}] as const).map(({k, label}) => (
                       <AppleCard key={k} className="p-4 text-center">
                         <span className="text-caption block" style={{ color: "var(--text-secondary)" }}>{label}</span>
                         <span className="text-title1 font-bold tabular-nums" style={{ color: "var(--text-primary)" }}>
                           {k === "pending_savings" ? formatCurrency(autoSummary.data[k] as number) : String(autoSummary.data[k] ?? 0)}
                         </span>
                       </AppleCard>
                     ))}
                   </div>
                 ) : null}

                {autoCandidates.isLoading ? <AppleSkeleton variant="text" lines={4} /> :
                 autoCandidates.error ? <StatusDisplay variant="error" description={autoCandidates.error.message} /> :
                 !Array.isArray(autoCandidates.data) || autoCandidates.data.length === 0 ? <EmptyState icon={Inbox} title={t("optimization.noCandidates")} /> :
                 <AppleCard noPadding className="overflow-hidden overflow-x-auto">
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
                           <TableCell>{ruleDisplayName(c.rule_name ?? "-")}</TableCell>
                           <TableCell className="font-mono text-xs">{c.session_id.slice(0, 12)}...</TableCell>
                           <TableCell style={{ color: "var(--color-success)" }} className="tabular-nums">
                             {formatCurrency(c.potential_savings_rmb)}
                           </TableCell>
                           <TableCell className="tabular-nums">{(c.confidence * 100).toFixed(1)}%</TableCell>
                         </TableRow>
                       ))}
                     </TableBody>
                   </Table>
                 </AppleCard>}

                <AppleButton
                  variant="primary"
                  onClick={() => optimizationApi.autoApply({ dry_run: false }).then(() => {
                    queryClient.invalidateQueries({ queryKey: ["autoApplyCandidates"] });
                    queryClient.invalidateQueries({ queryKey: ["autoApplySummary"] });
                    notify.success(t("optimization.notify.autoApplySuccess"));
                  }).catch((err: unknown) => notify.error(err instanceof Error ? err.message : t("optimization.notify.autoApplyFailed")))}
                >
                  <Play className="size-4 mr-1" />{t("optimization.autoApply")}
                </AppleButton>
              </div>
            ),
          },
          {
            value: "history", label: t("optimization.tabs.history"),
            content: (
              <>
                {historyLoading && actionHistory.length === 0 ? <AppleSkeleton variant="text" lines={6} /> :
                 actionHistory.length === 0 ? (
                   <div className="flex flex-col items-center gap-2 py-8">
                     <History className="size-8" style={{ color: "var(--text-tertiary)" }} />
                     <p className="text-caption" style={{ color: "var(--text-secondary)" }}>{t("optimization.noHistory")}</p>
                     <AppleButton variant="secondary" size="sm" onClick={loadActionHistory}>
                       {t("optimization.loadHistory")}
                     </AppleButton>
                   </div>
                 ) :
                 <>
                   <div className="flex items-center justify-between mb-3">
                     <span className="text-caption" style={{ color: "var(--text-secondary)" }}>
                       {t("optimization.historyCount", { count: actionHistory.length })}
                     </span>
                     <AppleButton variant="ghost" size="sm" onClick={loadActionHistory} disabled={historyLoading}>
                       <RotateCcw className={cn("size-3 mr-1", historyLoading && "animate-spin")} />{t("optimization.refresh")}
                     </AppleButton>
                   </div>
                   <AppleCard noPadding className="overflow-hidden overflow-x-auto">
                     <Table>
                       <TableHeader>
                         <TableRow>
                           <TableHead>{t("optimization.historyTable.time")}</TableHead>
                           <TableHead>{t("optimization.historyTable.rule")}</TableHead>
                           <TableHead>{t("optimization.historyTable.actionType")}</TableHead>
                           <TableHead>{t("optimization.historyTable.status")}</TableHead>
                           <TableHead>{t("optimization.historyTable.savings")}</TableHead>
                         </TableRow>
                       </TableHeader>
                       <TableBody>
                         {actionHistory.map((a) => (
                           <TableRow key={a.id}>
                             <TableCell className="text-xs tabular-nums">{a.created_at ?? "-"}</TableCell>
                             <TableCell className="text-body">{a.rule_name}</TableCell>
                             <TableCell>
                               <AppleBadge variant="info">{t(`optimization.actionTypes.${a.action_type}`, a.action_type)}</AppleBadge>
                             </TableCell>
                             <TableCell>
                               <AppleBadge variant={a.status === "applied" ? "success" : a.status === "reverted" ? "warning" : "info"}>
                                 {t(`optimization.statuses.${a.status}`, a.status)}
                               </AppleBadge>
                             </TableCell>
                             <TableCell style={{ color: "var(--color-success)" }} className="tabular-nums">
                               {formatCurrency(a.savings_achieved_rmb)}
                             </TableCell>
                           </TableRow>
                         ))}
                       </TableBody>
                     </Table>
                   </AppleCard>
                 </>}
              </>
            ),
          },
        ]}
      />

      {/* ── Savings by Type 图表 ── */}
      <motion.div
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.3, delay: 0.2, ease: [0.25, 0.1, 0.25, 1] }}
      >
        <AppleCard className="p-5">
          <div className="flex items-center gap-2 mb-4">
            <div className="size-8 rounded-lg flex items-center justify-center" style={{ background: "var(--color-success)14" }}>
              <Zap className="size-4" style={{ color: "var(--color-success)" }} strokeWidth={1.75} />
            </div>
            <h4 className="text-title2" style={{ color: "var(--text-primary)" }}>
              {t("optimization.savingsByType")}
            </h4>
          </div>
          {savingsByType.isLoading ? <AppleSkeleton variant="chart" /> :
           savingsByType.error ? <StatusDisplay variant="error" description={savingsByType.error.message} /> :
           !Array.isArray(savingsByType.data) || savingsByType.data.length === 0 ? <EmptyState icon={Inbox} title={t("optimization.noData")} /> :
           (savingsByType.data as OptimizationSavingsItem[]).every((d) => (d.total_savings ?? 0) === 0) ? (
             <EmptyState icon={Inbox} title={t("optimization.noSavingsYet")}
               description={t("optimization.runAnalysisHint")} />
           ) :
           <ResponsiveContainer width="100%" height={240}>
             <BarChart data={savingsByType.data as OptimizationSavingsItem[]} layout="vertical" margin={{ left: 60 }}>
               <CartesianGrid strokeDasharray="3 3" stroke="currentColor" strokeOpacity={0.04} horizontal={false} />
               <XAxis type="number" tick={{ fontSize: 11, fill: "#86868b" }} tickLine={false} axisLine={false}
                 tickFormatter={(v: number) => `¥${v.toFixed(0)}`} />
               <YAxis type="category" dataKey="rule_type" tick={{ fontSize: 11, fill: "#86868b" }} tickLine={false} axisLine={false} width={80}
                 tickFormatter={(value: string) => t(typeLabelKeys[value] ?? value)} />
               <Tooltip contentStyle={{ background: "#3A3A3C", border: "1px solid rgba(255,255,255,0.1)", borderRadius: 8, fontSize: 12, padding: "6px 10px", color: "#FFFFFF" }}
                 labelFormatter={(label: unknown) => t(typeLabelKeys[label as string] ?? (label as string))}
                 formatter={((value: unknown) => [formatCurrency(Number(value) || 0), t("common.savings")]) as never} />
               <Bar dataKey="total_savings" radius={[0, 4, 4, 0]}>
                 {(savingsByType.data as OptimizationSavingsItem[]).map((_, i) => <Cell key={i} fill={CHART_COLORS_5[i % CHART_COLORS_5.length]} />)}
               </Bar>
             </BarChart>
           </ResponsiveContainer>}
        </AppleCard>
      </motion.div>

      {/* ── 执行预览弹窗 ── */}
      <AppleModal
        open={previewModalOpen}
        onOpenChange={setPreviewModalOpen}
        title={t("optimization.executePreview")}
        footer={
          <div className="flex items-center gap-2">
            <AppleModalClose>
              <AppleButton variant="secondary" size="sm">{t("common.cancel")}</AppleButton>
            </AppleModalClose>
            <AppleButton
              variant="primary" size="sm"
              onClick={() => executingLogId && handleExecute(executingLogId)}
              disabled={executeMutation.isPending}
            >
              {executeMutation.isPending ? <><Loader2 className="size-4 mr-1 animate-spin" />{t("common.executing")}</> : <><Play className="size-4 mr-1" />{t("optimization.confirmExecute")}</>}
            </AppleButton>
          </div>
        }
      >
        {previewResult ? (
          <div className="space-y-4">
            <div className="p-3 rounded-lg" style={{ background: "var(--fill-tertiary)" }}>
              <p className="text-body" style={{ color: "var(--text-primary)" }}>{previewResult.preview}</p>
            </div>
            <div className="grid grid-cols-2 gap-3 text-caption">
              <div className="flex flex-col gap-0.5">
                <span style={{ color: "var(--text-tertiary)" }}>{t("optimization.previewActionType")}</span>
                <span className="text-body font-medium" style={{ color: "var(--text-primary)" }}>
                  {t(`optimization.actionTypes.${previewResult.action_type}`, previewResult.action_type)}
                </span>
              </div>
              <div className="flex flex-col gap-0.5">
                <span style={{ color: "var(--text-tertiary)" }}>{t("optimization.previewSavings")}</span>
                <span className="text-body font-medium" style={{ color: "var(--color-success)" }}>
                  {formatCurrency(previewResult.savings_rmb)}
                </span>
              </div>
            </div>
          </div>
        ) : (
          <div className="flex items-center justify-center py-8">
            <Loader2 className="size-6 animate-spin" style={{ color: "var(--text-tertiary)" }} />
          </div>
        )}
      </AppleModal>

      {/* ── Create/Edit Modal ── */}
      <AppleModal
        open={modalOpen}
        onOpenChange={setModalOpen}
        title={editingRule ? t("optimization.editRule") : t("optimization.createRule")}
        footer={
          <div className="flex items-center gap-2">
            <AppleModalClose>
              <AppleButton variant="secondary" size="sm">{t("common.cancel")}</AppleButton>
            </AppleModalClose>
            <AppleButton variant="ghost" size="sm" onClick={handleTest} disabled={submitting}>
              {t("optimization.testRule")}
            </AppleButton>
            <AppleButton variant="primary" size="sm" onClick={handleSave} disabled={submitting}>
              {submitting ? <><Loader2 className="size-4 mr-1 animate-spin" />{t("common.saving")}</> : t("common.save")}
            </AppleButton>
          </div>
        }
      >
        <div className="space-y-4 max-h-[60vh] overflow-y-auto pr-1">
          {formError && (
            <div className="p-2.5 rounded-lg text-caption" style={{ background: "var(--color-danger)14", color: "var(--color-danger)" }}>
              {formError}
            </div>
          )}
          {testResult && (
            <div className={cn(
              "p-2.5 rounded-lg text-caption",
              testResult.valid
                ? "bg-[var(--color-success)]/10 text-[var(--color-success)]"
                : "bg-[var(--color-danger)]/10 text-[var(--color-danger)]",
            )}>
              {testResult.valid ? t("optimization.violationsDetected", { count: testResult.total_violations }) : t("optimization.notify.testError", { error: testResult.error })}
            </div>
          )}

          <div className="flex flex-col gap-1.5">
            <label className="text-body font-medium" style={{ color: "var(--text-primary)" }}>
              {t("optimization.form.ruleName")}
            </label>
            <AppleInput value={form.rule_name} onChange={(e) => setForm({ ...form, rule_name: e.target.value })} placeholder={t("optimization.form.namePlaceholder")} />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div className="flex flex-col gap-1.5">
              <label className="text-body font-medium" style={{ color: "var(--text-primary)" }}>
                {t("optimization.form.type")}
              </label>
              <Select value={form.rule_type} onValueChange={(v) => setForm({ ...form, rule_type: v ?? "prompt_length" })}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>
                  {Object.entries(typeLabelKeys).map(([k]) => <SelectItem key={k} value={k}>{t(typeLabelKeys[k])}</SelectItem>)}
                </SelectContent>
              </Select>
            </div>
            <div className="flex flex-col gap-1.5">
              <label className="text-body font-medium" style={{ color: "var(--text-primary)" }}>
                {t("optimization.form.severity")}
              </label>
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
            <label className="text-body font-medium" style={{ color: "var(--text-primary)" }}>
              {t("optimization.form.sqlCondition")}
            </label>
            <AppleInput value={form.condition_sql} onChange={(e) => setForm({ ...form, condition_sql: e.target.value })} placeholder={t("optimization.form.sqlPlaceholder")} />
          </div>

          <div className="flex flex-col gap-1.5">
            <label className="text-body font-medium" style={{ color: "var(--text-primary)" }}>
              {t("optimization.form.threshold")}
            </label>
            <AppleInput type="number" value={String(form.threshold)} onChange={(e) => setForm({ ...form, threshold: Number(e.target.value) || 0 })} />
          </div>

          <div className="flex flex-col gap-1.5">
            <label className="text-body font-medium" style={{ color: "var(--text-primary)" }}>
              {t("optimization.form.suggestionLabel")}
            </label>
            <AppleInput value={form.suggestion} onChange={(e) => setForm({ ...form, suggestion: e.target.value })} placeholder={t("optimization.form.suggestionPlaceholder")} />
          </div>
        </div>
      </AppleModal>
    </motion.div>
  );
}
