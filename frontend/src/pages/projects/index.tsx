import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { projectsApi } from "@/services/api";
import { PageHeader } from "@/components/page-header";
import { PageMeta } from "@/components/page-meta";
import { GlassCard } from "@/components/ui/glass-card";
import { GlassButton } from "@/components/ui/glass-button";
import { GlassInput } from "@/components/ui/glass-input";
import { GlassSkeleton } from "@/components/ui/glass-skeleton";
import { StatusDisplay } from "@/components/status-display";
import { formatCurrency, formatNumber } from "@/lib/format";
import { cn } from "@/lib/utils";
import { notify } from "@/lib/toast";
import {
  FolderKanban,
  MessageSquare,
  DollarSign,
  PiggyBank,
  Plus,
  Pencil,
  Trash2,
  X,
} from "lucide-react";
import type { ProjectItem } from "@/types/api";

/* ── 内联对话框（避免额外组件文件） ─────────────────────────────── */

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
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm">
      <div className="glass-surface-2 rounded-xl p-6 w-full max-w-md mx-4 shadow-2xl">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-lg font-semibold">
            {isNew ? t("projects.createProject") : t("projects.editProject")}
          </h2>
          <button onClick={onClose} className="text-muted-foreground hover:text-foreground">
            <X className="size-5" />
          </button>
        </div>
        <form onSubmit={handleSubmit} className="flex flex-col gap-4">
          <label className="flex flex-col gap-1">
            <span className="text-xs text-muted-foreground">{t("projects.form.name")} *</span>
            <GlassInput
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder={t("projects.placeholders.name")}
              required
              autoFocus
            />
          </label>
          <label className="flex flex-col gap-1">
            <span className="text-xs text-muted-foreground">{t("projects.form.path")}</span>
            <GlassInput
              value={path}
              onChange={(e) => setPath(e.target.value)}
              placeholder={t("projects.placeholders.path")}
            />
          </label>
          <div className="flex justify-end gap-3 pt-2">
            <GlassButton type="button" glassVariant="outlined" onClick={onClose}>
              {t("common.cancel")}
            </GlassButton>
            <GlassButton type="submit" disabled={saving || !name.trim()}>
              {saving ? t("common.saving") : isNew ? t("common.create") : t("common.save")}
            </GlassButton>
          </div>
        </form>
      </div>
    </div>
  );
}

/* ── MiniStat ────────────────────────────────────────────────────── */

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
      <span className="text-muted-foreground shrink-0">{icon}</span>
      <div className="min-w-0">
        <span className="text-xs text-muted-foreground block">{label}</span>
        <span className={cn("text-sm font-medium", accent && "text-[var(--color-success)]")}>
          {value}
        </span>
      </div>
    </div>
  );
}

/* ── 确认删除对话框 ──────────────────────────────────────────────── */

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
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm">
      <div className="glass-surface-2 rounded-xl p-6 w-full max-w-sm mx-4 shadow-2xl">
        <h2 className="text-lg font-semibold mb-2">{title}</h2>
        <p className="text-sm text-muted-foreground mb-5">{message}</p>
        <div className="flex justify-end gap-3">
          <GlassButton glassVariant="outlined" onClick={onCancel}>
            {t("common.cancel")}
          </GlassButton>
          <GlassButton
            onClick={onConfirm}
            disabled={loading}
            className="!bg-[var(--color-danger)] !text-white hover:!bg-red-600"
          >
            {loading ? t("common.deleting") : t("common.delete")}
          </GlassButton>
        </div>
      </div>
    </div>
  );
}

/* ── 主页 ────────────────────────────────────────────────────────── */

