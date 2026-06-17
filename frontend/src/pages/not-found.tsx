import { Link } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { GlassCard } from "@/components/ui/glass-card";
import { PageMeta } from "@/components/page-meta";
import { GlassButton } from "@/components/ui/glass-button";
import { FileQuestion, Home } from "lucide-react";

export default function NotFoundPage() {
  const { t } = useTranslation();

  return (
    <div className="min-h-screen flex items-center justify-center p-4">
      <PageMeta titleKey="pageTitle.notFound" />
      <GlassCard className="p-8 md:p-10 max-w-md w-full text-center">
        <div className="size-20 rounded-full bg-muted/30 flex items-center justify-center mx-auto mb-6">
          <FileQuestion className="size-10 text-muted-foreground" />
        </div>
        <h1 className="text-6xl font-bold mb-2 bg-clip-text text-transparent bg-gradient-to-r from-[var(--brand-accent)] to-[var(--color-info)]" data-testid="not-found-heading">
          {t("notFound.title")}
        </h1>
        <h2 className="text-xl font-semibold mb-2">{t("notFound.heading")}</h2>
        <p className="text-sm text-muted-foreground mb-8">
          {t("notFound.description")}
        </p>
        <Link to="/">
          <GlassButton glassVariant="filled">
            <Home className="size-4 mr-2" />
            {t("notFound.goHome")}
          </GlassButton>
        </Link>
      </GlassCard>
    </div>
  );
}
