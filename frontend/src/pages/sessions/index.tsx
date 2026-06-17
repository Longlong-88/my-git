import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { useSessions, useProjectNames, useModelNames } from "@/hooks/use-sessions";
import { PageHeader } from "@/components/page-header";
import { PageMeta } from "@/components/page-meta";
import { GlassCard } from "@/components/ui/glass-card";
import { GlassButton } from "@/components/ui/glass-button";
import { GlassInput } from "@/components/ui/glass-input";
import { GlassBadge } from "@/components/ui/glass-badge";
import { GlassSkeleton } from "@/components/ui/glass-skeleton";
import { StatusDisplay } from "@/components/status-display";
import { VirtualTable } from "@/components/ui/virtual-table";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { formatCurrency, formatDate } from "@/lib/format";
import { RotateCcw, ChevronLeft, ChevronRight } from "lucide-react";
import type { SessionItem } from "@/types/api";

const PAGE_SIZES = [20, 50, 100];
const VIRTUAL_THRESHOLD = 30;

const statusVariant: Record<string, "success" | "warning" | "danger" | "info" | "neutral"> = {
  completed: "success",
  active: "info",
  error: "danger",
  pending: "warning",
};

export default function SessionsPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();

  const [project, setProject] = useState("");
  const [model, setModel] = useState("");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [page, setPage] = useState(0);
  const [pageSize, setPageSize] = useState(20);

  const { data: projectNames } = useProjectNames();
  const { data: modelNames } = useModelNames();
  const sessions = useSessions(project, model, startDate, endDate, page, pageSize);

  const totalPages = Math.max(1, Math.ceil((sessions.data?.total ?? 0) / pageSize));
  const useVirtual = (sessions.data?.items?.length ?? 0) > VIRTUAL_THRESHOLD;

  const handleReset = () => {
    setProject("");
    setModel("");
    setStartDate("");
    setEndDate("");
    setPage(0);
  };

  return (
    <div className="space-y-6">
      <PageMeta titleKey="pageTitle.sessions" />
      <PageHeader title={t("nav.sessions")} />

      {/* 筛选栏 */}
      <GlassCard className="flex flex-wrap items-end gap-3 p-4">
        <div className="flex flex-col gap-1 min-w-0">
          <label className="text-xs text-muted-foreground">{t("sessions.filter.project")}</label>
          <Select value={project} onValueChange={(v) => { setProject(v ?? ""); setPage(0); }}>
            <SelectTrigger className="w-36">
              <SelectValue placeholder={t("sessions.filter.all")} />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="">{t("sessions.filter.all")}</SelectItem>
              {projectNames?.map((p) => (
                <SelectItem key={p} value={p}>{p}</SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
        <div className="flex flex-col gap-1 min-w-0">
          <label className="text-xs text-muted-foreground">{t("sessions.filter.model")}</label>
          <Select value={model} onValueChange={(v) => { setModel(v ?? ""); setPage(0); }}>
            <SelectTrigger className="w-36">
              <SelectValue placeholder={t("sessions.filter.all")} />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="">{t("sessions.filter.all")}</SelectItem>
              {modelNames?.map((m) => (
                <SelectItem key={m} value={m}>{m}</SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
        <div className="flex flex-col gap-1">
          <label className="text-xs text-muted-foreground">{t("sessions.filter.startDate")}</label>
          <GlassInput
            type="date"
            value={startDate}
            placeholder=" "
            onChange={(e) => { setStartDate(e.target.value); setPage(0); }}
            className="w-36 date-input-clean"
          />
        </div>
        <div className="flex flex-col gap-1">
          <label className="text-xs text-muted-foreground">{t("sessions.filter.endDate")}</label>
          <GlassInput
            type="date"
            value={endDate}
            placeholder=" "
            onChange={(e) => { setEndDate(e.target.value); setPage(0); }}
            className="w-36 date-input-clean"
          />
        </div>
        <style>{`
          .date-input-clean[type="date"]:not(:focus):not(:valid) {
            color: transparent;
          }
          .date-input-clean[type="date"]:not(:focus):not(:valid)::-webkit-datetime-edit {
            color: transparent;
          }
        `}</style>
        <div className="flex flex-col gap-1">
          <label className="text-xs text-muted-foreground">{t("sessions.perPage") ?? "Per page"}</label>
          <Select value={String(pageSize)} onValueChange={(v) => { setPageSize(Number(v)); setPage(0); }}>
            <SelectTrigger className="w-20"><SelectValue /></SelectTrigger>
            <SelectContent>
              {PAGE_SIZES.map((s) => <SelectItem key={s} value={String(s)}>{s}</SelectItem>)}
            </SelectContent>
          </Select>
        </div>
        <GlassButton glassVariant="outlined" onClick={handleReset} className="h-8">
          <RotateCcw className="size-3.5 mr-1" />
          {t("common.reset")}
        </GlassButton>
      </GlassCard>

      {/* Table */}
      {sessions.isLoading ? (
        <GlassSkeleton variant="text" lines={8} />
      ) : sessions.error ? (
        <StatusDisplay
          variant="error"
          title={t("common.networkError")}
          description={sessions.error.message}
          onAction={() => sessions.refetch()}
        />
      ) : !sessions.data?.items?.length ? (
        <StatusDisplay variant="empty" title={t("sessions.noSessions")} />
      ) : (
        <>
          <GlassCard className="overflow-hidden" data-testid="sessions-table">
            {useVirtual ? (
              <VirtualTable<SessionItem>
                data={sessions.data.items}
                rowHeight={48}
                maxHeight={600}
                onRowClick={(s) => navigate(`/sessions/${s.session_id}`)}
                columns={[
                  { key: "session_id", header: t("sessions.table.sessionId"), width: 140, className: "font-mono text-xs", render: (s) => s.session_id.slice(0, 12) + "..." },
                  { key: "project", header: t("sessions.table.project"), width: 140, render: (s) => s.project ?? "-" },
                  { key: "model", header: t("sessions.table.model"), width: 160, render: (s) => s.model ?? "-" },
                  { key: "started_at", header: t("sessions.table.startTime"), width: 150, render: (s) => s.started_at ? formatDate(s.started_at) : "-" },
                  { key: "duration_min", header: t("sessions.table.durationMin"), width: 90, render: (s) => s.duration_min?.toFixed(1) ?? "-" },
                  { key: "input_tokens", header: t("sessions.table.inputTokens"), width: 110, render: (s) => s.input_tokens?.toLocaleString() ?? "-" },
                  { key: "output_tokens", header: t("sessions.table.outputTokens"), width: 110, render: (s) => s.output_tokens?.toLocaleString() ?? "-" },
                  { key: "total_cost", header: t("sessions.table.cost"), width: 120, render: (s) => formatCurrency(s.total_cost) },
                  { key: "status", header: t("sessions.table.status"), width: 100, render: (s) => <GlassBadge variant={statusVariant[s.status] ?? "neutral"}>{s.status ?? "-"}</GlassBadge> },
                ]}
              />
            ) : (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>{t("sessions.table.sessionId")}</TableHead>
                    <TableHead>{t("sessions.table.project")}</TableHead>
                    <TableHead>{t("sessions.table.model")}</TableHead>
                    <TableHead>{t("sessions.table.startTime")}</TableHead>
                    <TableHead>{t("sessions.table.durationMin")}</TableHead>
                    <TableHead>{t("sessions.table.inputTokens")}</TableHead>
                    <TableHead>{t("sessions.table.outputTokens")}</TableHead>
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
                      <TableCell className="font-mono text-xs max-w-28 truncate">
                        {s.session_id.slice(0, 12)}...
                      </TableCell>
                      <TableCell>{s.project || "-"}</TableCell>
                      <TableCell>{s.model || "-"}</TableCell>
                      <TableCell>{s.started_at ? formatDate(s.started_at) : "-"}</TableCell>
                      <TableCell>{s.duration_min?.toFixed(1) ?? "-"}</TableCell>
                      <TableCell>{s.input_tokens?.toLocaleString() ?? "-"}</TableCell>
                      <TableCell>{s.output_tokens?.toLocaleString() ?? "-"}</TableCell>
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

          {/* Pagination */}
          <div className="flex items-center justify-center gap-3">
            <GlassButton
              glassVariant="outlined"
              size="sm"
              disabled={page === 0}
              onClick={() => setPage((p) => p - 1)}
            >
              <ChevronLeft className="size-4" />
            </GlassButton>
            <span className="text-sm text-muted-foreground">
              {t("sessions.pagination", { page: page + 1, total: totalPages, totalItems: sessions.data?.total ?? 0 })}
            </span>
            <GlassButton
              glassVariant="outlined"
              size="sm"
              disabled={page >= totalPages - 1}
              onClick={() => setPage((p) => p + 1)}
            >
              <ChevronRight className="size-4" />
            </GlassButton>
          </div>
        </>
      )}
    </div>
  );
}