export default function ProjectsPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ["projects"],
    queryFn: () => projectsApi.list(),
    staleTime: 30_000,
  });

  // 对话框状态
  const [dialogOpen, setDialogOpen] = useState(false);
  const [editing, setEditing] = useState<ProjectItem | undefined>(undefined);
  const [deleting, setDeleting] = useState<ProjectItem | null>(null);

  /* ── Mutations ───────────────────────────────────────────────── */

  const createMutation = useMutation({
    mutationFn: (body: { project: string; path: string }) => projectsApi.create(body),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["projects"] });
      notify.success("项目已创建");
      setDialogOpen(false);
    },
    onError: (err) => notify.error(err instanceof Error ? err.message : "创建项目失败"),
  });

  const updateMutation = useMutation({
    mutationFn: ({ name, body }: { name: string; body: { project?: string; path?: string } }) =>
      projectsApi.update(name, body),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["projects"] });
      notify.success("项目已更新");
      setDialogOpen(false);
      setEditing(undefined);
    },
    onError: (err) => notify.error(err instanceof Error ? err.message : "更新项目失败"),
  });

  const deleteMutation = useMutation({
    mutationFn: (name: string) => projectsApi.delete(name),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["projects"] });
      notify.success("项目已删除");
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
    if (deleting) {
      deleteMutation.mutate(deleting.project);
    }
  };

  return (
    <div className="space-y-6">
      <PageMeta titleKey="pageTitle.projects" />
      <div className="flex items-center justify-between flex-wrap gap-3">
        <PageHeader
          title={t("nav.projects")}
          description={
            data?.length != null ? t("common.count", { count: data.length }) : undefined
          }
        />
        <GlassButton
          onClick={() => {
            setEditing(undefined);
            setDialogOpen(true);
          }}
          className="shrink-0"
        >
          <Plus className="size-4 mr-1.5" />
          {t("projects.createProject")}
        </GlassButton>
      </div>

      {/* 错误 / 加载 / 空状态 */}
      {isLoading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {Array.from({ length: 6 }).map((_, i) => (
            <GlassSkeleton key={i} variant="card" />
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
        <StatusDisplay
          variant="empty"
          title={t("projects.noProjects")}
          description={t("projects.noProjectsDesc")}
        />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {data.map((p: ProjectItem) => (
            <GlassCard
              key={p.project}
              className="p-5 flex flex-col gap-3 group"
              hover="lift"
            >
              {/* 卡片头部：图标 + 名称 + 操作按钮 */}
              <div className="flex items-center gap-3">
                <div
                  className="size-10 rounded-lg bg-[var(--brand-accent)]/10 flex items-center justify-center cursor-pointer"
                  onClick={() => navigate(`/projects/${encodeURIComponent(p.project)}`)}
                >
                  <FolderKanban className="size-5 text-[var(--brand-accent)]" />
                </div>
                <div className="min-w-0 flex-1 cursor-pointer" onClick={() => navigate(`/projects/${encodeURIComponent(p.project)}`)}>
                  <span className="text-sm font-medium block truncate">{p.project}</span>
                  <span className="text-xs text-muted-foreground truncate block">
                    {p.path || "-"}
                  </span>
                </div>
                {/* 操作按钮 — hover 时显示 */}
                <div className="flex gap-1 opacity-0 group-hover:opacity-100 transition-opacity shrink-0">
                  <button
                    className="size-7 rounded-md flex items-center justify-center hover:bg-[var(--glass-border)] transition-colors"
                    title={t("common.edit")}
                    onClick={(e) => {
                      e.stopPropagation();
                      setEditing(p);
                      setDialogOpen(true);
                    }}
                  >
                    <Pencil className="size-3.5 text-muted-foreground" />
                  </button>
                  <button
                    className="size-7 rounded-md flex items-center justify-center hover:bg-red-500/10 transition-colors"
                    title={t("common.delete")}
                    onClick={(e) => {
                      e.stopPropagation();
                      setDeleting(p);
                    }}
                  >
                    <Trash2 className="size-3.5 text-[var(--color-danger)]" />
                  </button>
                </div>
              </div>

              {/* 统计信息 */}
              <div className="grid grid-cols-2 gap-3 pt-2 border-t border-[var(--glass-border)]">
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
            </GlassCard>
          ))}
        </div>
      )}

      {/* 创建/编辑 对话框 */}
      <ProjectDialog
        open={dialogOpen}
        onClose={() => {
          setDialogOpen(false);
          setEditing(undefined);
        }}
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
    </div>
  );
}
