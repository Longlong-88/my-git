import { useParams, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { sessionsApi } from "@/services/api";
import { PageHeader } from "@/components/page-header";
import { PageMeta } from "@/components/page-meta";
import { GlassCard } from "@/components/ui/glass-card";
import { GlassButton } from "@/components/ui/glass-button";
import { GlassBadge } from "@/components/ui/glass-badge";
import { GlassSkeleton } from "@/components/ui/glass-skeleton";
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
import { ArrowLeft } from "lucide-react";
import type { ToolEventItem } from "@/types/api";

const statusVariant: Record<string, "success" | "warning" | "danger" | "info" | "neutral"> = {
  completed: "success",
  active: "info",
  error: "danger",
  pending: "warning",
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
    <div className="space-y-6">
      <PageMeta titleKey="pageTitle.sessionDetail" />
      <PageHeader
        title={t("sessions.detail.title")}
        breadcrumbs={[
          { label: t("nav.sessions"), href: "/sessions" },
          { label: id?.slice(0, 16) ?? "" },
        ]}
        actions={
          <GlassButton
            glassVariant="ghost"
            size="sm"
            onClick={() => navigate("/sessions")}
          >
            <ArrowLeft className="size-4 mr-1" />
            {t("common.back")}
          </GlassButton>
        }
      />

      {isLoading ? (
        <div className="space-y-4">
          <GlassSkeleton variant="card" />
          <GlassSkeleton variant="text" lines={5} />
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
          {/* 元数据卡片 */}
          <GlassCard className="p-5">
            <h3 className="text-sm font-medium text-muted-foreground mb-4">
              {t("sessions.detail.sessionInfo")}
            </h3>
            <div className="grid grid-cols-2 md:grid-cols-3 gap-y-4 gap-x-8">
              <MetaItem label={t("sessions.detail.meta.project")} value={data.project || "-"} />
              <MetaItem label={t("sessions.detail.meta.model")} value={data.model || "-"} />
              <MetaItem
                label={t("sessions.detail.meta.startTime")}
                value={data.started_at ? formatDate(data.started_at) : "-"}
              />
              <MetaItem
                label={t("sessions.detail.meta.duration")}
                value={data.duration_min != null ? `${data.duration_min.toFixed(1)} min` : "-"}
              />
              <MetaItem
                label={t("sessions.detail.meta.totalTokens")}
                value={`${((data.input_tokens ?? 0) + (data.output_tokens ?? 0)).toLocaleString()}`}
              />
              <MetaItem label={t("sessions.detail.meta.cost")} value={formatCurrency(data.total_cost)} />
              <MetaItem label={t("sessions.detail.meta.efficiency")} value={`${(data.tokens_per_rmb ?? 0).toFixed(0)} Token/¥`} />
              <MetaItem label={t("sessions.detail.meta.cacheHit")} value={`${(data.cache_hit_tokens ?? 0).toLocaleString()}`} />
              <MetaItem
                label={t("sessions.detail.meta.status")}
                value={
                  <GlassBadge variant={statusVariant[data.status] ?? "neutral"}>
                    {data.status ?? "-"}
                  </GlassBadge>
                }
              />
            </div>
          </GlassCard>

          {/* Tool Events */}
          <GlassCard className="overflow-hidden">
            <h3 className="text-sm font-medium text-muted-foreground p-5 pb-3">
              Tool Events ({data.tool_events?.length ?? 0})
            </h3>
            {!data.tool_events?.length ? (
              <p className="text-sm text-muted-foreground px-5 pb-5">{t("sessions.detail.noToolEvents")}</p>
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
                      <TableCell>
                        {evt.timestamp ? new Date(evt.timestamp).toLocaleString() : "-"}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </GlassCard>
        </>
      ) : null}
    </div>
  );
}

function MetaItem({
  label,
  value,
}: {
  label: string;
  value: React.ReactNode;
}) {
  return (
    <div>
      <span className="text-xs text-muted-foreground block">{label}</span>
      <span className="text-sm font-medium mt-0.5 inline-block">
        {value}
      </span>
    </div>
  );
}
