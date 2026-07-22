import { NavLink } from "react-router-dom";
import { cn } from "@/lib/utils";
import {
  LayoutDashboard,
  MessageSquare,
  FolderKanban,
  Wallet,
  BarChart3,
  TrendingUp,
  Gauge,
  Bell,
  Activity,
  Bot,
  MessageCircle,
  Route,
  SearchCheck,
  Settings,
  Building2,
} from "lucide-react";

/**
 * Dock 侧边栏 — 图标式导航 v2.0
 *
 * 视觉规格（严格遵循 redesign-plan 2.2）：
 * - 容器: w-14 (56px), rounded-[20px], bg-[--bg-surface], border border-[--border-subtle]
 * - 图标按钮: w-10 h-10 mx-auto my-1 rounded-xl flex items-center justify-center
 * - 默认: text-[--text-tertiary] hover:bg-white/5 hover:text-[--text-secondary]
 * - 选中: bg-[--accent-blue]/15 text-[--accent-blue]
 * - Badge: 绝对定位右上角, min-w-4 h-4 rounded-full bg-red text-[10px] font-bold
 */

interface DockItem {
  icon: React.ComponentType<{ className?: string; strokeWidth?: number }>;
  to: string;
  label: string;
  badge?: number;
}

const mainItems: DockItem[] = [
  { icon: LayoutDashboard, to: "/", label: "仪表盘" },
  { icon: MessageSquare, to: "/sessions", label: "会话" },
  { icon: FolderKanban, to: "/projects", label: "项目" },
  { icon: Wallet, to: "/budgets", label: "预算" },
  { icon: BarChart3, to: "/analysis", label: "分析" },
  { icon: TrendingUp, to: "/analytics", label: "高级分析" },
  { icon: Gauge, to: "/optimization", label: "优化" },
  { icon: Bell, to: "/alerts", label: "告警" },
  { icon: Activity, to: "/monitoring", label: "监控" },
  { icon: Bot, to: "/agent", label: "AI Agent" },
  { icon: MessageCircle, to: "/chat", label: "问答" },
  { icon: Route, to: "/routing", label: "路由" },
  { icon: SearchCheck, to: "/root-cause", label: "根因" },
];

const bottomItems: DockItem[] = [
  { icon: Settings, to: "/settings", label: "设置" },
  { icon: Building2, to: "/organizations", label: "组织" },
];

export function DockSidebar() {
  return (
    <nav
      className="flex flex-col items-center py-3 gap-0.5 w-14 rounded-[20px]"
      style={{
        background: "var(--bg-surface)",
        border: "1px solid var(--border-subtle)",
      }}
    >
      {/* 主导航 */}
      {mainItems.map((item) => (
        <DockIcon key={item.to} item={item} />
      ))}

      {/* 分隔线 */}
      <div className="w-6 h-px my-2" style={{ background: "var(--divider)" }} />

      {/* 底部导航 */}
      {bottomItems.map((item) => (
        <DockIcon key={item.to} item={item} />
      ))}
    </nav>
  );
}

function DockIcon({ item }: { item: DockItem }) {
  const Icon = item.icon;

  return (
    <NavLink
      to={item.to}
      end={item.to === "/"}
      className={({ isActive }) =>
        cn(
          "relative w-10 h-10 rounded-xl flex items-center justify-center transition-colors duration-150",
          isActive
            ? "text-[var(--accent-blue)]"
            : "text-[var(--text-tertiary)] hover:text-[var(--text-secondary)]",
        )
      }
      style={({ isActive }) =>
        isActive ? { background: "rgba(10, 132, 255, 0.15)" } : undefined
      }
      title={item.label}
    >
      <Icon className="size-5" strokeWidth={1.75} />
      {item.badge != null && item.badge > 0 && (
        <span
          className="absolute -top-0.5 -right-0.5 min-w-4 h-4 rounded-full flex items-center justify-center text-[10px] font-bold text-white px-1"
          style={{ background: "var(--accent-red)" }}
        >
          {item.badge > 99 ? "99+" : item.badge}
        </span>
      )}
    </NavLink>
  );
}
