import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { motion } from "framer-motion";
import { monitoringApi } from "@/services/api";
import { PageMeta } from "@/components/page-meta";
import { AppleCard } from "@/components/ui/apple-card";
import { AppleSkeleton } from "@/components/ui/apple-skeleton";
import { StatusDisplay } from "@/components/status-display";
import { cn } from "@/lib/utils";
import {
  Database, BarChart3, Bug, Activity, CheckCircle2, XCircle, MinusCircle,
} from "lucide-react";
import type { MonitoringStatusResponse } from "@/types/api";

// ── 服务状态卡片 ────────────────────────────────────────────────────────────────

interface ServiceCardProps {
  name: string;
  label: string;
  icon: React.ElementType;
  status?: { status: string; enabled?: boolean };
  delay?: number;
}

function ServiceCard({ name, label, icon: Icon, status, delay = 0 }: ServiceCardProps) {
  const { t } = useTranslation();
  const isOnline = status?.status === "healthy" || status?.status === "connected" || status?.status === "ok";
  const isEnabled = status?.enabled !== false;

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3, delay, ease: [0.25, 0.1, 0.25, 1] }}
    >
      <AppleCard className="p-6 flex flex-col items-center text-center gap-4">

      <div className="size-14 rounded-2xl flex items-center justify-center" style={{ background: "var(--brand-accent)14" }}>
        <Icon className="size-10" style={{ color: "var(--brand-accent)" }} />
      </div>

      <div className="relative z-10">
        <h3 className="text-title2" style={{ color: "var(--text-primary)" }}>{label}</h3>
        <p className="text-caption mt-0.5" style={{ color: "var(--text-tertiary)" }}>{name}</p>
      </div>

      <div className="flex items-center gap-2 relative z-10">
        <div
          className={cn(
            "size-3 rounded-full",
            isOnline && isEnabled
              ? "bg-[var(--color-success)]"
              : !isEnabled
                ? "bg-[var(--text-tertiary)]"
                : "bg-[var(--color-danger)]",
          )}
        />
        <span className="text-body font-medium" style={{ color: "var(--text-primary)" }}>
          {!isEnabled ? t("monitoring.statusLabels.disabled") : isOnline ? t("monitoring.statusLabels.running") : t("monitoring.statusLabels.error")}
        </span>
      </div>

      {status && (
        <div className="text-caption space-y-0.5 w-full relative z-10" style={{ color: "var(--text-tertiary)" }}>
          <div className="flex justify-between">
            <span>{t("monitoring.status")}</span>
            <code className="font-mono" style={{ color: "var(--text-secondary)" }}>{status.status}</code>
          </div>
          <div className="flex justify-between">
            <span>{t("monitoring.enabled")}</span>
            <span style={{ color: "var(--text-secondary)" }}>{isEnabled ? t("common.yes") : t("common.no")}</span>
          </div>
        </div>
      )}
      </AppleCard>
    </motion.div>
  );
}

// ── 监控页面 ────────────────────────────────────────────────────────────────────

const SERVICES = [
  { key: "database", labelKey: "monitoring.services.database", icon: Database },
  { key: "prometheus", labelKey: "monitoring.services.metrics", icon: BarChart3 },
  { key: "sentry", labelKey: "monitoring.services.errorTracking", icon: Bug },
  { key: "grafana", labelKey: "monitoring.services.visualization", icon: Activity },
] as const;

export default function MonitoringPage() {
  const { t } = useTranslation();

  const status = useQuery({
    queryKey: ["monitoringStatus"],
    queryFn: () => monitoringApi.status(),
  });

  const s = status.data as MonitoringStatusResponse | undefined;

  return (
    <motion.div
      className="space-y-6"
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.2, ease: [0.25, 0.1, 0.25, 1] }}
    >
      <PageMeta titleKey="pageTitle.monitoring" />

      {/* ── 页面标题 ── */}
      <div>
        <h1 className="text-display" style={{ color: "var(--text-primary)" }}>
          {t("nav.monitoring")}
        </h1>
        <p className="text-body mt-1" style={{ color: "var(--text-tertiary)" }}>
          {t("monitoring.systemHealth")} — 4 项服务状态监控
        </p>
      </div>

      {/* ── 服务状态卡片网格 ── */}
      {status.isLoading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <AppleSkeleton key={i} variant="card" />
          ))}
        </div>
      ) : status.error ? (
        <StatusDisplay
          variant="error"
          title={t("common.networkError")}
          description={status.error.message}
          onAction={() => status.refetch()}
        />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          {SERVICES.map(({ key, labelKey, icon }, i) => (
            <ServiceCard
              key={key}
              name={key.charAt(0).toUpperCase() + key.slice(1)}
              label={t(labelKey)}
              icon={icon}
              status={s?.[key] as { status: string; enabled?: boolean } | undefined}
              delay={i * 0.06}
            />
          ))}
        </div>
      )}

      {/* ── 系统健康总览 ── */}
      {s && (
        <motion.div
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.3, delay: 0.2, ease: [0.25, 0.1, 0.25, 1] }}
        >
          <AppleCard className="p-5">
            <h4 className="text-title2 mb-4" style={{ color: "var(--text-primary)" }}>
              {t("monitoring.systemHealth")}
            </h4>
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 text-center">
              {SERVICES.map(({ key, labelKey }) => {
                const svc = s[key] as { status: string; enabled?: boolean } | undefined;
                const healthy = svc?.status === "healthy" || svc?.status === "connected" || svc?.status === "ok";
                const enabled = svc?.enabled !== false;
                return (
                  <div key={key} className="flex flex-col items-center gap-1.5">
                    <span className="text-caption" style={{ color: "var(--text-secondary)" }}>
                      {t(labelKey)}
                    </span>
                    {!enabled ? (
                      <MinusCircle className="size-5" style={{ color: "var(--text-tertiary)" }} />
                    ) : healthy ? (
                      <CheckCircle2 className="size-5" style={{ color: "var(--color-success)" }} />
                    ) : (
                      <XCircle className="size-5" style={{ color: "var(--color-danger)" }} />
                    )}
                    <span className="text-body font-medium" style={{ color: "var(--text-primary)" }}>
                      {!enabled ? t("monitoring.statusLabels.disabled") : healthy ? t("monitoring.statusLabels.healthy") : t("monitoring.statusLabels.error")}
                    </span>
                  </div>
                );
              })}
            </div>
          </AppleCard>
        </motion.div>
      )}
    </motion.div>
  );
}
