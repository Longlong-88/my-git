import { useParams, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { motion } from "framer-motion";
import { sessionsApi } from "@/services/api";
import { PageMeta } from "@/components/page-meta";
import { AppleSkeleton } from "@/components/ui/apple-skeleton";
import { StatusDisplay } from "@/components/status-display";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { formatCurrency, formatDate } from "@/lib/format";
import { ArrowLeft, Calendar, Clock, Cpu, Hash, Zap, Database } from "lucide-react";
import type { ToolEventItem } from "@/types/api";

const statusConfig: Record<string, { color: string; bg: string }> = {
  completed: { color: "var(--color-success)", bg: "var(--success-50)" },
  active: { color: "var(--brand-accent)", bg: "var(--brand-50)" },
  error: { color: "var(--color-danger)", bg: "var(--danger-50)" },
  pending: { color: "var(--color-warning)", bg: "var(--warning-50)" },
};

export default function SessionDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { t } = useTranslation();
  const navigate = useNavigate();

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ["session", id],
    queryFn: () => sessionsApi.detail(id!),
    enabled: !!id,
  });

  return (
    <motion.div
      className="space-y-6"
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.2, ease: [0.25, 0.1, 0.25, 1] }}
    >
      <PageMeta titleKey="pageTitle.sessionDetail" />

      {/* 顶部：返回 + 标题 */}
      <div className="flex items-center gap-4">
        <button
          onClick={() => navigate("/sessions")}
          className="size-9 flex items-center justify-center rounded-lg hover:bg-black/[0.04] dark:hover:bg-white/[0.06] transition-colors shrink-0"
          style={{ color: "var(--text-secondary)" }}
        >
          <ArrowLeft className="size-5" />
        </button>
        <div>
          <h1 className="text-display" style={{ color: "var(--text-primary)" }}>
            {t("sessions.detail.title")}
          </h1>
          <p className="text-caption font-mono mt-0.5" style={{ color: "var(--text-tertiary)" }}>
            {id}
          </p>
        </div>
      </div>

      {isLoading ? (
        <div className="space-y-4">
          <AppleSkeleton variant="card" />
          <AppleSkeleton variant="text" lines={5} />
        </div>
      ) : error ? (
        <StatusDisplay
          variant="error"
          title={t("common.networkError")}
          description={error.message}
          onAction={() => refetch()}
        />
      ) : data ? (
        <>
          {/* 元数据卡片 — 液态玻璃 */}
          <div className="rounded-2xl p-6" style={{ background: "var(--bg-surface)", border: "1px solid var(--border-subtle)" }}>
            <h3 className="text-title2 mb-4" style={{ color: "var(--text-primary)" }}>
              {t("sessions.detail.sessionInfo")}
            </h3>
            <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-x-8 gap-y-5">
              <MetaItem
                icon={Calendar}
                label={t("sessions.detail.meta.project")}
                value={data.project || "-"}
              />
              <MetaItem
                icon={Cpu}
                label={t("sessions.detail.meta.model")}
                value={data.model || "-"}
              />
              <MetaItem
                icon={Clock}
                label={t("sessions.detail.meta.startTime")}
                value={data.started_at ? formatDate(data.started_at) : "-"}
              />
              <MetaItem
                icon={Clock}
                label={t("sessions.detail.meta.duration")}
                value={data.duration_min != null ? `${data.duration_min.toFixed(1)} min` : "-"}
              />
              <MetaItem
                icon={Hash}
                label={t("sessions.detail.meta.totalTokens")}
                value={`${((data.input_tokens ?? 0) + (data.output_tokens ?? 0)).toLocaleString()}`}
              />
              <MetaItem
                icon={Hash}
                label={t("sessions.detail.meta.cost")}
                value={formatCurrency(data.total_cost)}
              />
              <MetaItem
                icon={Zap}
                label={t("sessions.detail.meta.efficiency")}
                value={`${(data.tokens_per_rmb ?? 0).toFixed(0)} Token/¥`}
              />
              <MetaItem
                icon={Database}
                label={t("sessions.detail.meta.cacheHit")}
                value={`${(data.cache_hit_tokens ?? 0).toLocaleString()}`}
              />
              <MetaItem
                icon={Zap}
                label={t("sessions.detail.meta.status")}
                value={
                  <StatusBadge status={data.status ?? "unknown"} />
                }
              />
            </div>
          </div>

          {/* Tool Events 表格 */}
          <div className="rounded-2xl overflow-hidden overflow-x-auto" style={{ background: "var(--bg-surface)", border: "1px solid var(--border-subtle)" }}>
            <div className="p-5 pb-3 flex items-center justify-between">
              <h3 className="text-title2" style={{ color: "var(--text-primary)" }}>
                Tool Events ({data.tool_events?.length ?? 0})
              </h3>
            </div>
            {!data.tool_events?.length ? (
              <p className="text-body px-5 pb-5" style={{ color: "var(--text-tertiary)" }}>
                {t("sessions.detail.noToolEvents")}
              </p>
            ) : (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>{t("sessions.detail.toolTable.toolName")}</TableHead>
                    <TableHead>{t("sessions.detail.toolTable.inputSize")}</TableHead>
                    <TableHead>{t("sessions.detail.toolTable.resultSize")}</TableHead>
                    <TableHead>{t("sessions.detail.toolTable.estInputTokens")}</TableHead>
                    <TableHead>{t("sessions.detail.toolTable.estResultTokens")}</TableHead>
                    <TableHead>{t("sessions.detail.toolTable.timestamp")}</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {data.tool_events.map((evt: ToolEventItem, i: number) => (
                    <TableRow key={i}>
                      <TableCell className="font-mono text-xs">{evt.name}</TableCell>
                      <TableCell>{evt.input_size?.toLocaleString() ?? "-"}</TableCell>
                      <TableCell>{evt.result_size?.toLocaleString() ?? "-"}</TableCell>
                      <TableCell>{evt.est_input_tokens?.toLocaleString() ?? "-"}</TableCell>
                      <TableCell>{evt.est_result_tokens?.toLocaleString() ?? "-"}</TableCell>
                      <TableCell className="text-xs">
                        {evt.timestamp ? new Date(evt.timestamp).toLocaleString() : "-"}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </div>
        </>
      ) : null}
    </motion.div>
  );
}

// ── 元数据项 ──

function MetaItem({
  icon: Icon,
  label,
  value,
}: {
  icon: React.ElementType;
  label: string;
  value: React.ReactNode;
}) {
  return (
    <div className="flex items-start gap-3">
      <div className="size-8 rounded-lg flex items-center justify-center shrink-0" style={{ background: "var(--secondary)" }}>
        <Icon className="size-4" style={{ color: "var(--text-tertiary)" }} />
      </div>
      <div className="min-w-0">
        <span className="text-caption block" style={{ color: "var(--text-tertiary)" }}>
          {label}
        </span>
        <span className="text-[13px] font-medium mt-0.5 block" style={{ color: "var(--text-primary)" }}>
          {value}
        </span>
      </div>
    </div>
  );
}

// ── 状态徽章 ──

function StatusBadge({ status }: { status: string }) {
  const cfg = statusConfig[status] ?? { color: "var(--text-tertiary)", bg: "var(--secondary)" };
  return (
    <span
      className="inline-flex items-center gap-1.5 text-[12px] font-medium px-2.5 py-0.5 rounded-full"
      style={{ color: cfg.color, background: cfg.bg }}
    >
      <span className="size-1.5 rounded-full" style={{ background: cfg.color }} />
      {status}
    </span>
  );
}
