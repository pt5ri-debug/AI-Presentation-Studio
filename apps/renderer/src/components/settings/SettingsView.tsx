import type { BackendState } from "../ui/StatusPill";
import { supportedLocales, translate, type Locale } from "../../i18n";
import type { Theme } from "../../state/preferences";

interface SettingsViewProps {
  locale: Locale;
  theme: Theme;
  status: BackendState;
  schema: string[];
  appVersion: string;
  platform: string;
  apiBaseUrl: string;
  onThemeChange: (theme: Theme) => void;
  onLocaleChange: (locale: Locale) => void;
}

const THEMES: Theme[] = ["light", "dark", "system"];

export function SettingsView({
  locale,
  theme,
  status,
  schema,
  appVersion,
  platform,
  apiBaseUrl,
  onThemeChange,
  onLocaleChange,
}: SettingsViewProps) {
  const t = (key: string) => translate(locale, key);
  const themeLabels: Record<Theme, string> = {
    light: t("themeLight"),
    dark: t("themeDark"),
    system: t("themeSystem"),
  };
  const localeLabels: Record<Locale, string> = {
    en: t("langEnglish"),
    ar: t("langArabic"),
  };

  return (
    <section className="view settings-view">
      <section className="panel">
        <header className="panel-header">
          <h2>{t("appearanceSection")}</h2>
        </header>
        <div className="setting-row">
          <span className="setting-label">{t("theme")}</span>
          <div className="segmented" role="radiogroup" aria-label={t("theme")}>
            {THEMES.map((candidate) => (
              <button
                key={candidate}
                type="button"
                role="radio"
                aria-checked={theme === candidate}
                className={theme === candidate ? "is-active" : undefined}
                onClick={() => onThemeChange(candidate)}
              >
                {themeLabels[candidate]}
              </button>
            ))}
          </div>
        </div>
      </section>

      <section className="panel">
        <header className="panel-header">
          <h2>{t("languageSection")}</h2>
        </header>
        <div className="setting-row">
          <div>
            <span className="setting-label">{t("interfaceLanguage")}</span>
            <p className="setting-hint">{t("interfaceLanguageHint")}</p>
          </div>
          <div className="segmented" role="radiogroup" aria-label={t("interfaceLanguage")}>
            {supportedLocales.map((candidate) => (
              <button
                key={candidate}
                type="button"
                role="radio"
                aria-checked={locale === candidate}
                className={locale === candidate ? "is-active" : undefined}
                onClick={() => onLocaleChange(candidate)}
              >
                {localeLabels[candidate]}
              </button>
            ))}
          </div>
        </div>
      </section>

      <section className="panel">
        <header className="panel-header">
          <h2>{t("dataSection")}</h2>
        </header>
        <p className="setting-hint">{t("dataDirHint")}</p>
        <dl className="details-grid">
          <div>
            <dt>{t("backendSection")}</dt>
            <dd>{status.kind === "online" ? t("statusReady") : status.kind === "checking" ? t("statusChecking") : t("statusOffline")}</dd>
          </div>
          <div>
            <dt>{t("backendUrlLabel")}</dt>
            <dd>{apiBaseUrl}</dd>
          </div>
          <div>
            <dt>{t("schemaLabel")}</dt>
            <dd>{schema.length > 0 ? schema.join(", ") : "—"}</dd>
          </div>
          <div>
            <dt>{t("platformLabel")}</dt>
            <dd>{platform}</dd>
          </div>
        </dl>
      </section>

      <section className="panel">
        <header className="panel-header">
          <h2>{t("aboutSection")}</h2>
        </header>
        <p className="setting-hint">{t("aboutBody")}</p>
        <dl className="details-grid">
          <div>
            <dt>{t("versionLabel")}</dt>
            <dd>{appVersion}</dd>
          </div>
        </dl>
      </section>
    </section>
  );
}
