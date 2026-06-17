import { useState } from "react";
import { useTranslation } from "react-i18next";
import { GlassInput } from "@/components/ui/glass-input";
import { GlassCard } from "@/components/ui/glass-card";
import { cn } from "@/lib/utils";
import type { SectionMeta } from "./SectionEditor";
import {
  Database, Cpu, Cloud, GitBranch, Zap, TrendingUp, LayoutDashboard,
  FileText, DollarSign, Bell, BarChart3, Server, DatabaseZap,
  Shield, Building2, CalendarClock, Bot, Search, Activity, Settings2,
  type LucideIcon,
} from "lucide-react";

interface Props {
  sections: SectionMeta[];
  activeSection: string;
  onSelect: (key: string) => void;
  dirtySections: Set<string>;
  configSections?: Record<string, Record<string, unknown>>;
}

const SECTION_ICONS: Record<string, LucideIcon> = {
  database: Database,
  cache: DatabaseZap,
  api: Server,
  dashboard: LayoutDashboard,
  ollama: Cpu,
  deepseek_api: Cloud,
  model_router: GitBranch,
  optimization: TrendingUp,
  advanced_analytics: BarChart3,
  rca: Search,
  agent: Bot,
  hooks: Zap,
  budgets: DollarSign,
  notifications: Bell,
  scheduled_reports: CalendarClock,
  logging: FileText,
  monitoring: Activity,
  auth: Shield,
  organizations: Building2,
};

export default function SectionNav({ sections, activeSection, onSelect, dirtySections, configSections }: Props) {
  const { t } = useTranslation();
  const [filter, setFilter] = useState("");

  const filtered = sections.filter((s) => {
    if (!filter.trim()) return true;
    const q = filter.toLowerCase();
    return s.label.includes(q) || s.key.includes(q) || (s.description?.toLowerCase().includes(q));
  });

  return (
    <GlassCard className="w-60 shrink-0 flex flex-col h-full">
      <div className="p-3 border-b border-[var(--glass-border)]">
        <GlassInput
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
          placeholder={t("settings.searchPlaceholder")}
          className="text-xs"
        />
      </div>
      <div className="flex-1 overflow-y-auto">
        {filtered.map((s) => {
          const isActive = s.key === activeSection;
          const isDirty = dirtySections.has(s.key);
          const Icon = SECTION_ICONS[s.key] ?? Settings2;
          const itemCount = configSections?.[s.key]
            ? Object.keys(configSections[s.key]).length
            : 0;

          return (
            <button
              key={s.key}
              onClick={() => onSelect(s.key)}
              className={cn(
                "w-full flex items-center gap-2.5 px-3 py-2 text-left text-sm transition-colors hover:bg-white/5",
                isActive && "bg-[var(--brand-accent)]/10 border-r-2 border-[var(--brand-accent)]",
              )}
            >
              <Icon className={cn("size-3.5 shrink-0", isActive ? "text-[var(--brand-accent)]" : "text-muted-foreground")} />
              <span className="flex-1 truncate">{s.label}</span>
              <span className="text-xs text-muted-foreground shrink-0">{itemCount || "-"}</span>
              {isDirty && <span className="size-2 rounded-full bg-[var(--brand-accent)] shrink-0" />}
            </button>
          );
        })}
      </div>
    </GlassCard>
  );
}
