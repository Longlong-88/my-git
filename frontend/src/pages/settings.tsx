import { useState, useCallback } from "react";
import { useNavigate } from "react-router-dom";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { motion } from "framer-motion";
import { settingsApi } from "@/services/api";
import { PageMeta } from "@/components/page-meta";
import { AppleSkeleton } from "@/components/ui/apple-skeleton";
import { AppleCard } from "@/components/ui/apple-card";
import { AppleButton } from "@/components/ui/apple-button";
import { StatusDisplay } from "@/components/status-display";
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from "@/components/ui/table";
import SectionNav from "@/components/settings/SectionNav";
import SectionEditor from "@/components/settings/SectionEditor";
import type { SectionMeta } from "@/components/settings/SectionEditor";
import type { SettingsHistoryItem } from "@/types/api";
import { notify } from "@/lib/toast";
import { cn } from "@/lib/utils";
import {
  Save, RefreshCw, Loader2, History, RotateCcw, X,
  Plug, ExternalLink,
} from "lucide-react";

// ── 接入配置 Tab ────────────────────────────────────────────────────────────

function IntegrationTab() {
  const { t } = useTranslation();
  const navigate = useNavigate();

  return (
    <div className="max-h-[calc(100vh-18rem)] min-h-[420px] overflow-y-auto space-y-6">
      {/* DSN 接入卡片 */}
      <AppleCard className="p-6">
        <div className="flex items-center gap-3 mb-4">
          <div className="size-10 rounded-xl flex items-center justify-center" style={{ background: "rgba(10,132,255,0.12)" }}>
            <Plug className="size-5" style={{ color: "var(--accent-blue)" }} strokeWidth={1.5} />
          </div>
          <div>
            <h2 className="text-[17px] font-semibold" style={{ color: "var(--text-primary)" }}>{t("settings.integration.title", "数据接入配置")}</h2>
            <p className="text-[13px]" style={{ color: "var(--text-tertiary)" }}>{t("settings.integration.desc", "通过 DSN 或 API Key 将 AI 调用数据上报到平台")}</p>
          </div>
          <AppleButton size="sm" className="ml-auto" onClick={() => navigate("/onboarding")}>
            <ExternalLink className="size-3.5 mr-1" />
            {t("settings.integration.startWizard", "接入向导")}
          </AppleButton>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {/* SDK 方式 */}
          <div className="p-4 rounded-xl" style={{ border: "1px solid var(--border-color)", background: "var(--secondary)" }}>
            <h3 className="text-[15px] font-semibold mb-2" style={{ color: "var(--text-primary)" }}>
              {t("settings.integration.sdkTitle", "Python SDK")}
            </h3>
            <p className="text-[13px] mb-3" style={{ color: "var(--text-tertiary)" }}>
              {t("settings.integration.sdkDesc", "使用轻量 Python SDK 快速接入，支持 Claude Code / LangChain 等框架。")}
            </p>
            <pre className="p-3 rounded-lg text-[12px] overflow-x-auto" style={{ background: "#1C1C1E", color: "#e0e0e0" }}>
              <code>{`from cost_control import CostControl

cc = CostControl(dsn="cc://<key>@host:8000/project")
cc.track_session(session_id="...", model="...",
                 input_tokens=..., output_tokens=...,
                 cost_total=...)
cc.health_check()  # 验证连接`}</code>
            </pre>
          </div>

          {/* cURL 方式 */}
          <div className="p-4 rounded-xl" style={{ border: "1px solid var(--border-color)", background: "var(--secondary)" }}>
            <h3 className="text-[15px] font-semibold mb-2" style={{ color: "var(--text-primary)" }}>
              {t("settings.integration.curlTitle", "REST API")}
            </h3>
            <p className="text-[13px] mb-3" style={{ color: "var(--text-tertiary)" }}>
              {t("settings.integration.curlDesc", "直接通过 HTTP API 上报数据，适合任何语言和框架。")}
            </p>
            <pre className="p-3 rounded-lg text-[12px] overflow-x-auto" style={{ background: "#1C1C1E", color: "#e0e0e0" }}>
              <code>{`POST /api/v1/ingest/session
Authorization: Bearer cc_pk_<your-key>
Content-Type: application/json

{ "session_id": "...", "model": "...",
  "input_tokens": ..., "output_tokens": ...,
  "cost_total": ... }`}</code>
            </pre>
          </div>
        </div>

        <div className="mt-4 flex items-center gap-4 p-3 rounded-lg text-[13px]" style={{ background: "rgba(10,132,255,0.06)", color: "var(--text-secondary)" }}>
          <div className="size-8 rounded-lg flex items-center justify-center shrink-0" style={{ background: "rgba(10,132,255,0.12)" }}>
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" style={{ color: "var(--accent-blue)" }}>
              <circle cx="12" cy="12" r="10" />
              <path d="M12 16v-4M12 8h.01" />
            </svg>
          </div>
          <span>
            {t("settings.integration.hint", "DSN 和 API Key 在创建项目时自动生成。前往「接入向导」完成首次设置，或在项目设置中管理 API Key。")}
          </span>
        </div>
      </AppleCard>
    </div>
  );
}

