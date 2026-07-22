import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { motion } from "framer-motion";
import { projectsApi } from "@/services/api";
import { PageMeta } from "@/components/page-meta";
import { AppleCard } from "@/components/ui/apple-card";
import { AppleButton } from "@/components/ui/apple-button";
import { AppleInput } from "@/components/ui/apple-input";
import { AppleModal, AppleModalClose } from "@/components/ui/apple-modal";
import { AppleSkeleton } from "@/components/ui/apple-skeleton";
import { StatusDisplay } from "@/components/status-display";
import { formatCurrency, formatNumber } from "@/lib/format";
import { notify } from "@/lib/toast";
import {
  FolderKanban, MessageSquare, DollarSign, PiggyBank,
  Plus, Pencil, Trash2,
} from "lucide-react";
import type { ProjectItem } from "@/types/api";

// ── 创建/编辑对话框 ──────────────────────────────────────────────────────────────

function ProjectDialog({
  open,
  onClose,
  onSave,
  initial,
  saving,
}: {
  open: boolean;
  onClose: () => void;
  onSave: (name: string, path: string, isNew: boolean, oldName?: string) => void;
  initial?: ProjectItem;
  saving?: boolean;
}) {
  const { t } = useTranslation();
  const isNew = !initial;
  const [name, setName] = useState(initial?.project ?? "");
  const [path, setPath] = useState(initial?.path ?? "");

  if (!open) return null;

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    onSave(name.trim(), path.trim(), isNew, initial?.project);
  };

  return (
    <AppleModal
      open={open}
      onOpenChange={(v) => { if (!v) onClose(); }}
      title={isNew ? t("projects.createProject") : t("projects.editProject")}
      footer={
        <div className="flex items-center gap-3">
          <AppleModalClose>
            <AppleButton variant="secondary" size="sm">{t("common.cancel")}</AppleButton>
          </AppleModalClose>
          <AppleButton type="button" size="sm" disabled={saving || !name.trim()} onClick={handleSubmit}>
            {saving ? t("common.saving") : isNew ? t("common.create") : t("common.save")}
          </AppleButton>
        </div>
      }
    >
      <div className="flex flex-col gap-4">
        <label className="flex flex-col gap-1">
          <span className="text-caption" style={{ color: "var(--text-secondary)" }}>{t("projects.form.name")} *</span>
          <AppleInput
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder={t("projects.placeholders.name")}
            required
            autoFocus
          />
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-caption" style={{ color: "var(--text-secondary)" }}>{t("projects.form.path")}</span>
          <AppleInput
            value={path}
            onChange={(e) => setPath(e.target.value)}
            placeholder={t("projects.placeholders.path")}
          />
        </label>
      </div>
    </AppleModal>
  );
}

// ── MiniStat ────────────────────────────────────────────────────────────────────

function MiniStat({
  icon,
  label,
  value,
  accent,
}: {
  icon: React.ReactNode;
  label: string;
  value: string;
  accent?: boolean;
}) {
  return (
    <div className="flex items-center gap-1.5">
      <span style={{ color: "var(--text-tertiary)" }} className="shrink-0">{icon}</span>
      <div className="min-w-0">
        <span className="text-caption block" style={{ color: "var(--text-tertiary)" }}>{label}</span>
        <span className="text-body font-medium tabular-nums" style={{ color: accent ? "var(--color-success)" : "var(--text-primary)" }}>
          {value}
        </span>
      </div>
    </div>
  );
}

// ── 确认删除对话框 ──────────────────────────────────────────────────────────────

function ConfirmDialog({
  open,
  title,
  message,
  onConfirm,
  onCancel,
  loading,
}: {
  open: boolean;
  title: string;
  message: string;
  onConfirm: () => void;
  onCancel: () => void;
  loading?: boolean;
}) {
  const { t } = useTranslation();
  if (!open) return null;

  return (
    <AppleModal
      open={open}
      onOpenChange={(v) => { if (!v) onCancel(); }}
      title={title}
      footer={
        <div className="flex items-center gap-3">
          <AppleModalClose>
            <AppleButton variant="secondary" size="sm">{t("common.cancel")}</AppleButton>
          </AppleModalClose>
          <AppleButton
            size="sm"
            onClick={onConfirm}
            disabled={loading}
            style={{ background: "var(--color-danger)", color: "white" }}
          >
            {loading ? t("common.deleting") : t("common.delete")}
          </AppleButton>
        </div>
      }
    >
      <p className="text-body" style={{ color: "var(--text-secondary)" }}>{message}</p>
    </AppleModal>
  );
}

