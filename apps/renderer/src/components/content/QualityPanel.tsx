import { useCallback, useEffect, useState } from "react";
import type { QualityFinding, QualityReport } from "@aps/contracts";

import { ApiError, type ApiClient } from "../../api/client";
import { translate, type Locale } from "../../i18n";
import { Button } from "../ui/Button";

const LEVELS = ["error", "warning", "suggestion", "passed"] as const;

export interface QualityPanelProps {
  client: ApiClient;
  locale: Locale;
  packageId: string;
  onNotify: (tone: "success" | "error", message: string) => void;
  onChanged: () => void;
}

export function QualityPanel({
  client,
  locale,
  packageId,
  onNotify,
  onChanged,
}: QualityPanelProps) {
  const t = useCallback(
    (key: string, values?: Record<string, string | number>) => translate(locale, key, values),
    [locale],
  );
  const [report, setReport] = useState<QualityReport | null>(null);
  const [busy, setBusy] = useState(false);

  const describe = useCallback(
    (err: unknown) =>
      err instanceof ApiError
        ? err.isNetworkError
          ? t("networkError")
          : err.message
        : t("contentActionFailed"),
    [t],
  );

  const load = useCallback(async () => {
    try {
      setReport(await client.getContentQuality(packageId));
    } catch (err) {
      onNotify("error", describe(err));
    }
  }, [client, describe, onNotify, packageId]);

  useEffect(() => {
    void load();
  }, [load]);

  const run = useCallback(async () => {
    setBusy(true);
    try {
      setReport(await client.validateContentPackage(packageId));
      onNotify("success", t("contentValidationDone"));
      onChanged();
    } catch (err) {
      onNotify("error", describe(err));
    } finally {
      setBusy(false);
    }
  }, [client, describe, onChanged, onNotify, packageId, t]);

  const toggle = useCallback(
    async (finding: QualityFinding) => {
      try {
        setReport(
          await client.resolveQualityFinding(finding.id, { resolved: !finding.resolved }),
        );
      } catch (err) {
        onNotify("error", describe(err));
      }
    },
    [client, describe, onNotify],
  );

  return (
    <section className="panel">
      <header className="panel-header">
        <h3>{t("contentQuality")}</h3>
        <Button variant="primary" onClick={() => void run()} disabled={busy}>
          {t("contentRunValidation")}
        </Button>
      </header>

      {report ? (
        <>
          <div className="stat-grid">
            <div className="stat-card">
              <span className="stat-label">{t("contentErrors")}</span>
              <span className="stat-value">{report.error_count}</span>
            </div>
            <div className="stat-card">
              <span className="stat-label">{t("contentWarnings")}</span>
              <span className="stat-value">{report.warning_count}</span>
            </div>
            <div className="stat-card">
              <span className="stat-label">{t("contentLevel")}</span>
              <span className="stat-value-small">{report.level}</span>
            </div>
            <div className="stat-card">
              <span className="stat-label">{t("contentBlocking")}</span>
              <span className="stat-value-small">
                {report.blocking ? t("contentYes") : t("contentNo")}
              </span>
            </div>
          </div>
          {LEVELS.map((level) => {
            const findings = (report.findings ?? []).filter(
              (finding) => finding.level === level,
            );
            if (findings.length === 0) {
              return null;
            }
            return (
              <div key={level} className="content-quality-group">
                <h4>{t(`contentLevel_${level}`)}</h4>
                <ul className="content-list">
                  {findings.map((finding) => (
                    <li key={finding.id} className="content-list-item">
                      <div>
                        <strong>
                          {finding.code}
                          {finding.resolved ? ` · ${t("contentResolved")}` : ""}
                        </strong>
                        <p>{finding.message}</p>
                        <p className="setting-hint">{finding.reason}</p>
                        <p className="setting-hint">{finding.suggestion}</p>
                      </div>
                      {level !== "passed" ? (
                        <Button variant="ghost" onClick={() => void toggle(finding)}>
                          {finding.resolved ? t("contentReopen") : t("contentResolve")}
                        </Button>
                      ) : null}
                    </li>
                  ))}
                </ul>
              </div>
            );
          })}
        </>
      ) : (
        <p className="setting-hint">{t("contentNoValidation")}</p>
      )}
    </section>
  );
}
