import { useParams, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { projectsApi, sessionsApi } from "@/services/api";
import { PageHeader } from "@/components/page-header";
import { PageMeta } from "@/components/page-meta";
import { StatsCard } from "@/components/stats-card";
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
import { ArrowLeft, MessageSquare, DollarSign, PiggyBank } from "lucide-react";
import type { SessionItem } from "@/types/api";

const statusVariant: Record<string, "success" | "warning" | "danger" | "info" | "neutral"> = {
  completed: "success",
  active: "info",
  error: "danger",
  pending: "warning",
};

export default function ProjectDetailPage() {
  const { name } = useParams<{ name: string }>();
  const { t } = useTranslation();
  const navigate = useNavigate();

  const project = useQuery({
    queryKey: ["project", name],
    queryFn: () => projectsApi.detail(name!),
    enabled: !!name,
  });

  const sessions = useQuery({
    queryKey: ["projectSessions", name],
    queryFn: () =>
      sessionsApi.list({ project: name, limit: 50 }),
    enabled: !!name,
  });

  const isLoading = project.isLoading || sessions.isLoading;
  const isError = project.error || sessions.error;

  return (
    <div className="space-y-6">
      <PageMeta titleKey="pageTitle.projectDetail" />
      <PageHeader
        title={name ?? ""}
        description={project.data?.path ?? ""}
        breadcrumbs={[
          { label: t("nav.projects"), href: "/projects" },
          { label: name ?? "" },
        ]}
        actions={
          <GlassButton
            glassVariant="ghost"
            size="sm"
            onClick={() => navigate("/projects")}
          >
            <ArrowLeft className="size-4 mr-1" />
            {t("common.back")}
          </GlassButton>
        }
      />

      {isLoading ? (
        <div className="space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {Array.from({ length: 3 }).map((_, i) => (
              <GlassSkeleton key={i} variant="card" />
            ))}
          </div>
          <GlassSkeleton variant="text" lines={5} />
        </div>
      ) : isError ? (
        <StatusDisplay
          variant="error"
          title={t("common.networkError")}
          description={(project.error || sessions.error)!.message}
          onAction={() => { project.refetch(); sessions.refetch(); }}
        />
      ) : (
        <>
          {/* 统计行 */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <StatsCard
              title={t("projects.stats.sessionCount")}
              value={project.data?.sessions?.toLocaleString() ?? "0"}
              icon={<MessageSquare className="size-4 text-[var(--brand-accent)]" />}
              accentColor="blue"
            />
            <StatsCard
              title={t("projects.stats.totalCost")}
              value={formatCurrency(project.data?.total_cost ?? 0)}
              icon={<DollarSign className="size-4 text-[var(--brand-accent)]" />}
            />
            <StatsCard
              title={t("projects.stats.savedAmount")}
              value={formatCurrency(project.data?.cost_saved ?? 0)}
              icon={<PiggyBank className="size-4 text-[var(--color-success)]" />}
              accentColor="green"
            />
          </div>

          {/* Recent sessions in this project */}
          <GlassCard className="overflow-hidden">
            <h3 className="text-sm font-medium text-muted-foreground p-5 pb-3">
              {t("sessions.title")}
            </h3>
            {!sessions.data?.items?.length ? (
              <StatusDisplay variant="empty" title={t("sessions.noSessions")} description="" />
            ) : (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>{t("sessions.table.sessionId")}</TableHead>
                    <TableHead>{t("sessions.table.model")}</TableHead>
                    <TableHead>{t("sessions.table.startTime")}</TableHead>
                    <TableHead>{t("sessions.table.durationMin")}</TableHead>
                    <TableHead>{t("sessions.table.inputTokens")}</TableHead>
                    <TableHead>{t("sessions.table.cost")}</TableHead>
                    <TableHead>{t("sessions.table.status")}</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {sessions.data.items.map((s: SessionItem) => (
                    <TableRow
                      key={s.session_id}
                      className="cursor-pointer"
                      onClick={() => navigate(`/sessions/${s.session_id}`)}
                    >
                      <TableCell className="font-mono text-xs max-w-24 truncate">
                        {s.session_id.slice(0, 12)}...
                      </TableCell>
                      <TableCell>{s.model || "-"}</TableCell>
                      <TableCell>{s.started_at ? formatDate(s.started_at) : "-"}</TableCell>
                      <TableCell>{s.duration_min?.toFixed(1) ?? "-"}</TableCell>
                      <TableCell>
                        {((s.input_tokens ?? 0) + (s.output_tokens ?? 0)).toLocaleString()}
                      </TableCell>
                      <TableCell>{formatCurrency(s.total_cost)}</TableCell>
                      <TableCell>
                        <GlassBadge variant={statusVariant[s.status] ?? "neutral"}>
                          {s.status ?? "-"}
                        </GlassBadge>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </GlassCard>
        </>
      )}
    </div>
  );
}
