import { NavLink, useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { motion } from "framer-motion";
import { useSidebarStore } from "@/store/sidebar-store";
import { useAuthStore } from "@/store/auth-store";
import { LanguageSwitcher } from "@/components/language-switcher";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Separator } from "@/components/ui/separator";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { cn } from "@/lib/utils";
import {
  LayoutDashboard,
  MessageSquare,
  FolderKanban,
  BarChart3,
  TrendingUp,
  Gauge,
  Wallet,
  Bell,
  Building2,
  Settings,
  Activity,
  SearchCheck,
  Bot,
  Route,
  ChevronLeft,
  ChevronRight,
  Cpu,
  User,
  LogOut,
} from "lucide-react";

const menuGroups = [
  {
    items: [
      { to: "/", icon: LayoutDashboard, label: "nav.dashboard" },
    ],
  },
  {
    items: [
      { to: "/sessions", icon: MessageSquare, label: "nav.sessions" },
      { to: "/projects", icon: FolderKanban, label: "nav.projects" },
      { to: "/budgets", icon: Wallet, label: "nav.budgets" },
    ],
  },
  {
    items: [
      { to: "/analysis", icon: BarChart3, label: "nav.analysis" },
      { to: "/analytics", icon: TrendingUp, label: "nav.analytics" },
      { to: "/optimization", icon: Gauge, label: "nav.optimization" },
    ],
  },
  {
    items: [
      { to: "/alerts", icon: Bell, label: "nav.alerts" },
      { to: "/organizations", icon: Building2, label: "nav.organizations" },
      { to: "/settings", icon: Settings, label: "nav.settings" },
      { to: "/monitoring", icon: Activity, label: "nav.monitoring" },
    ],
  },
  {
    items: [
      { to: "/root-cause", icon: SearchCheck, label: "nav.rootCause" },
      { to: "/agent", icon: Bot, label: "nav.agent" },
      { to: "/routing", icon: Route, label: "nav.routing" },
      { to: "/chat", icon: MessageSquare, label: "nav.chat" },
    ],
  },
];

export function Sidebar() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { collapsed, toggle, mobileOpen, setMobileOpen } = useSidebarStore();
  const user = useAuthStore((s) => s.user);

  const handleLogout = () => {
    useAuthStore.getState().logout();
    navigate("/login");
  };

  const sidebarContent = (
    <>
      {/* Logo */}
      <div className="flex items-center gap-3 px-4 h-14 border-b border-[var(--glass-border)] shrink-0">
        <div className="size-8 rounded-lg bg-[var(--brand-accent)] flex items-center justify-center shrink-0">
          <Cpu className="size-4 text-white" />
        </div>
        {!collapsed && (
          <span className="font-semibold text-sm truncate">
            AI Cost Control
          </span>
        )}
        <button
          onClick={toggle}
          className="ml-auto size-7 flex items-center justify-center rounded-md hover:bg-white/30 transition-colors hidden lg:flex"
          aria-label={collapsed ? t("sidebar.expand") : t("sidebar.collapse")}
        >
          {collapsed ? (
            <ChevronRight className="size-4" />
          ) : (
            <ChevronLeft className="size-4" />
          )}
        </button>
      </div>

      {/* 导航项 */}
      <nav className="flex-1 overflow-y-auto py-3 px-2 space-y-3">
        {menuGroups.map((group, gi) => (
          <div key={gi}>
            {group.items.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === "/"}
                onClick={() => setMobileOpen(false)}
                className={({ isActive }) =>
                  cn(
                    "flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm mb-0.5 relative",
                    isActive
                      ? "text-[var(--brand-accent)] font-medium"
                      : "text-muted-foreground hover:text-foreground",
                  )
                }
              >
                {({ isActive }) => (
                  <>
                    {isActive && (
                      <motion.div
                        layoutId="nav-indicator"
                        className="absolute inset-0 rounded-lg bg-[var(--brand-accent)]/10"
                        transition={{ type: "spring", stiffness: 380, damping: 30 }}
                      />
                    )}
                    <item.icon className="size-4 shrink-0 relative z-10" />
                    {!collapsed && (
                      <span className="truncate relative z-10">{t(item.label)}</span>
                    )}
                  </>
                )}
              </NavLink>
            ))}
            {gi < menuGroups.length - 1 && (
              <Separator className="my-3 opacity-30" />
            )}
          </div>
        ))}
      </nav>

      {/* 底部：用户 + 语言 */}
      <div className="p-3 border-t border-[var(--glass-border)] shrink-0">
        <div className="flex items-center gap-3">
          <DropdownMenu>
            <DropdownMenuTrigger>
              <button className="flex items-center gap-3 hover:opacity-80 transition-opacity">
                <Avatar className="size-8 shrink-0">
                  <AvatarFallback className="bg-[var(--brand-accent)] text-white text-xs">
                    {user?.username?.charAt(0).toUpperCase() || "U"}
                  </AvatarFallback>
                </Avatar>
                {!collapsed && (
                  <span className="text-sm truncate">
                    {user?.username || "用户"}
                  </span>
                )}
              </button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="start" side="top" className="w-48 glass-surface">
              <DropdownMenuItem disabled>
                <User className="size-4 mr-2" />
                <span className="truncate">{user?.username || "用户"}</span>
              </DropdownMenuItem>
              <DropdownMenuSeparator />
              <DropdownMenuItem onClick={handleLogout}>
                <LogOut className="size-4 mr-2" />
                {t("common.logout")}
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
          {!collapsed && <LanguageSwitcher />}
          {collapsed && <LanguageSwitcher />}
        </div>
      </div>
    </>
  );

  return (
    <>
      {/* 移动端遮罩层 */}
      {mobileOpen && (
        <div
          className="fixed inset-0 bg-black/40 z-30 lg:hidden backdrop-blur-sm"
          onClick={() => setMobileOpen(false)}
        />
      )}

      {/* 桌面端：浮动侧边栏 */}
      <aside
        className={cn(
          "glass-surface rounded-2xl flex-col sticky top-3 z-20 hidden lg:flex shadow-lg shadow-black/[0.04]",
          collapsed ? "w-16" : "w-64",
        )}
        style={{
          height: "calc(100vh - 1.5rem)",
          margin: "0.75rem",
          marginRight: 0,
        }}
      >
        {sidebarContent}
      </aside>

      {/* 移动端：覆盖侧边栏 */}
      <aside
        className={cn(
          "glass-surface rounded-r-2xl flex-col h-screen fixed top-0 left-0 z-40 transition-transform duration-300 lg:hidden shadow-xl",
          mobileOpen ? "translate-x-0" : "-translate-x-full",
          "w-64",
        )}
      >
        {sidebarContent}
      </aside>
    </>
  );
}
