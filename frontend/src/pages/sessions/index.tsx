import { useState, useCallback, useMemo } from "react";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { motion } from "framer-motion";
import { useSessions, useProjectNames, useModelNames } from "@/hooks/use-sessions";
import { PageMeta } from "@/components/page-meta";
import { AppleCard } from "@/components/ui/apple-card";
import { AppleSkeleton } from "@/components/ui/apple-skeleton";
import { StatusDisplay } from "@/components/status-display";
import { DataTable, type DataTableColumn } from "@/components/ui/data-table";
import { AppleInput } from "@/components/ui/apple-input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { StatusBadge, type StatusType } from "@/components/ui/status-badge";
import { Pagination } from "@/components/ui/pagination";
import { formatCurrency, formatDate, formatDuration } from "@/lib/format";
import { RotateCcw } from "lucide-react";
import type { SessionItem } from "@/types/api";

const PAGE_SIZES = [20, 50, 100];
const ALL_VALUE = "__all__";

export default function SessionsPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();

  const [project, setProject] = useState(ALL_VALUE);
  const [model, setModel] = useState(ALL_VALUE);
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [page, setPage] = useState(0);
  const [pageSize, setPageSize] = useState(20);

  const { data: projectNames } = useProjectNames();
  const { data: modelNames } = useModelNames();

  const projectParam = project === ALL_VALUE ? "" : project;
  const modelParam = model === ALL_VALUE ? "" : model;
  const sessions = useSessions(projectParam, modelParam, startDate, endDate, page, pageSize);

  const hasActiveFilters = project !== ALL_VALUE || model !== ALL_VALUE || startDate || endDate;

  const handleReset = useCallback(() => {
    setProject(ALL_VALUE);
    setModel(ALL_VALUE);
    setStartDate("");
    setEndDate("");
    setPage(0);
  }, []);

  const handleProjectChange = useCallback((v: string | null) => { setProject(v ?? ALL_VALUE); setPage(0); }, []);
  const handleModelChange = useCallback((v: string | null) => { setModel(v ?? ALL_VALUE); setPage(0); }, []);
  const handleStartDateChange = useCallback((e: React.ChangeEvent<HTMLInputElement>) => { setStartDate(e.target.value); setPage(0); }, []);
  const handleEndDateChange = useCallback((e: React.ChangeEvent<HTMLInputElement>) => { setEndDate(e.target.value); setPage(0); }, []);
  const handlePageSizeChange = useCallback((v: string | null) => { setPageSize(Number(v)); setPage(0); }, []);
  const handlePageChange = useCallback((p: number) => setPage(p - 1), []);

  const handleRowClick = useCallback((s: SessionItem) => navigate(`/sessions/${s.session_id}`), [navigate]);

  // ── 表格列定义 ──
  const columns: DataTableColumn<SessionItem>[] = useMemo(() => [
    {
      key: "session_id",
      header: t("sessions.table.sessionId"),
      width: 140,
      className: "code",
      render: (s) => (
        <span
          title={s.session_id}
          className="font-mono text-[11px]"
          style={{ color: "var(--text-tertiary)" }}
        >
          {s.session_id.slice(0, 12)}...
        </span>
      ),
    },
    {
      key: "project",
      header: t("sessions.table.project"),
      width: 130,
      render: (s) => s.project || "-",
    },
    {
      key: "model",
      header: t("sessions.table.model"),
      width: 150,
      render: (s) => s.model || "-",
    },
    {
      key: "started_at",
      header: t("sessions.table.startTime"),
      width: 140,
      render: (s) => (s.started_at ? formatDate(s.started_at) : "-"),
    },
    {
      key: "duration_min",
      header: t("sessions.table.durationMin"),
      width: 80,
      className: "number",
      render: (s) => (s.duration_min != null ? formatDuration(s.duration_min) : "-"),
    },
    {
      key: "input_tokens",
      header: t("sessions.table.inputTokens"),
      width: 100,
      className: "number",
      sortable: true,
      render: (s) => (s.input_tokens != null ? s.input_tokens.toLocaleString() : "-"),
    },
    {
      key: "output_tokens",
      header: t("sessions.table.outputTokens"),
      width: 100,
      className: "number",
      sortable: true,
      render: (s) => (s.output_tokens != null ? s.output_tokens.toLocaleString() : "-"),
    },
    {
      key: "total_cost",
      header: t("sessions.table.cost"),
      width: 110,
      className: "amount",
      sortable: true,
      render: (s) => (
        <span className="font-medium tabular-nums">{formatCurrency(s.total_cost)}</span>
      ),
    },
    {
      key: "status",
      header: t("sessions.table.status"),
      width: 90,
      render: (s) => (
        <StatusBadge status={(s.status || "pending") as StatusType} />
      ),
    },
  ], [t]);

  return (
    <motion.div
      className="space-y-6"
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.2, ease: [0.25, 0.1, 0.25, 1] }}
    >
      <PageMeta titleKey="pageTitle.sessions" />

      {/* 页面标题 */}
      <div>
        <h1 className="text-display" style={{ color: "var(--text-primary)" }}>
          {t("nav.sessions")}
        </h1>
        {sessions.data && (
          <p className="text-body mt-1" style={{ color: "var(--text-tertiary)" }}>
            {t("common.totalItems", { count: sessions.data.total })}
          </p>
        )}
      </div>

      {/* 筛选栏 — Apple 风格 */}
      <AppleCard className="p-4 flex flex-wrap items-end gap-3">
        <div className="flex flex-col gap-1">
          <label className="text-caption font-medium" style={{ color: "var(--text-secondary)" }}>
            {t("sessions.filter.project")}
          </label>
          <Select value={project} onValueChange={handleProjectChange}>
            <SelectTrigger className="min-w-[120px] max-w-[200px]">
              <span className="truncate">
                {project === ALL_VALUE ? t("sessions.filter.all") : project}
              </span>
            </SelectTrigger>
            <SelectContent
              align="start"
              sideOffset={({ side: s }) => (s === "top" ? 28 : 6)}
              collisionPadding={{ top: 28, bottom: 8, left: 8, right: 8 }}
            >
              <SelectItem value={ALL_VALUE}>{t("sessions.filter.all")}</SelectItem>
              {projectNames?.map((p) => (
                <SelectItem key={p} value={p}>{p}</SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>

        <div className="flex flex-col gap-1">
          <label className="text-caption font-medium" style={{ color: "var(--text-secondary)" }}>
            {t("sessions.filter.model")}
          </label>
          <Select value={model} onValueChange={handleModelChange}>
            <SelectTrigger className="min-w-[120px] max-w-[200px]">
              <span className="truncate">
                {model === ALL_VALUE ? t("sessions.filter.all") : model}
              </span>
            </SelectTrigger>
            <SelectContent
              align="start"
              sideOffset={({ side: s }) => (s === "top" ? 28 : 6)}
              collisionPadding={{ top: 28, bottom: 8, left: 8, right: 8 }}
            >
              <SelectItem value={ALL_VALUE}>{t("sessions.filter.all")}</SelectItem>
              {modelNames?.map((m) => (
                <SelectItem key={m} value={m}>{m}</SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>

        <div className="flex flex-col gap-1">
          <label className="text-caption font-medium" style={{ color: "var(--text-secondary)" }}>
            {t("sessions.filter.startDate")}
          </label>
          <AppleInput
            type={startDate ? "date" : "text"}
            value={startDate}
            onChange={handleStartDateChange}
            onFocus={(e) => { e.currentTarget.type = "date"; }}
            onBlur={(e) => { if (!e.currentTarget.value) e.currentTarget.type = "text"; }}
            placeholder={t("sessions.filter.selectDate")}
          />
        </div>

        <div className="flex flex-col gap-1">
          <label className="text-caption font-medium" style={{ color: "var(--text-secondary)" }}>
            {t("sessions.filter.endDate")}
          </label>
          <AppleInput
            type={endDate ? "date" : "text"}
            value={endDate}
            onChange={handleEndDateChange}
            onFocus={(e) => { e.currentTarget.type = "date"; }}
            onBlur={(e) => { if (!e.currentTarget.value) e.currentTarget.type = "text"; }}
            placeholder={t("sessions.filter.selectDate")}
          />
        </div>

        <div className="flex flex-col gap-1">
          <label className="text-caption font-medium" style={{ color: "var(--text-secondary)" }}>
            {t("sessions.filter.pageSize")}
          </label>
          <Select value={String(pageSize)} onValueChange={handlePageSizeChange}>
            <SelectTrigger className="w-[72px]">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {PAGE_SIZES.map((s) => (
                <SelectItem key={s} value={String(s)}>{s}</SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>

        {hasActiveFilters && (
          <button
            onClick={handleReset}
            className="flex items-center gap-1.5 h-9 px-3 rounded-lg text-[12px] font-medium transition-colors"
            style={{ color: "var(--brand-accent)", background: "var(--brand-50)" }}
          >
            <RotateCcw className="size-3" strokeWidth={1.75} />
            {t("common.reset")}
          </button>
        )}
      </AppleCard>

      {/* 数据表格 */}
      {sessions.isLoading ? (
        <AppleSkeleton variant="text" lines={10} />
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
          <DataTable<SessionItem>
            data={sessions.data.items}
            columns={columns}
            keyExtractor={(s) => s.session_id}
            onRowClick={handleRowClick}
            searchable
            searchPlaceholder={t("sessions.filter.search")}
            searchFields={["session_id", "project", "model"]}
            disableRowAnimation
            showFooterCount={false}
            testId="sessions-table"
          />

          {/* 分页 */}
          <Pagination
            page={page + 1}
            pageSize={pageSize}
            total={sessions.data?.total ?? 0}
            onChange={handlePageChange}
          />
        </>
      )}
    </motion.div>
  );
}
