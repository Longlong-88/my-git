import "@testing-library/jest-dom/vitest";
import i18n from "@/i18n";

// Force Chinese locale in tests: jsdom has no localStorage for LanguageDetector,
// and navigator.language defaults to "en-US", but our tests expect zh strings.
beforeAll(async () => {
  await i18n.changeLanguage("zh");
});