export default function SettingsPage() {
  const { t } = useTranslation();

  const sections: SectionMeta[] = [
    { key: "database", label: t("settings.sections.database"), description: t("settings.sectionDescs.database") },
    { key: "cache", label: t("settings.sections.cache"), description: t("settings.sectionDescs.cache") },
    { key: "api", label: t("settings.sections.api"), description: t("settings.sectionDescs.api") },
    { key: "dashboard", label: t("settings.sections.dashboard"), description: t("settings.sectionDescs.dashboard") },
    { key: "ollama", label: t("settings.sections.ollama"), description: t("settings.sectionDescs.ollama") },
    { key: "deepseek_api", label: t("settings.sections.deepseek_api"), description: t("settings.sectionDescs.deepseek_api") },
    { key: "model_router", label: t("settings.sections.model_router"), description: t("settings.sectionDescs.model_router") },
    { key: "optimization", label: t("settings.sections.optimization"), description: t("settings.sectionDescs.optimization") },
    { key: "advanced_analytics", label: t("settings.sections.advanced_analytics"), description: t("settings.sectionDescs.advanced_analytics") },
    { key: "rca", label: t("settings.sections.rca"), description: t("settings.sectionDescs.rca") },
    { key: "agent", label: t("settings.sections.agent"), description: t("settings.sectionDescs.agent") },
    { key: "hooks", label: t("settings.sections.hooks"), description: t("settings.sectionDescs.hooks") },
    { key: "budgets", label: t("settings.sections.budgets"), description: t("settings.sectionDescs.budgets") },
    { key: "notifications", label: t("settings.sections.notifications"), description: t("settings.sectionDescs.notifications") },
    { key: "scheduled_reports", label: t("settings.sections.scheduled_reports"), description: t("settings.sectionDescs.scheduled_reports") },
    { key: "logging", label: t("settings.sections.logging"), description: t("settings.sectionDescs.logging") },
    { key: "monitoring", label: t("settings.sections.monitoring"), description: t("settings.sectionDescs.monitoring") },
    { key: "auth", label: t("settings.sections.auth"), description: t("settings.sectionDescs.auth") },
    { key: "organizations", label: t("settings.sections.organizations"), description: t("settings.sectionDescs.organizations") },
  ];
  const queryClient = useQueryClient();

  const [activeSection, setActiveSection] = useState("database");
  const [dirtySections, setDirtySections] = useState<Set<string>>(new Set());
  const [historyOpen, setHistoryOpen] = useState(false);
  const [saveOpen, setSaveOpen] = useState(false);
  const [saveComment, setSaveComment] = useState("");
  const [saveCreator, setSaveCreator] = useState("admin");
  const [activeTab, setActiveTab] = useState("editor");

  const config = useQuery({
    queryKey: ["settings"],
    queryFn: () => settingsApi.get(),
  });

  const history = useQuery({
    queryKey: ["settingsHistory"],
    queryFn: () => settingsApi.history(50),
    enabled: historyOpen,
  });

  const reloadMutation = useMutation({
    mutationFn: () => settingsApi.reload(),
    onSuccess: () => { queryClient.invalidateQueries({ queryKey: ["settings"] }); notify.success(t("settings.notify.reloaded")); },
    onError: (err) => notify.error(err instanceof Error ? err.message : "重新加载失败"),
  });

  const saveVersionMutation = useMutation({
    mutationFn: () => settingsApi.saveVersion(saveComment, saveCreator),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["settingsHistory"] });
      notify.success(t("settings.notify.versionSaved"));
      setSaveOpen(false);
      setSaveComment("");
    },
    onError: (err) => notify.error(err instanceof Error ? err.message : "保存版本失败"),
  });

  const rollbackMutation = useMutation({
    mutationFn: (versionId: number) => settingsApi.rollback(versionId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["settings"] });
      queryClient.invalidateQueries({ queryKey: ["settingsHistory"] });
      notify.success(t("settings.notify.rollbackSuccess"));
    },
    onError: (err) => notify.error(err instanceof Error ? err.message : "回滚失败"),
  });

  const handleDirtyChange = useCallback((sectionKey: string, dirty: boolean) => {
    setDirtySections((prev) => {
      const next = new Set(prev);
      if (dirty) next.add(sectionKey);
      else next.delete(sectionKey);
      return next;
    });
  }, []);

  const cfg = config.data;
  const cfgSections = (cfg?.config as Record<string, Record<string, unknown>>) ?? {};

  return (
    <motion.div
      className="space-y-6"
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.2, ease: [0.25, 0.1, 0.25, 1] }}
    >
      <PageMeta titleKey="pageTitle.settings" />

      {/* 页面标题 + 操作按钮 */}
      <div className="flex items-center justify-between flex-wrap gap-4">
        <div>
          <h1 className="text-display" style={{ color: "var(--text-primary)" }}>
            {t("nav.settings")}
          </h1>
          <p className="text-body mt-1" style={{ color: "var(--text-tertiary)" }}>
            {t("settings.description", "管理应用配置")}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => setHistoryOpen(true)}
            className="flex items-center gap-1.5 h-9 px-3.5 rounded-lg text-[13px] font-medium transition-colors"
            style={{
              color: "var(--text-secondary)",
              background: "var(--secondary)",
            }}
          >
            <History className="size-3.5" strokeWidth={1.75} />
            {t("settings.versionHistory")}
          </button>
          <button
            onClick={() => setSaveOpen(true)}
            className="flex items-center gap-1.5 h-9 px-3.5 rounded-lg text-[13px] font-medium transition-colors"
            style={{
              color: "var(--text-secondary)",
              background: "var(--secondary)",
            }}
          >
            <Save className="size-3.5" strokeWidth={1.75} />
            {t("settings.saveVersion")}
          </button>
          <button
            onClick={() => reloadMutation.mutate()}
            disabled={reloadMutation.isPending}
            className="flex items-center gap-1.5 h-9 px-3.5 rounded-lg text-[13px] font-medium transition-colors"
            style={{
              color: "var(--text-secondary)",
              background: "var(--secondary)",
            }}
          >
            {reloadMutation.isPending ? (
              <Loader2 className="size-3.5 animate-spin" />
            ) : (
              <RefreshCw className="size-3.5" strokeWidth={1.75} />
            )}
            {t("settings.reloadConfig")}
          </button>
        </div>
      </div>

      {/* Config metadata bar */}
      {config.isLoading ? (
        <AppleSkeleton variant="text" lines={3} />
      ) : config.error ? (
        <StatusDisplay
          variant="error"
          title={t("common.networkError")}
          description={config.error.message}
          onAction={() => config.refetch()}
        />
      ) : cfg ? (
        <>
          {/* 元数据条 */}
          <div className="border border-black/[0.05] dark:border-white/[0.06] rounded-2xl p-3 flex flex-wrap items-center gap-4 text-[13px]" style={{ background: "var(--bg-surface)" }}>
            <span>
              <span style={{ color: "var(--text-tertiary)" }}>{t("settings.env")}: </span>
              <strong className="font-mono" style={{ color: "var(--text-primary)" }}>{cfg.env}</strong>
            </span>
            <span>
              <span style={{ color: "var(--text-tertiary)" }}>{t("settings.hash")}: </span>
              <code className="text-xs px-1.5 py-0.5 rounded" style={{ background: "var(--secondary)", color: "var(--text-secondary)" }}>
                {cfg.config_hash?.slice(0, 16)}...
              </code>
            </span>
            <span>
              <span style={{ color: "var(--text-tertiary)" }}>{t("settings.loadedAt")}: </span>
              <strong style={{ color: "var(--text-primary)" }}>
                {cfg.loaded_at ? new Date(cfg.loaded_at).toLocaleString() : "-"}
              </strong>
            </span>
            <span className="ml-auto" style={{ color: "var(--text-tertiary)" }}>
              {t("settings.sectionCount", { count: Object.keys(cfg.config ?? {}).length })}
            </span>
          </div>

          {/* Tab：编辑器 / 接入配置 / 版本历史 */}
          <div className="border border-black/[0.05] dark:border-white/[0.06] rounded-2xl p-1.5 flex gap-1 w-fit rounded-xl" style={{ background: "var(--bg-surface)" }}>
            {(["editor", "integration", "history"] as const).map((tab) => (
              <button
                key={tab}
                onClick={() => setActiveTab(tab)}
                className={cn(
                  "relative px-4 py-2 text-[13px] font-medium rounded-[10px] transition-colors duration-200",
                  activeTab === tab
                    ? "text-[var(--text-primary)]"
                    : "text-[var(--text-tertiary)] hover:text-[var(--text-secondary)]",
                )}
              >
                {activeTab === tab && (
                  <motion.div
                    layoutId="settings-tab"
                    className="absolute inset-0 rounded-[10px]"
                    style={{ background: "var(--bg-elevated)" }}
                    transition={{ type: "spring", stiffness: 380, damping: 30 }}
                  />
                )}
                <span className="relative z-10">
                  {tab === "editor" ? t("settings.configEdit") : t("settings.versionHistory")}
                </span>
              </button>
            ))}
          </div>

          {/* 内容区 */}
          {activeTab === "editor" ? (
            <div className="flex gap-4 h-[calc(100vh-18rem)] min-h-[420px]">
              <SectionNav
                sections={sections}
                activeSection={activeSection}
                onSelect={(key) => {
                  if (dirtySections.has(activeSection)) {
                    if (!confirm(t("settings.dirtyConfirm"))) return;
                  }
                  setActiveSection(key);
                }}
                dirtySections={dirtySections}
                configSections={cfgSections}
              />
              <div className="flex-1 min-w-0">
                <SectionEditor
                  key={activeSection}
                  section={sections.find((s) => s.key === activeSection)!}
                  originalData={cfgSections[activeSection]}
                  onDirtyChange={(dirty) => handleDirtyChange(activeSection, dirty)}
                />
              </div>
            </div>
          ) : activeTab === "integration" ? (
            <IntegrationTab />
          ) : (
            <div className="max-h-[calc(100vh-18rem)] min-h-[420px] overflow-y-auto">
              {history.isLoading ? (
                <AppleSkeleton variant="text" lines={5} />
              ) : history.error ? (
                <StatusDisplay variant="error" description={history.error.message} />
              ) : !history.data?.versions?.length ? (
                <StatusDisplay variant="empty" title={t("settings.noVersions")} />
              ) : (
                <div className="border border-black/[0.05] dark:border-white/[0.06] rounded-2xl overflow-hidden overflow-x-auto" style={{ background: "var(--bg-surface)" }}>
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>{t("settings.versionTable.version")}</TableHead>
                        <TableHead>{t("settings.versionTable.hash")}</TableHead>
                        <TableHead>{t("settings.versionTable.creator")}</TableHead>
                        <TableHead>{t("settings.versionTable.comment")}</TableHead>
                        <TableHead>{t("settings.versionTable.time")}</TableHead>
                        <TableHead>{t("settings.versionTable.actions")}</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {history.data.versions.map((v: SettingsHistoryItem) => (
                        <TableRow key={v.id}>
                          <TableCell className="font-mono text-xs">#{v.id}</TableCell>
                          <TableCell className="font-mono text-xs">{v.config_hash?.slice(0, 12)}...</TableCell>
                          <TableCell>{v.created_by ?? "-"}</TableCell>
                          <TableCell className="max-w-48 truncate">{v.comment ?? "-"}</TableCell>
                          <TableCell className="text-xs">{v.created_at?.slice(0, 16)}</TableCell>
                          <TableCell>
                            <button
                              onClick={() => {
                                if (confirm(t("settings.rollbackConfirm", { id: v.id }))) {
                                  rollbackMutation.mutate(v.id);
                                }
                              }}
                              disabled={rollbackMutation.isPending}
                              className="size-8 flex items-center justify-center rounded-lg hover:bg-black/[0.04] dark:hover:bg-white/[0.06] transition-colors"
                              style={{ color: "var(--text-secondary)" }}
                            >
                              <RotateCcw className="size-3.5" strokeWidth={1.75} />
                            </button>
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </div>
              )}
            </div>
          )}
        </>
      ) : null}

      {/* Save Version Modal — 液态玻璃 */}
      {saveOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div
            className="absolute inset-0 bg-black/30"
            onClick={() => setSaveOpen(false)}
          />
          <motion.div
            initial={{ opacity: 0, scale: 0.95, y: 8 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.95, y: 8 }}
            className="relative p-6 w-full max-w-md space-y-4 rounded-2xl"
            style={{ background: "var(--bg-elevated)" }}
          >
            <div className="flex items-center justify-between">
              <h3 className="text-title1" style={{ color: "var(--text-primary)" }}>
                {t("settings.saveVersionTitle")}
              </h3>
              <button
                onClick={() => setSaveOpen(false)}
                className="size-8 flex items-center justify-center rounded-lg hover:bg-black/[0.04] dark:hover:bg-white/[0.06] transition-colors"
                style={{ color: "var(--text-tertiary)" }}
              >
                <X className="size-4" strokeWidth={1.75} />
              </button>
            </div>
            <div className="space-y-3">
              <div className="flex flex-col gap-1.5">
                <label className="text-caption font-medium" style={{ color: "var(--text-secondary)" }}>
                  {t("settings.form.comment")}
                </label>
                <input
                  value={saveComment}
                  onChange={(e) => setSaveComment(e.target.value)}
                  placeholder={t("settings.form.commentPlaceholder")}
                  className="apple-input"
                  style={{ borderRadius: 10, padding: "8px 12px", width: "100%" }}
                />
              </div>
              <div className="flex flex-col gap-1.5">
                <label className="text-caption font-medium" style={{ color: "var(--text-secondary)" }}>
                  {t("settings.form.creator")}
                </label>
                <input
                  value={saveCreator}
                  onChange={(e) => setSaveCreator(e.target.value)}
                  placeholder={t("settings.form.creatorPlaceholder")}
                  className="apple-input"
                  style={{ borderRadius: 10, padding: "8px 12px", width: "100%" }}
                />
              </div>
            </div>
            <div className="flex items-center justify-end gap-2 pt-2">
              <button
                onClick={() => setSaveOpen(false)}
                className="h-9 px-4 rounded-lg text-[13px] font-medium transition-colors"
                style={{ color: "var(--text-secondary)", background: "var(--secondary)" }}
              >
                {t("common.cancel")}
              </button>
              <button
                disabled={saveVersionMutation.isPending || !saveComment.trim()}
                onClick={() => saveVersionMutation.mutate()}
                className="h-9 px-4 rounded-lg text-[13px] font-medium text-white transition-colors disabled:opacity-50"
                style={{ background: "var(--brand-accent)" }}
              >
                {saveVersionMutation.isPending ? <Loader2 className="size-4 animate-spin inline" /> : null}
                {t("common.save")}
              </button>
            </div>
          </motion.div>
        </div>
      )}
    </motion.div>
  );
}
