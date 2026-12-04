import { supportedLocales, translate, type Locale } from "../../i18n";
import type { Theme } from "../../state/preferences";
import { MoonIcon, SunIcon } from "../ui/Icons";

interface TopBarProps {
  locale: Locale;
  title: string;
  subtitle: string;
  theme: Theme;
  onLocaleChange: (locale: Locale) => void;
  onThemeChange: (theme: Theme) => void;
}

const NATIVE_LABELS: Record<Locale, string> = { en: "English", ar: "العربية" };

export function TopBar({ locale, title, subtitle, theme, onLocaleChange, onThemeChange }: TopBarProps) {
  const t = (key: string) => translate(locale, key);
  const nextTheme: Theme = theme === "dark" ? "light" : "dark";

  return (
    <header className="topbar">
      <div className="topbar-heading">
        <h1>{title}</h1>
        <p>{subtitle}</p>
      </div>

      <div className="topbar-controls">
        <div className="language-switch" role="group" aria-label={t("language")}>
          {supportedLocales.map((candidate) => (
            <button
              key={candidate}
              type="button"
              className={candidate === locale ? "is-active" : undefined}
              aria-pressed={candidate === locale}
              onClick={() => onLocaleChange(candidate)}
            >
              {NATIVE_LABELS[candidate]}
            </button>
          ))}
        </div>

        <button
          type="button"
          className="icon-btn theme-toggle"
          onClick={() => onThemeChange(nextTheme)}
          aria-label={`${t("theme")}: ${theme === "dark" ? t("themeLight") : t("themeDark")}`}
          title={t("theme")}
        >
          {theme === "dark" ? <SunIcon /> : <MoonIcon />}
        </button>
      </div>
    </header>
  );
}
