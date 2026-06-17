import { useTranslation } from "react-i18next";
import { GlassButton } from "@/components/ui/glass-button";

export function LanguageSwitcher() {
  const { i18n, t } = useTranslation();

  const toggle = () => {
    i18n.changeLanguage(i18n.language.startsWith("zh") ? "en" : "zh");
  };

  return (
    <GlassButton
      glassVariant="ghost"
      size="sm"
      onClick={toggle}
      aria-label={t("language.switchLabel")}
    >
      {t("language.switchTo")}
    </GlassButton>
  );
}
