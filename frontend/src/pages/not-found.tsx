import { Link } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { motion } from "framer-motion";
import { AppleCard } from "@/components/ui/apple-card";
import { PageMeta } from "@/components/page-meta";
import { AppleButton } from "@/components/ui/apple-button";
import { FileQuestion, Home } from "lucide-react";

export default function NotFoundPage() {
  const { t } = useTranslation();

  return (
    <motion.main
      id="main-content"
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.2, ease: [0.25, 0.1, 0.25, 1] }}
      className="min-h-screen flex items-center justify-center p-4"
    >
      <PageMeta titleKey="pageTitle.notFound" />
      <AppleCard className="p-8 md:p-10 max-w-md w-full text-center">
        <div className="size-20 rounded-full bg-muted/30 dark:bg-white/[0.04] flex items-center justify-center mx-auto mb-6">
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
          <AppleButton variant="filled">
            <Home className="size-4 mr-2" />
            {t("notFound.goHome")}
          </AppleButton>
        </Link>
      </AppleCard>
    </motion.main>
  );
}
