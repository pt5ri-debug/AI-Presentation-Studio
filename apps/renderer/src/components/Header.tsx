import { supportedLocales, translate, type Locale } from "../i18n";

export type BackendStatus =
  | { kind: "checking" }
  | { kind: "online"; version: string }
  | { kind: "offline"; message: string };

interface HeaderProps {
  locale: Locale;
  onLocaleChange: (locale: Locale) => void;
  status: BackendStatus;
  appVersion: string;
}

const LABEL_KEYS: Record<string, string> = { en: "english", ar: "arabic" };

export function Header({ locale, onLocaleChange, status, appVersion }: HeaderProps) {
  const statusLabel =
    status.kind === "checking"
      ? translate(locale, "checking")
      : status.kind === "online"
        ? translate(locale, "statusReady")
        : translate(locale, "statusOffline");

  return (
    <header className="app-header">
      <div className="brand">
        <div className="brand-mark" aria-hidden="true">
          APS
        </div>
        <div>
          <h1>{translate(locale, "appName")}</h1>
          <p className="brand-tagline">{translate(locale, "tagline")}</p>
        </div>
      </div>

      <div className="header-controls">
        <div className="status-pill" data-state={status.kind} title={status.kind === "offline" ? status.message : undefined}>
          <span className="status-dot" aria-hidden="true" />
          <span>
            {translate(locale, "backendStatus")}: {statusLabel}
          </span>
        </div>

        <div className="language-switch" role="group" aria-label={translate(locale, "language")}>
          {supportedLocales.map((candidate) => (
            <button
              key={candidate}
              type="button"
              className={candidate === locale ? "is-active" : undefined}
              aria-pressed={candidate === locale}
              onClick={() => onLocaleChange(candidate)}
            >
              {translate(locale, LABEL_KEYS[candidate] ?? candidate)}
            </button>
          ))}
        </div>

        <span className="version-tag">
          {translate(locale, "version")} {appVersion}
        </span>
      </div>
    </header>
  );
}
