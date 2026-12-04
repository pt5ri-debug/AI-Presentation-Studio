import { translate, type Locale } from "../../i18n";

export type BackendState =
  | { kind: "checking" }
  | { kind: "online"; version: string }
  | { kind: "offline"; message: string };

interface StatusPillProps {
  locale: Locale;
  status: BackendState;
}

export function StatusPill({ locale, status }: StatusPillProps) {
  const label =
    status.kind === "checking"
      ? translate(locale, "statusChecking")
      : status.kind === "online"
        ? translate(locale, "statusReady")
        : translate(locale, "statusOffline");

  return (
    <div
      className="status-pill"
      data-state={status.kind}
      title={status.kind === "offline" ? status.message : undefined}
    >
      <span className="status-dot" aria-hidden="true" />
      <span>{label}</span>
    </div>
  );
}
