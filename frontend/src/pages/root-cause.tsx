import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { motion } from "framer-motion";
import { rootCauseApi } from "@/services/api";
import { PageMeta } from "@/components/page-meta";
import { AppleCard } from "@/components/ui/apple-card";
import { AppleButton } from "@/components/ui/apple-button";
import { AppleInput } from "@/components/ui/apple-input";
import { AppleBadge } from "@/components/ui/apple-badge";
import { FilledTab, FilledTabContent } from "@/components/ui/filled-tab";
import { AppleModal, AppleModalClose } from "@/components/ui/apple-modal";
import { AppleSkeleton } from "@/components/ui/apple-skeleton";
import { StatusDisplay } from "@/components/status-display";
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from "@/components/ui/table";
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from "@/components/ui/select";
import { formatCurrency, formatDate } from "@/lib/format";
import { SearchCheck, ThumbsUp, ThumbsDown, Loader2, Search, Microscope } from "lucide-react";
import type { RCAResult } from "@/types/api";
import { notify } from "@/lib/toast";

export default function RootCausePage() {
  const { t } = useTranslation();
  const queryClient = useQueryClient();

  const [sessionIds, setSessionIds] = useState("");
  const [useLlm, setUseLlm] = useState(true);
  const [llmProvider, setLlmProvider] = useState("openai");
  const [triggerError, setTriggerError] = useState("");
  const [selectedDetail, setSelectedDetail] = useState<RCAResult | null>(null);
  const [detailOpen, setDetailOpen] = useState(false);
  const [activeTab, setActiveTab] = useState("trigger");

  const history = useQuery({
    queryKey: ["rcaHistory"],
    queryFn: () => rootCauseApi.history({ limit: 50 }),
  });

  const triggerMutation = useMutation({
    mutationFn: () =>
      rootCauseApi.trigger({
        session_ids: sessionIds.split(",").map((s) => s.trim()).filter(Boolean),
        use_llm: useLlm,
        llm_provider: llmProvider,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["rcaHistory"] });
      notify.success(t("rootCause.notify.analysisComplete"));
      setSessionIds("");
    },
    onError: (err) => { const msg = err instanceof Error ? err.message : t("rootCause.triggerFailed"); setTriggerError(msg); notify.error(msg); },
  });

  const feedbackMutation = useMutation({
    mutationFn: ({ id, feedback }: { id: number; feedback: string }) =>
      rootCauseApi.feedback(id, { feedback }),
    onSuccess: (_, { feedback }) => {
      queryClient.invalidateQueries({ queryKey: ["rcaHistory"] });
      notify.success(feedback === "positive" ? "已标记为有帮助" : "已标记为无帮助");
    },
    onError: (err) => notify.error(err instanceof Error ? err.message : "反馈失败"),
  });

  const handleTrigger = () => {
    if (!sessionIds.trim()) { setTriggerError(t("rootCause.sessionIdsRequired")); return; }
    setTriggerError("");
    triggerMutation.mutate();
  };

  const severityVar: Record<string, "danger" | "warning" | "info"> = {
    high: "danger",
    medium: "warning",
    low: "info",
  };

  return (
    <motion.div
      className="space-y-6"
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.2, ease: [0.25, 0.1, 0.25, 1] }}
    >
      <PageMeta titleKey="pageTitle.rootCause" />

      {/* ── 页面标题 ── */}
      <div>
        <h1 className="text-display" style={{ color: "var(--text-primary)" }}>
          {t("nav.rootCause")}
        </h1>
        <p className="text-body mt-1" style={{ color: "var(--text-tertiary)" }}>
          {t("rootCause.newAnalysis")} · {t("rootCause.tabs.history")}
        </p>
      </div>

      <FilledTab
        tabs={[
          { label: t("rootCause.tabs.trigger"), value: "trigger" },
          { label: t("rootCause.tabs.history"), value: "history" },
        ]}
        value={activeTab}
        onChange={setActiveTab}
      />

      <FilledTabContent value={activeTab}>
        {activeTab === "trigger" ? (
          <div className="space-y-4">
            <AppleCard className="p-5">
              <div className="flex items-center gap-2 mb-4">
                <div className="size-8 rounded-lg flex items-center justify-center" style={{ background: "var(--brand-accent)14" }}>
                  <Microscope className="size-4" style={{ color: "var(--brand-accent)" }} strokeWidth={1.75} />
                </div>
                <h4 className="text-title2" style={{ color: "var(--text-primary)" }}>
                  {t("rootCause.newAnalysis")}
                </h4>
              </div>
              <div className="space-y-4 max-w-lg">
                <div className="flex flex-col gap-1.5">
                  <label className="text-body font-medium" style={{ color: "var(--text-primary)" }}>Session IDs *</label>
                  <AppleInput
                    value={sessionIds}
                    onChange={(e) => setSessionIds(e.target.value)}
                    placeholder={t("rootCause.triggerPlaceholder")}
                  />
                  <span className="text-caption" style={{ color: "var(--text-tertiary)" }}>
                    {t("rootCause.sessionsHint")}
                  </span>
                </div>
                <div className="flex items-center gap-4">
                  <div className="flex flex-col gap-1.5">
                    <label className="text-body font-medium" style={{ color: "var(--text-primary)" }}>
                      {t("rootCause.llmProvider")}
                    </label>
                    <Select value={llmProvider} onValueChange={(v) => setLlmProvider(v ?? "openai")}>
                      <SelectTrigger className="w-36"><SelectValue /></SelectTrigger>
                      <SelectContent>
                        <SelectItem value="openai">OpenAI</SelectItem>
                        <SelectItem value="anthropic">Anthropic</SelectItem>
                        <SelectItem value="local">Local</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                  <div className="flex items-center gap-2 pt-5">
                    <button
                      type="button" role="switch"
                      aria-checked={useLlm}
                      onClick={() => setUseLlm(!useLlm)}
                      className={`relative inline-flex h-6 w-10 shrink-0 rounded-full border-2 border-transparent transition-colors cursor-pointer ${useLlm ? "bg-[var(--brand-accent)]" : "bg-[var(--text-tertiary)]/30"}`}
                    >
                      <span className={`pointer-events-none inline-block size-5 rounded-full bg-white shadow transition-transform ${useLlm ? "translate-x-4" : "translate-x-0"}`} />
                    </button>
                    <span className="text-body" style={{ color: "var(--text-secondary)" }}>{t("rootCause.useLlm")}</span>
                  </div>
                </div>
                {triggerError && (
                  <div className="p-2.5 rounded-lg text-caption" style={{ background: "var(--color-danger)14", color: "var(--color-danger)" }}>
                    {triggerError}
                  </div>
                )}
                <AppleButton
                  variant="primary"
                  onClick={handleTrigger}
                  disabled={triggerMutation.isPending}
                >
                  {triggerMutation.isPending ? (
                    <Loader2 className="size-4 mr-1 animate-spin" />
                  ) : (
                    <SearchCheck className="size-4 mr-1" />
                  )}
                  {t("rootCause.startAnalysis")}
                </AppleButton>
              </div>
            </AppleCard>

            {triggerMutation.data && (
              <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.3, ease: [0.25, 0.1, 0.25, 1] }}>
                <AppleCard className="p-5">
                  <h4 className="text-title2 mb-3" style={{ color: "var(--text-primary)" }}>
                    {t("rootCause.analysisResult")}
                  </h4>
                  <RcaDetailView rca={triggerMutation.data as RCAResult} />
                </AppleCard>
              </motion.div>
            )}
          </div>
        ) : (
          <div className="space-y-4">
            {history.isLoading ? (
              <AppleSkeleton variant="text" lines={8} />
            ) : history.error ? (
              <StatusDisplay variant="error" title={t("common.networkError")} description={history.error.message} onAction={() => history.refetch()} />
            ) : !Array.isArray(history.data) || history.data.length === 0 ? (
              <StatusDisplay variant="empty" title={t("rootCause.noHistory")} description={t("rootCause.noHistoryDesc")} />
            ) : (
              <AppleCard noPadding className="overflow-hidden overflow-x-auto">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>{t("rootCause.table.id")}</TableHead>
                      <TableHead>Sessions</TableHead>
                      <TableHead>{t("rootCause.table.triggerType")}</TableHead>
                      <TableHead>{t("rootCause.table.severity")}</TableHead>
                      <TableHead>{t("rootCause.detail.confidence")}</TableHead>
                      <TableHead>Root Cause</TableHead>
                      <TableHead>{t("rootCause.detail.costImpact")}</TableHead>
                      <TableHead>{t("common.time")}</TableHead>
                      <TableHead>{t("common.actions")}</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {(history.data as RCAResult[]).map((a) => (
                      <TableRow key={a.id}>
                        <TableCell className="font-mono text-xs">#{a.id}</TableCell>
                        <TableCell className="font-mono text-xs max-w-24 truncate">
                          {Array.isArray(a.session_ids) ? a.session_ids.map((s) => s.slice(0, 8)).join(", ") : "-"}
                        </TableCell>
                        <TableCell>{a.trigger_type ?? "-"}</TableCell>
                        <TableCell>
                          <AppleBadge variant={severityVar[a.severity] ?? "info"}>
                            {a.severity ?? "-"}
                          </AppleBadge>
                        </TableCell>
                        <TableCell className="tabular-nums">{(a.confidence_score * 100).toFixed(0)}%</TableCell>
                        <TableCell className="max-w-36 truncate">{a.primary_cause ?? "-"}</TableCell>
                        <TableCell className="tabular-nums">{formatCurrency(a.total_cost_impact_rmb)}</TableCell>
                        <TableCell className="text-xs tabular-nums">{formatDate(a.created_at)}</TableCell>
                        <TableCell>
                          <div className="flex items-center gap-1">
                            <AppleButton
                              variant="ghost" size="sm"
                              onClick={() => {
                                setSelectedDetail(a);
                                setDetailOpen(true);
                              }}
                            >
                              <Search className="size-3" />
                            </AppleButton>
                            {!a.feedback && (
                              <>
                                <AppleButton
                                  variant="ghost" size="sm"
                                  style={{ color: "var(--color-success)" }}
                                  onClick={() => feedbackMutation.mutate({ id: a.id, feedback: "positive" })}
                                >
                                  <ThumbsUp className="size-3" />
                                </AppleButton>
                                <AppleButton
                                  variant="ghost" size="sm"
                                  style={{ color: "var(--color-danger)" }}
                                  onClick={() => feedbackMutation.mutate({ id: a.id, feedback: "negative" })}
                                >
                                  <ThumbsDown className="size-3" />
                                </AppleButton>
                              </>
                            )}
                          </div>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </AppleCard>
            )}
          </div>
        )}
      </FilledTabContent>

      {/* Detail Modal */}
      <AppleModal
        open={detailOpen} onOpenChange={setDetailOpen}
        title={t("rootCause.detailTitle", { id: selectedDetail?.id ?? "" })}
        footer={
          <AppleModalClose>
            <AppleButton variant="secondary" size="sm">{t("rootCause.closeDetail")}</AppleButton>
          </AppleModalClose>
        }
      >
        <div className="max-h-[70vh] overflow-y-auto">
          {selectedDetail && <RcaDetailView rca={selectedDetail} />}
        </div>
      </AppleModal>
    </motion.div>
  );
}

