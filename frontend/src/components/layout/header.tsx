import { useLocation, Link } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { useAuthStore } from "@/store/auth-store";
import { useSidebarStore } from "@/store/sidebar-store";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { ChevronRight, LogOut, Menu, User } from "lucide-react";

const routeLabels: Record<string, string> = {
  "/": "nav.dashboard",
  "/sessions": "nav.sessions",
  "/projects": "nav.projects",
  "/analysis": "nav.analysis",
  "/analytics": "nav.analytics",
  "/optimization": "nav.optimization",
  "/budgets": "nav.budgets",
  "/alerts": "nav.alerts",
  "/organizations": "nav.organizations",
  "/settings": "nav.settings",
  "/monitoring": "nav.monitoring",
  "/root-cause": "nav.rootCause",
  "/agent": "nav.agent",
};

function useBreadcrumbs() {
  const { pathname } = useLocation();
  const segments = pathname.split("/").filter(Boolean);

  const crumbs: { label: string; href?: string }[] = [{ label: "nav.dashboard", href: "/" }];

  if (segments.length > 0) {
    const base = segments[0];
    crumbs.push({
      label: routeLabels[`/${base}`] || base,
      href: `/${base}`,
    });
  }

  if (segments.length > 1) {
    crumbs.push({ label: segments[1] });
  }

  return crumbs;
}

export function Header() {
  const { t } = useTranslation();
  const user = useAuthStore((s) => s.user);
  const logout = useAuthStore((s) => s.logout);
  const setMobileOpen = useSidebarStore((s) => s.setMobileOpen);
  const crumbs = useBreadcrumbs();

  return (
    <header className="glass-surface !rounded-none !border-t-0 !border-l-0 h-16 flex items-center justify-between px-4 md:px-6 sticky top-0 z-10">
      {/* 移动端菜单按钮 + 面包屑 */}
      <nav className="flex items-center gap-1 text-sm min-w-0">
        <button
          className="size-8 flex items-center justify-center rounded-md hover:bg-white/30 transition-colors lg:hidden shrink-0 mr-1"
          onClick={() => setMobileOpen(true)}
        >
          <Menu className="size-4" />
        </button>
        {crumbs.map((crumb, i) => (
          <span key={i} className="flex items-center gap-1 min-w-0">
            {i > 0 && <ChevronRight className="size-3 text-muted-foreground shrink-0" />}
            {crumb.href ? (
              <Link
                to={crumb.href}
                className="text-muted-foreground hover:text-foreground transition-colors truncate hidden sm:inline"
              >
                {t(crumb.label)}
              </Link>
            ) : (
              <span className="text-foreground font-medium truncate">
                {crumb.label}
              </span>
            )}
          </span>
        ))}
      </nav>

      {/* 用户菜单 */}
      <div className="flex items-center gap-3 shrink-0">
        <DropdownMenu>
          <DropdownMenuTrigger>
            <button className="flex items-center gap-2 hover:opacity-80 transition-opacity">
              <Avatar className="size-8">
                <AvatarFallback className="bg-[var(--brand-accent)] text-white text-xs">
                  {user?.username?.charAt(0).toUpperCase() || "U"}
                </AvatarFallback>
              </Avatar>
              <span className="text-sm hidden sm:inline">
                {user?.username || "用户"}
              </span>
            </button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end" className="w-48 glass-surface">
            <DropdownMenuItem disabled>
              <User className="size-4 mr-2" />
              <span className="truncate">{user?.username || "用户"}</span>
            </DropdownMenuItem>
            <DropdownMenuSeparator />
            <DropdownMenuItem onClick={logout}>
              <LogOut className="size-4 mr-2" />
              {t("common.logout")}
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
    </header>
  );
}
