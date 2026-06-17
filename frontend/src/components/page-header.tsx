import * as React from "react";
import { useTranslation } from "react-i18next";
import { cn } from "@/lib/utils";
import { ChevronRight, Menu } from "lucide-react";
import { useSidebarStore } from "@/store/sidebar-store";

interface PageHeaderProps {
  title: string;
  description?: string;
  breadcrumbs?: { label: string; href?: string }[];
  actions?: React.ReactNode;
  className?: string;
}

export function PageHeader({
  title,
  description,
  breadcrumbs,
  actions,
  className,
}: PageHeaderProps) {
  const setMobileOpen = useSidebarStore((s) => s.setMobileOpen);
  const { t } = useTranslation();

  return (
    <div className={cn("mb-6 flex flex-col gap-1", className)}>
      {/* 面包屑导航 + 移动端菜单触发 */}
      <div className="flex items-center gap-2 min-h-0">
        <button
          className="size-8 flex items-center justify-center rounded-md hover:bg-white/20 transition-colors lg:hidden shrink-0 -ml-1"
          onClick={() => setMobileOpen(true)}
          aria-label={t("common.openMenu")}
        >
          <Menu className="size-4" />
        </button>
        {breadcrumbs && breadcrumbs.length > 0 && (
          <nav className="flex items-center gap-1 text-sm text-muted-foreground min-w-0">
            {breadcrumbs.map((crumb, i) => (
              <React.Fragment key={crumb.label}>
                {i > 0 && <ChevronRight className="size-3 shrink-0" />}
                {crumb.href ? (
                  <a
                    href={crumb.href}
                    className="hover:text-foreground transition-colors truncate"
                  >
                    {crumb.label}
                  </a>
                ) : (
                  <span className="text-foreground truncate">{crumb.label}</span>
                )}
              </React.Fragment>
            ))}
          </nav>
        )}
      </div>

      {/* 标题 + 操作 */}
      <div className="flex items-center justify-between gap-4">
        <div className="min-w-0">
          <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
          {description && (
            <p className="text-sm text-muted-foreground mt-1">{description}</p>
          )}
        </div>
        {actions && <div className="flex items-center gap-2 shrink-0">{actions}</div>}
      </div>
    </div>
  );
}