function RcaDetailView({ rca }: { rca: RCAResult }) {
  const { t } = useTranslation();
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-3 text-body">
        <div>
          <span style={{ color: "var(--text-tertiary)" }}>{t("rootCause.detail.triggerType")}:</span>{" "}
          <strong style={{ color: "var(--text-primary)" }}>{rca.trigger_type}</strong>
        </div>
        <div>
          <span style={{ color: "var(--text-tertiary)" }}>{t("rootCause.detail.severity")}:</span>{" "}
          <AppleBadge variant={rca.severity === "high" ? "danger" : rca.severity === "medium" ? "warning" : "info"}>{rca.severity}</AppleBadge>
        </div>
        <div>
          <span style={{ color: "var(--text-tertiary)" }}>{t("rootCause.detail.confidence")}:</span>{" "}
          <strong style={{ color: "var(--text-primary)" }}>{(rca.confidence_score * 100).toFixed(0)}%</strong>
        </div>
        <div>
          <span style={{ color: "var(--text-tertiary)" }}>{t("rootCause.detail.costImpact")}:</span>{" "}
          <strong style={{ color: "var(--text-primary)" }}>{formatCurrency(rca.total_cost_impact_rmb)}</strong>
        </div>
        <div>
          <span style={{ color: "var(--text-tertiary)" }}>{t("rootCause.llmUsed")}:</span>{" "}
          <strong style={{ color: "var(--text-primary)" }}>{rca.llm_used ? (rca.llm_provider ?? t("rootCause.yes")) : t("rootCause.no")}</strong>
        </div>
        <div>
          <span style={{ color: "var(--text-tertiary)" }}>{t("rootCause.detail.time")}:</span>{" "}
          <strong style={{ color: "var(--text-primary)" }}>{formatDate(rca.created_at)}</strong>
        </div>
      </div>
      <div>
        <h5 className="text-body font-medium mb-1" style={{ color: "var(--text-primary)" }}>{t("rootCause.detail.primaryCause")}</h5>
        <p className="text-body p-3 rounded-lg" style={{ background: "var(--secondary)", color: "var(--text-secondary)" }}>{rca.primary_cause || "-"}</p>
      </div>
      <div>
        <h5 className="text-body font-medium mb-1" style={{ color: "var(--text-primary)" }}>{t("rootCause.detail.detailDescription")}</h5>
        <p className="text-body p-3 rounded-lg" style={{ background: "var(--secondary)", color: "var(--text-secondary)" }}>{rca.root_cause_description || "-"}</p>
      </div>
      {rca.contributing_factors != null && (
        <div>
          <h5 className="text-body font-medium mb-1" style={{ color: "var(--text-primary)" }}>{t("rootCause.detail.contributingFactors")}</h5>
          <pre className="text-xs p-3 rounded-lg overflow-x-auto" style={{ background: "var(--secondary)", color: "var(--text-secondary)" }}>
            {JSON.stringify(rca.contributing_factors, null, 2)}
          </pre>
        </div>
      )}
      {rca.recommendations != null && (
        <div>
          <h5 className="text-body font-medium mb-1" style={{ color: "var(--text-primary)" }}>{t("rootCause.detail.recommendations")}</h5>
          <pre className="text-xs p-3 rounded-lg overflow-x-auto" style={{ background: "var(--secondary)", color: "var(--text-secondary)" }}>
            {JSON.stringify(rca.recommendations, null, 2)}
          </pre>
        </div>
      )}
      {rca.llm_summary && (
        <div>
          <h5 className="text-body font-medium mb-1" style={{ color: "var(--text-primary)" }}>{t("rootCause.detail.llmSummary")}</h5>
          <p className="text-body p-3 rounded-lg italic" style={{ background: "var(--secondary)", color: "var(--text-secondary)" }}>{rca.llm_summary}</p>
        </div>
      )}
      {rca.feedback && (
        <div>
          <h5 className="text-body font-medium mb-1" style={{ color: "var(--text-primary)" }}>{t("rootCause.detail.feedback")}</h5>
          <AppleBadge variant={rca.feedback === "positive" ? "success" : "danger"}>
            {rca.feedback === "positive" ? t("rootCause.useful") : t("rootCause.useless")}
          </AppleBadge>
          {rca.feedback_note && <p className="text-body mt-1" style={{ color: "var(--text-tertiary)" }}>{rca.feedback_note}</p>}
        </div>
      )}
    </div>
  );
}
