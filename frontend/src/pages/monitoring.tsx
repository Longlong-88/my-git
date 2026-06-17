import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { monitoringApi } from "@/services/api";
import { PageHeader } from "@/components/page-header";
import { PageMeta } from "@/components/page-meta";
import { GlassCard } from "@/components/ui/glass-card";
import { GlassSkeleton } from "@/components/ui/glass-skeleton";
import { StatusDisplay } from "@/components/status-display";
import { cn } from "@/lib/utils";
import { Database, BarChart3, Bug, Activity, CheckCircle2, XCircle, MinusCircle } from "lucide-react";
import type { MonitoringStatusResponse } from "@/types/api";

interface ServiceCardProps {
  name: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  status?: { status: string; enabled?: boolean };
}

function ServiceCard({ name, label, icon: Icon, status }: ServiceCardProps) {
  const { t } = useTranslation();
  const isOnline = status?.status === "healthy" || status?.status === "connected" || status?.status === "ok";
  const isEnabled = status?.enabled !== false;

  return (
    <GlassCard className="p-6 flex flex-col items-center text-center gap-4">
      <div className="size-14 rounded-2xl bg-white/10 flex items-center justify-center">
        <Icon className="size-7 text-[var(--brand-accent)]" />
      </div>
      <div>
        <h3 className="text-lg font-semibold">{label}</h3>
        <p className="text-xs text-muted-foreground mt-0.5">{name}</p>
      </div>
      <div className="flex items-center gap-2">
        <div
          className={cn(
            "size-3 rounded-full",
            isOnline && isEnabled ? "bg-[var(--color-success)]" : !isEnabled ? "bg-muted-foreground" : "bg-[var(--color-danger)]",
          )}
        />
        <span className="text-sm font-medium">
          {!isEnabled ? t("monitoring.statusLabels.disabled") : isOnline ? t("monitoring.statusLabels.running") : t("monitoring.statusLabels.error")}
        </span>
      </div>
      {status && (
        <div className="text-xs text-muted-foreground space-y-0.5 w-full">
          <div className="flex justify-between">
            <span>{t("monitoring.status")}</span>
            <code className="font-mono">{status.status}</code>
          </div>
          <div className="flex justify-between">
            <span>{t("monitoring.enabled")}</span>
            <span>{isEnabled ? t("common.yes") : t("common.no")}</span>
          </div>
        </div>
      )}
    </GlassCard>
  );
}

export default function MonitoringPage() {
  const { t } = useTranslation();

  const status = useQuery({
    queryKey: ["monitoringStatus"],
    queryFn: () => monitoringApi.status(),
  });

  const s = status.data as MonitoringStatusResponse | undefined;

  return (
    <div className="space-y-6">
      <PageMeta titleKey="pageTitle.monitoring" />
      <PageHeader title={t("nav.monitoring")} />

      {status.isLoading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <GlassSkeleton key={i} variant="card" />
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
          <ServiceCard
            name="SQLite"
            label={t("monitoring.services.database")}
            icon={Database}
            status={s?.database}
          />
          <ServiceCard
            name="Prometheus"
            label={t("monitoring.services.metrics")}
            icon={BarChart3}
            status={s?.prometheus}
          />
          <ServiceCard
            name="Sentry"
            label={t("monitoring.services.errorTracking")}
            icon={Bug}
            status={s?.sentry}
          />
          <ServiceCard
            name="Grafana"
            label={t("monitoring.services.visualization")}
            icon={Activity}
            status={s?.grafana}
          />
        </div>
      )}

      {/* System Health Summary */}
      {s && (
        <GlassCard className="p-5">
          <h4 className="text-sm font-medium text-muted-foreground mb-4">{t("monitoring.systemHealth")}</h4>
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 text-center">
            {([
              ["database", t("monitoring.services.database")],
              ["prometheus", "Prometheus"],
              ["sentry", "Sentry"],
              ["grafana", "Grafana"],
            ] as const).map(([key, label]) => {
              const svc = s[key] as { status: string; enabled?: boolean } | undefined;
              const healthy = svc?.status === "healthy" || svc?.status === "connected" || svc?.status === "ok";
              const enabled = svc?.enabled !== false;
              return (
                <div key={key} className="flex flex-col items-center gap-1.5">
                  <span className="text-xs text-muted-foreground">{label}</span>
                  {!enabled ? (
                    <MinusCircle className="size-5 text-muted-foreground" />
                  ) : healthy ? (
                    <CheckCircle2 className="size-5 text-[var(--color-success)]" />
                  ) : (
                    <XCircle className="size-5 text-[var(--color-danger)]" />
                  )}
                  <span className="text-sm font-medium">
                    {!enabled ? t("monitoring.statusLabels.disabled") : healthy ? t("monitoring.statusLabels.healthy") : t("monitoring.statusLabels.error")}
                  </span>
                </div>
              );
            })}
          </div>
        </GlassCard>
      )}
    </div>
  );
}
