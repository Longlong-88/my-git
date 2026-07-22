import { useParams, useNavigate, Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { motion } from "framer-motion";
import { projectsApi, sessionsApi } from "@/services/api";
import { PageMeta } from "@/components/page-meta";
import { StatsCard } from "@/components/stats-card";
import { AppleCard } from "@/components/ui/apple-card";
import { AppleButton } from "@/components/ui/apple-button";
import { AppleBadge } from "@/components/ui/apple-badge";
import { AppleSkeleton } from "@/components/ui/apple-skeleton";
import { StatusDisplay } from "@/components/status-display";
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from "@/components/ui/table";
import { formatCurrency, formatDate } from "@/lib/format";
import { ArrowLeft, ChevronRight, MessageSquare, DollarSign, PiggyBank, Folder } from "lucide-react";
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
    queryFn: () => sessionsApi.list({ project: name, limit: 50 }),
    enabled: !!name,
  });

  const isLoading = project.isLoading || sessions.isLoading;
  const isError = project.error || sessions.error;

  return (
    <motion.div
      className="space-y-6"
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.2, ease: [0.25, 0.1, 0.25, 1] }}
    >
      <PageMeta titleKey="pageTitle.projectDetail" />

      {/* ── 面包屑 + 返回 ── */}
      <div className="flex items-center justify-between flex-wrap gap-4">
        <div className="min-w-0">
          <nav className="flex items-center gap-1 text-caption mb-1" style={{ color: "var(--text-tertiary)" }}>
            <Link to="/projects" className="hover:text-[var(--text-secondary)] transition-colors">
              {t("nav.projects")}
            </Link>
            <ChevronRight className="size-3 shrink-0" />
            <span className="text-body font-medium truncate" style={{ color: "var(--text-primary)" }}>
              {name}
            </span>
          </nav>
          <h1 className="text-display truncate" style={{ color: "var(--text-primary)" }}>
            {name ?? ""}
          </h1>
          {project.data?.path && (
            <p className="text-body mt-1 flex items-center gap-1.5" style={{ color: "var(--text-tertiary)" }}>
              <Folder className="size-3.5" />
              {project.data.path}
            </p>
          )}
        </div>
        <AppleButton variant="ghost" size="sm" onClick={() => navigate("/projects")}>
          <ArrowLeft className="size-4 mr-1" />
          {t("common.back")}
        </AppleButton>
      </div>

      {/* ── 加载 / 错误态 ── */}
      {isLoading ? (
        <div className="space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {Array.from({ length: 3 }).map((_, i) => (
              <AppleSkeleton key={i} variant="card" />
            ))}
          </div>
          <AppleSkeleton variant="text" lines={5} />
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
          {/* ── 统计卡片行 ── */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <motion.div
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.3, delay: 0.05, ease: [0.25, 0.1, 0.25, 1] }}
            >
              <StatsCard
                title={t("projects.stats.sessionCount")}
                value={project.data?.sessions?.toLocaleString() ?? "0"}
                icon={<MessageSquare className="size-4" style={{ color: "var(--brand-accent)" }} />}
                accentColor="blue"
              />
            </motion.div>
            <motion.div
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.3, delay: 0.1, ease: [0.25, 0.1, 0.25, 1] }}
            >
              <StatsCard
                title={t("projects.stats.totalCost")}
                value={formatCurrency(project.data?.total_cost ?? 0)}
                icon={<DollarSign className="size-4" style={{ color: "var(--brand-accent)" }} />}
              />
            </motion.div>
            <motion.div
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.3, delay: 0.15, ease: [0.25, 0.1, 0.25, 1] }}
            >
              <StatsCard
                title={t("projects.stats.savedAmount")}
                value={formatCurrency(project.data?.cost_saved ?? 0)}
                icon={<PiggyBank className="size-4" style={{ color: "var(--color-success)" }} />}
                accentColor="green"
              />
            </motion.div>
          </div>

          {/* ── 项目内近期会话 ── */}
          <motion.div
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.3, delay: 0.2, ease: [0.25, 0.1, 0.25, 1] }}
          >
            <AppleCard noPadding className="overflow-hidden overflow-x-auto">
              <div className="p-5 pb-3">
                <h3 className="text-title2" style={{ color: "var(--text-primary)" }}>
                  {t("sessions.title")}
                </h3>
              </div>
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
                    {sessions.data.items.map((s: SessionItem, i: number) => (
                      <TableRow
                        key={s.session_id}
                        className="cursor-pointer animate-fade-in"
                        style={{ animationDelay: `${i * 30}ms` }}
                        onClick={() => navigate(`/sessions/${s.session_id}`)}
                      >
                        <TableCell className="font-mono text-xs max-w-24 truncate">
                          {s.session_id.slice(0, 12)}...
                        </TableCell>
                        <TableCell>{s.model || "-"}</TableCell>
                        <TableCell className="text-xs tabular-nums">{s.started_at ? formatDate(s.started_at) : "-"}</TableCell>
                        <TableCell className="tabular-nums">{s.duration_min?.toFixed(1) ?? "-"}</TableCell>
                        <TableCell className="tabular-nums">
                          {((s.input_tokens ?? 0) + (s.output_tokens ?? 0)).toLocaleString()}
                        </TableCell>
                        <TableCell className="tabular-nums">{formatCurrency(s.total_cost)}</TableCell>
                        <TableCell>
                          <AppleBadge variant={statusVariant[s.status] ?? "neutral"}>
                            {s.status ?? "-"}
                          </AppleBadge>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              )}
            </AppleCard>
          </motion.div>
        </>
      )}
    </motion.div>
  );
}