// ── 项目列表页 ──────────────────────────────────────────────────────────────────

export default function ProjectsPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ["projects"],
    queryFn: () => projectsApi.list(),
    staleTime: 30_000,
  });

  const [dialogOpen, setDialogOpen] = useState(false);
  const [editing, setEditing] = useState<ProjectItem | undefined>(undefined);
  const [deleting, setDeleting] = useState<ProjectItem | null>(null);

  const createMutation = useMutation({
    mutationFn: (body: { project: string; path: string }) => projectsApi.create(body),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["projects"] });
      notify.success(t("projects.notify.created"));
      setDialogOpen(false);
    },
    onError: (err) => notify.error(err instanceof Error ? err.message : "创建项目失败"),
  });

  const updateMutation = useMutation({
    mutationFn: ({ name, body }: { name: string; body: { project?: string; path?: string } }) =>
      projectsApi.update(name, body),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["projects"] });
      notify.success(t("projects.notify.updated"));
      setDialogOpen(false);
      setEditing(undefined);
    },
    onError: (err) => notify.error(err instanceof Error ? err.message : "更新项目失败"),
  });

  const deleteMutation = useMutation({
    mutationFn: (name: string) => projectsApi.delete(name),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["projects"] });
      notify.success(t("projects.notify.deleted"));
      setDeleting(null);
    },
    onError: (err) => notify.error(err instanceof Error ? err.message : "删除项目失败"),
  });

  const saving = createMutation.isPending || updateMutation.isPending;
  const deletingProject = deleteMutation.isPending;

  const handleSave = (name: string, path: string, isNew: boolean, oldName?: string) => {
    if (isNew) {
      createMutation.mutate({ project: name, path });
    } else if (oldName) {
      const body: { project?: string; path?: string } = {};
      if (name !== oldName) body.project = name;
      if (path !== (editing?.path ?? "")) body.path = path;
      updateMutation.mutate({ name: oldName, body });
    }
  };

  const handleDelete = () => {
    if (deleting) deleteMutation.mutate(deleting.project);
  };

  return (
    <motion.div
      className="space-y-6"
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.2, ease: [0.25, 0.1, 0.25, 1] }}
    >
      <PageMeta titleKey="pageTitle.projects" />

      {/* ── 页面标题 + 操作 ── */}
      <div className="flex items-center justify-between flex-wrap gap-4">
        <div>
          <h1 className="text-display" style={{ color: "var(--text-primary)" }}>
            {t("nav.projects")}
          </h1>
          <p className="text-body mt-1" style={{ color: "var(--text-tertiary)" }}>
            {data?.length != null ? t("common.count", { count: data.length }) : ""}
          </p>
        </div>
        <AppleButton
          onClick={() => { setEditing(undefined); setDialogOpen(true); }}
          className="shrink-0"
        >
          <Plus className="size-4 mr-1.5" />
          {t("projects.createProject")}
        </AppleButton>
      </div>

      {/* ── 状态处理 ── */}
      {isLoading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {Array.from({ length: 6 }).map((_, i) => (
            <AppleSkeleton key={i} variant="card" />
          ))}
        </div>
      ) : error ? (
        <StatusDisplay
          variant="error"
          title={t("common.networkError")}
          description={error.message}
          onAction={() => refetch()}
        />
      ) : !data?.length ? (
          <motion.div
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.3, ease: [0.25, 0.1, 0.25, 1] }}
        >
          <AppleCard className="p-10 text-center">
            <div className="size-14 rounded-2xl mx-auto mb-4 flex items-center justify-center" style={{ background: "var(--secondary)" }}>
              <FolderKanban className="size-7" style={{ color: "var(--text-tertiary)" }} strokeWidth={1.5} />
            </div>
            <h3 className="text-title2 mb-1" style={{ color: "var(--text-primary)" }}>
              {t("projects.noProjects")}
            </h3>
            <p className="text-body" style={{ color: "var(--text-tertiary)" }}>
              {t("projects.noProjectsDesc")}
            </p>
          </AppleCard>
        </motion.div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {data.map((p: ProjectItem, i: number) => (
            <motion.div
              key={p.project}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.3, delay: i * 0.05, ease: [0.25, 0.1, 0.25, 1] }}
            >
              <AppleCard className="p-5 flex flex-col gap-3 group">
              {/* 卡片头部 */}
              <div className="flex items-center gap-3 relative">
                <div
                  className="size-10 rounded-lg flex items-center justify-center cursor-pointer"
                  style={{ background: "var(--brand-accent)14" }}
                  role="button"
                  tabIndex={0}
                  aria-label={`${t("nav.projects")}: ${p.project}`}
                  onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); navigate(`/projects/${encodeURIComponent(p.project)}`); } }}
                  onClick={() => navigate(`/projects/${encodeURIComponent(p.project)}`)}
                >
                  <FolderKanban className="size-5" style={{ color: "var(--brand-accent)" }} />
                </div>
                <div
                  className="min-w-0 flex-1 cursor-pointer"
                  role="button"
                  tabIndex={0}
                  onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); navigate(`/projects/${encodeURIComponent(p.project)}`); } }}
                  onClick={() => navigate(`/projects/${encodeURIComponent(p.project)}`)}
                >
                  <span className="text-body font-semibold block truncate" style={{ color: "var(--text-primary)" }}>
                    {p.project}
                  </span>
                  <span className="text-caption font-mono truncate block" style={{ color: "var(--text-tertiary)" }}>
                    {p.path || "-"}
                  </span>
                </div>
                {/* hover 操作按钮 */}
                <div className="flex gap-1 opacity-50 group-hover:opacity-100 transition-opacity shrink-0">
                  <button
                    className="size-7 rounded-md flex items-center justify-center hover:bg-[var(--secondary)] transition-colors"
                    title={t("common.edit")}
                    onClick={(e) => { e.stopPropagation(); setEditing(p); setDialogOpen(true); }}
                  >
                    <Pencil className="size-3.5" style={{ color: "var(--text-tertiary)" }} />
                  </button>
                  <button
                    className="size-7 rounded-md flex items-center justify-center transition-colors hover:bg-[var(--color-danger)]/10"
                    title={t("common.delete")}
                    onClick={(e) => { e.stopPropagation(); setDeleting(p); }}
                  >
                    <Trash2 className="size-3.5" style={{ color: "var(--color-danger)" }} />
                  </button>
                </div>
              </div>

              {/* 统计信息 */}
              <div className="grid grid-cols-2 gap-3 pt-2 relative" style={{ borderTop: "1px solid var(--border-color)" }}>
                <MiniStat
                  icon={<MessageSquare className="size-3.5" />}
                  label={t("projects.stats.sessionCount")}
                  value={formatNumber(p.sessions)}
                />
                <MiniStat
                  icon={<DollarSign className="size-3.5" />}
                  label={t("projects.stats.totalCost")}
                  value={formatCurrency(p.total_cost)}
                />
                <MiniStat
                  icon={<PiggyBank className="size-3.5" />}
                  label={t("projects.stats.savedAmount")}
                  value={formatCurrency(p.cost_saved)}
                  accent
                />
              </div>
              </AppleCard>
            </motion.div>
          ))}
        </div>
      )}

      {/* 创建/编辑 对话框 */}
      <ProjectDialog
        open={dialogOpen}
        onClose={() => { setDialogOpen(false); setEditing(undefined); }}
        onSave={handleSave}
        initial={editing}
        saving={saving}
      />

      {/* 删除确认 */}
      <ConfirmDialog
        open={!!deleting}
        title={t("projects.deleteTitle")}
        message={t("projects.deleteConfirm", { name: deleting?.project ?? "" })}
        onConfirm={handleDelete}
        onCancel={() => setDeleting(null)}
        loading={deletingProject}
      />
    </motion.div>
  );
}
