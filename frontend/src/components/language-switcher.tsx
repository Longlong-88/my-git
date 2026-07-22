import { useTranslation } from "react-i18next";
import { AppleButton } from "@/components/ui/apple-button";
import { Globe } from "lucide-react";

const LANGUAGES = [
  { code: "en", label: "EN" },
  { code: "zh", label: "中文" },
  { code: "ja", label: "日本語" },
] as const;

export function LanguageSwitcher() {
  const { i18n, t } = useTranslation();

  const currentIndex = LANGUAGES.findIndex((l) => i18n.language.startsWith(l.code));
  const nextLang = LANGUAGES[(currentIndex + 1) % LANGUAGES.length];

  const cycle = () => {
    i18n.changeLanguage(nextLang.code);
  };

  return (
    <AppleButton
      variant="ghost"
      size="sm"
      onClick={cycle}
      aria-label={t("language.switchLabel", "Switch language")}
      title={`${t("language.switchTo")}: ${nextLang.label}`}
      data-testid="language-switcher"
    >
      <Globe className="size-3.5 mr-1" />
      {LANGUAGES[currentIndex >= 0 ? currentIndex : 0].label}
    </AppleButton>
  );
}
