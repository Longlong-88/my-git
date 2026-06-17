import { useState, useCallback } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { settingsApi } from "@/services/api";
import { PageHeader } from "@/components/page-header";
import { PageMeta } from "@/components/page-meta";
import { GlassCard } from "@/components/ui/glass-card";
import { GlassButton } from "@/components/ui/glass-button";
import { GlassInput } from "@/components/ui/glass-input";
import { GlassModal } from "@/components/ui/glass-modal";
import { GlassTabs } from "@/components/ui/glass-tabs";
import { GlassSkeleton } from "@/components/ui/glass-skeleton";
import { StatusDisplay } from "@/components/status-display";
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from "@/components/ui/table";
import SectionNav from "@/components/settings/SectionNav";
import SectionEditor from "@/components/settings/SectionEditor";
import type { SectionMeta } from "@/components/settings/SectionEditor";
import type { SettingsHistoryItem } from "@/types/api";
import { notify } from "@/lib/toast";
import {
  Save, RefreshCw, Loader2, History, RotateCcw,
} from "lucide-react";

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
    onSuccess: () => { queryClient.invalidateQueries({ queryKey: ["settings"] }); notify.success("配置已重新加载"); },
    onError: (err) => notify.error(err instanceof Error ? err.message : "重新加载失败"),
  });

  const saveVersionMutation = useMutation({
    mutationFn: () => settingsApi.saveVersion(saveComment, saveCreator),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["settingsHistory"] });
      notify.success("版本已保存");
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
      notify.success("回滚成功");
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
    <div className="space-y-6">
      <PageMeta titleKey="pageTitle.settings" />
      <PageHeader
        title={t("nav.settings")}
        actions={
          <div className="flex items-center gap-2">
            <GlassButton glassVariant="outlined" size="sm" onClick={() => setHistoryOpen(true)}>
              <History className="size-3.5 mr-1" />{t("settings.versionHistory")}
            </GlassButton>
            <GlassButton glassVariant="outlined" size="sm" onClick={() => setSaveOpen(true)}>
              <Save className="size-3.5 mr-1" />{t("settings.saveVersion")}
            </GlassButton>
            <GlassButton
              glassVariant="outlined" size="sm"
              onClick={() => reloadMutation.mutate()}
              disabled={reloadMutation.isPending}
            >
              {reloadMutation.isPending ? (
                <Loader2 className="size-3.5 mr-1 animate-spin" />
              ) : (
                <RefreshCw className="size-3.5 mr-1" />
              )}
              {t("settings.reloadConfig")}
            </GlassButton>
          </div>
        }
      />

      {/* Config metadata bar */}
      {config.isLoading ? (
        <GlassSkeleton variant="text" lines={3} />
      ) : config.error ? (
        <StatusDisplay
          variant="error"
          title={t("common.networkError")}
          description={config.error.message}
          onAction={() => config.refetch()}
        />
      ) : cfg ? (
        <>
          <GlassCard className="p-3 flex flex-wrap items-center gap-4 text-sm">
            <span><span className="text-muted-foreground">{t("settings.env")}: </span><strong className="font-mono">{cfg.env}</strong></span>
            <span><span className="text-muted-foreground">{t("settings.hash")}: </span><code className="text-xs bg-muted/50 px-1.5 py-0.5 rounded">{cfg.config_hash?.slice(0, 16)}...</code></span>
            <span><span className="text-muted-foreground">{t("settings.loadedAt")}: </span><strong>{cfg.loaded_at ? new Date(cfg.loaded_at).toLocaleString() : "-"}</strong></span>
            <span className="ml-auto text-xs text-muted-foreground">{t("settings.sectionCount", { count: Object.keys(cfg.config ?? {}).length })}</span>
          </GlassCard>

          <GlassTabs
            value={activeTab}
            onValueChange={setActiveTab}
            tabs={[
              {
                value: "editor",
                label: t("settings.configEdit"),
                content: (
                  <div className="flex gap-4 h-[calc(100vh-20rem)] min-h-[420px]">
                    {/* Left: Section navigation */}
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

                    {/* Right: Section editor */}
                    <div className="flex-1 min-w-0">
                      <SectionEditor
                        key={activeSection}
                        section={sections.find((s) => s.key === activeSection)!}
                        originalData={cfgSections[activeSection]}
                        onDirtyChange={(dirty) => handleDirtyChange(activeSection, dirty)}
                      />
                    </div>
                  </div>
                ),
              },
              {
                value: "history",
                label: t("settings.versionHistory"),
                content: (
                  <div className="max-h-[calc(100vh-20rem)] min-h-[420px] overflow-y-auto">
                    {history.isLoading ? (
                      <GlassSkeleton variant="text" lines={5} />
                    ) : history.error ? (
                      <StatusDisplay variant="error" description={history.error.message} />
                    ) : !history.data?.versions?.length ? (
                      <StatusDisplay variant="empty" title={t("settings.noVersions")} />
                    ) : (
                      <GlassCard className="overflow-hidden">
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
                                  <GlassButton
                                    glassVariant="outlined" size="sm"
                                    onClick={() => {
                                      if (confirm(t("settings.rollbackConfirm", { id: v.id }))) {
                                        rollbackMutation.mutate(v.id);
                                      }
                                    }}
                                    disabled={rollbackMutation.isPending}
                                  >
                                    <RotateCcw className="size-3" />
                                  </GlassButton>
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
        </>
      ) : null}

      {/* Save Version Modal */}
      <GlassModal
        open={saveOpen} onOpenChange={setSaveOpen}
        title={t("settings.saveVersionTitle")}
        footer={
          <div className="flex items-center gap-2">
            <GlassButton glassVariant="outlined" size="sm" onClick={() => setSaveOpen(false)}>
              {t("common.cancel")}
            </GlassButton>
            <GlassButton
              glassVariant="filled" size="sm"
              disabled={saveVersionMutation.isPending || !saveComment.trim()}
              onClick={() => saveVersionMutation.mutate()}
            >
              {saveVersionMutation.isPending ? <Loader2 className="size-4 mr-1 animate-spin" /> : null}
              {t("common.save")}
            </GlassButton>
          </div>
        }
      >
        <div className="space-y-4">
          <div className="flex flex-col gap-1.5">
            <label className="text-sm font-medium">{t("settings.form.comment")}</label>
            <GlassInput
              value={saveComment}
              onChange={(e) => setSaveComment(e.target.value)}
              placeholder={t("settings.form.commentPlaceholder")}
            />
          </div>
          <div className="flex flex-col gap-1.5">
            <label className="text-sm font-medium">{t("settings.form.creator")}</label>
            <GlassInput
              value={saveCreator}
              onChange={(e) => setSaveCreator(e.target.value)}
              placeholder={t("settings.form.creatorPlaceholder")}
            />
          </div>
        </div>
      </GlassModal>
    </div>
  );
}
