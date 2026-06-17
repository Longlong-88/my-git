import { Helmet } from "react-helmet-async";
import { useTranslation } from "react-i18next";

interface PageMetaProps {
  /** i18n key for the page title (e.g. "pageTitle.dashboard") */
  titleKey: string;
}

/** 动态设置页面标题，基于 i18n 翻译 */
export function PageMeta({ titleKey }: PageMetaProps) {
  const { t } = useTranslation();

  return (
    <Helmet>
      <title>{t(titleKey)}</title>
    </Helmet>
  );
}
