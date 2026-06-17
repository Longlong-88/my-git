import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { rootCauseApi } from "@/services/api";
import { PageHeader } from "@/components/page-header";
import { PageMeta } from "@/components/page-meta";
import { GlassCard } from "@/components/ui/glass-card";
import { GlassButton } from "@/components/ui/glass-button";
import { GlassInput } from "@/components/ui/glass-input";
import { GlassBadge } from "@/components/ui/glass-badge";
import { GlassTabs } from "@/components/ui/glass-tabs";
import { GlassModal, GlassModalClose } from "@/components/ui/glass-modal";
import { GlassSkeleton } from "@/components/ui/glass-skeleton";
import { StatusDisplay } from "@/components/status-display";
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from "@/components/ui/table";
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from "@/components/ui/select";
import { formatCurrency, formatDate } from "@/lib/format";
import { SearchCheck, ThumbsUp, ThumbsDown, Loader2, Search } from "lucide-react";
import type { RCAResult } from "@/types/api";
import { notify } from "@/lib/toast";

type R = Record<string, unknown>;

export default function RootCausePage() {
  const { t } = useTranslation();
  const queryClient = useQueryClient();

  const [sessionIds, setSessionIds] = useState("");
  const [useLlm, setUseLlm] = useState(true);
  const [llmProvider, setLlmProvider] = useState("openai");
  const [triggerError, setTriggerError] = useState("");
  const [selectedDetail, setSelectedDetail] = useState<RCAResult | null>(null);
  const [detailOpen, setDetailOpen] = useState(false);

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
      notify.success("根因分析完成");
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
    if (!sessionIds.trim()) {
      setTriggerError(t("rootCause.sessionIdsRequired"));
      return;
    }
    setTriggerError("");
    triggerMutation.mutate();
  };

  const severityVar: Record<string, "danger" | "warning" | "info"> = {
    high: "danger",
    medium: "warning",
    low: "info",
  };

  return (
    <div className="space-y-6">
      <PageMeta titleKey="pageTitle.rootCause" />
      <PageHeader title={t("nav.rootCause")} />

      <GlassTabs
        defaultValue="trigger"
        tabs={[
          {
            value: "trigger", label: t("rootCause.tabs.trigger"),
            content: (
              <div className="space-y-4">
                <GlassCard className="p-5">
                  <h4 className="text-sm font-medium mb-4">{t("rootCause.newAnalysis")}</h4>
                  <div className="space-y-4 max-w-lg">
                    <div className="flex flex-col gap-1.5">
                      <label className="text-sm font-medium">Session IDs *</label>
                      <GlassInput
                        value={sessionIds}
                        onChange={(e) => setSessionIds(e.target.value)}
                        placeholder={t("rootCause.triggerPlaceholder")}
                      />
                      <span className="text-xs text-muted-foreground">{t("rootCause.sessionsHint")}</span>
                    </div>
                    <div className="flex items-center gap-4">
                      <div className="flex flex-col gap-1.5">
                        <label className="text-sm font-medium">{t("rootCause.llmProvider")}</label>
                        <Select value={llmProvider} onValueChange={(v) => setLlmProvider(v ?? "openai")}>
                          <SelectTrigger className="w-36">
                            <SelectValue />
                          </SelectTrigger>
                          <SelectContent>
                            <SelectItem value="openai">OpenAI</SelectItem>
                            <SelectItem value="anthropic">Anthropic</SelectItem>
                            <SelectItem value="local">Local</SelectItem>
                          </SelectContent>
                        </Select>
                      </div>
                      <div className="flex items-center gap-2 pt-5">
                        <button
                          type="button"
                          role="switch"
                          aria-checked={useLlm}
                          onClick={() => setUseLlm(!useLlm)}
                          className={`relative inline-flex h-6 w-10 shrink-0 rounded-full border-2 border-transparent transition-colors cursor-pointer ${useLlm ? "bg-[var(--brand-accent)]" : "bg-muted/50"}`}
                        >
                          <span className={`pointer-events-none inline-block size-5 rounded-full bg-white shadow transition-transform ${useLlm ? "translate-x-4" : "translate-x-0"}`} />
                        </button>
                        <span className="text-sm">{t("rootCause.useLlm")}</span>
                      </div>
                    </div>
                    {triggerError && (
                      <div className="p-2.5 rounded-lg bg-destructive/10 text-destructive text-sm">
                        {triggerError}
                      </div>
                    )}
                    <GlassButton
                      glassVariant="filled"
                      onClick={handleTrigger}
                      disabled={triggerMutation.isPending}
                    >
                      {triggerMutation.isPending ? (
                        <Loader2 className="size-4 mr-1 animate-spin" />
                      ) : (
                        <SearchCheck className="size-4 mr-1" />
                      )}
                      {t("rootCause.startAnalysis")}
                    </GlassButton>
                  </div>
                </GlassCard>

                {/* Result */}
                {triggerMutation.data && (
                  <GlassCard className="p-5">
                    <h4 className="text-sm font-medium mb-3">{t("rootCause.analysisResult")}</h4>
                    <RcaDetailView rca={triggerMutation.data as RCAResult} />
                  </GlassCard>
                )}
              </div>
            ),
          },
          {
            value: "history", label: t("rootCause.tabs.history"),
            content: (
              <div className="space-y-4">
                {history.isLoading ? (
                  <GlassSkeleton variant="text" lines={8} />
                ) : history.error ? (
                  <StatusDisplay
                    variant="error"
                    title={t("common.networkError")}
                    description={history.error.message}
                    onAction={() => history.refetch()}
                  />
                ) : !Array.isArray(history.data) || history.data.length === 0 ? (
                  <StatusDisplay variant="empty" title={t("rootCause.noHistory")} description={t("rootCause.noHistoryDesc")} />
                ) : (
                  <GlassCard className="overflow-hidden">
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
                        {(history.data as unknown as R[]).map((a, i) => (
                          <TableRow key={i}>
                            <TableCell className="font-mono text-xs">#{String(a.id)}</TableCell>
                            <TableCell className="font-mono text-xs max-w-24 truncate">
                              {Array.isArray(a.session_ids) ? (a.session_ids as string[]).map((s: string) => s.slice(0, 8)).join(", ") : "-"}
                            </TableCell>
                            <TableCell>{a.trigger_type as string ?? "-"}</TableCell>
                            <TableCell>
                              <GlassBadge variant={severityVar[a.severity as string] ?? "info"}>
                                {a.severity as string ?? "-"}
                              </GlassBadge>
                            </TableCell>
                            <TableCell>{(Number(a.confidence_score) * 100).toFixed(0)}%</TableCell>
                            <TableCell className="max-w-36 truncate">{a.primary_cause as string ?? "-"}</TableCell>
                            <TableCell>{formatCurrency(a.total_cost_impact_rmb as number)}</TableCell>
                            <TableCell className="text-xs">{formatDate(a.created_at as string)}</TableCell>
                            <TableCell>
                              <div className="flex items-center gap-1">
                                <GlassButton
                                  glassVariant="ghost" size="sm"
                                  onClick={() => {
                                    setSelectedDetail(a as unknown as RCAResult);
                                    setDetailOpen(true);
                                  }}
                                >
                                  <Search className="size-3" />
                                </GlassButton>
                                {!a.feedback && (
                                  <>
                                    <GlassButton
                                      glassVariant="ghost" size="sm"
                                      className="text-[var(--color-success)]"
                                      onClick={() => feedbackMutation.mutate({ id: Number(a.id), feedback: "positive" })}
                                    >
                                      <ThumbsUp className="size-3" />
                                    </GlassButton>
                                    <GlassButton
                                      glassVariant="ghost" size="sm"
                                      className="text-[var(--color-danger)]"
                                      onClick={() => feedbackMutation.mutate({ id: Number(a.id), feedback: "negative" })}
                                    >
                                      <ThumbsDown className="size-3" />
                                    </GlassButton>
                                  </>
                                )}
                              </div>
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

      {/* Detail Modal */}
      <GlassModal
        open={detailOpen} onOpenChange={setDetailOpen}
        title={t("rootCause.detailTitle", { id: selectedDetail?.id ?? "" })}
        footer={
          <GlassModalClose>
            <GlassButton glassVariant="outlined" size="sm">{t("rootCause.closeDetail")}</GlassButton>
          </GlassModalClose>
        }
      >
        <div className="max-h-[70vh] overflow-y-auto">
          {selectedDetail && <RcaDetailView rca={selectedDetail} />}
        </div>
      </GlassModal>
    </div>
  );
}

function RcaDetailView({ rca }: { rca: RCAResult }) {
  const { t } = useTranslation();
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-3 text-sm">
        <div><span className="text-muted-foreground">{t("rootCause.detail.triggerType")}:</span> <strong>{rca.trigger_type}</strong></div>
        <div><span className="text-muted-foreground">{t("rootCause.detail.severity")}:</span> <GlassBadge variant={rca.severity === "high" ? "danger" : rca.severity === "medium" ? "warning" : "info"}>{rca.severity}</GlassBadge></div>
        <div><span className="text-muted-foreground">{t("rootCause.detail.confidence")}:</span> <strong>{(rca.confidence_score * 100).toFixed(0)}%</strong></div>
        <div><span className="text-muted-foreground">{t("rootCause.detail.costImpact")}:</span> <strong>{formatCurrency(rca.total_cost_impact_rmb)}</strong></div>
        <div><span className="text-muted-foreground">{t("rootCause.llmUsed")}:</span> <strong>{rca.llm_used ? (rca.llm_provider ?? t("rootCause.yes")) : t("rootCause.no")}</strong></div>
        <div><span className="text-muted-foreground">{t("rootCause.detail.time")}:</span> <strong>{formatDate(rca.created_at)}</strong></div>
      </div>
      <div>
        <h5 className="text-sm font-medium mb-1">{t("rootCause.detail.primaryCause")}</h5>
        <p className="text-sm bg-white/5 p-3 rounded-lg">{rca.primary_cause || "-"}</p>
      </div>
      <div>
        <h5 className="text-sm font-medium mb-1">{t("rootCause.detail.detailDescription")}</h5>
        <p className="text-sm bg-white/5 p-3 rounded-lg">{rca.root_cause_description || "-"}</p>
      </div>
      {rca.contributing_factors != null && (
        <div>
          <h5 className="text-sm font-medium mb-1">{t("rootCause.detail.contributingFactors")}</h5>
          <pre className="text-xs bg-white/5 p-3 rounded-lg overflow-x-auto">
            {JSON.stringify(rca.contributing_factors, null, 2)}
          </pre>
        </div>
      )}
      {rca.recommendations != null && (
        <div>
          <h5 className="text-sm font-medium mb-1">{t("rootCause.detail.recommendations")}</h5>
          <pre className="text-xs bg-white/5 p-3 rounded-lg overflow-x-auto">
            {JSON.stringify(rca.recommendations, null, 2)}
          </pre>
        </div>
      )}
      {rca.llm_summary && (
        <div>
          <h5 className="text-sm font-medium mb-1">{t("rootCause.detail.llmSummary")}</h5>
          <p className="text-sm bg-white/5 p-3 rounded-lg italic">{rca.llm_summary}</p>
        </div>
      )}
      {rca.feedback && (
        <div>
          <h5 className="text-sm font-medium mb-1">{t("rootCause.detail.feedback")}</h5>
          <GlassBadge variant={rca.feedback === "positive" ? "success" : "danger"}>
            {rca.feedback === "positive" ? t("rootCause.useful") : t("rootCause.useless")}
          </GlassBadge>
          {rca.feedback_note && <p className="text-sm mt-1 text-muted-foreground">{rca.feedback_note}</p>}
        </div>
      )}
    </div>
  );
}
