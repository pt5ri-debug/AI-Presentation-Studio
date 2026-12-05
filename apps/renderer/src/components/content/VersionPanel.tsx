import { useCallback, useEffect, useState } from "react";
import type { ContentVersion, VersionComparison } from "@aps/contracts";

import { ApiError, type ApiClient } from "../../api/client";
import { translate, type Locale } from "../../i18n";
import { Button } from "../ui/Button";

export interface VersionPanelProps {
  client: ApiClient;
  locale: Locale;
  packageId: string;
  onNotify: (tone: "success" | "error", message: string) => void;
  onChanged: () => void;
}

export function VersionPanel({
  client,
  locale,
  packageId,
  onNotify,
  onChanged,
}: VersionPanelProps) {
  const t = useCallback(
    (key: string, values?: Record<string, string | number>) => translate(locale, key, values),
    [locale],
  );
  const [versions, setVersions] = useState<ContentVersion[]>([]);
  const [fromVersion, setFromVersion] = useState<number | null>(null);
  const [toVersion, setToVersion] = useState<number | null>(null);
  const [comparison, setComparison] = useState<VersionComparison | null>(null);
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
      const response = await client.listContentVersions(packageId);
      setVersions(response.items);
      const latest = response.items[0];
      const previous = response.items[1];
      setToVersion((current) => current ?? latest?.version ?? null);
      setFromVersion((current) => current ?? previous?.version ?? latest?.version ?? null);
    } catch (err) {
      onNotify("error", describe(err));
    }
  }, [client, describe, onNotify, packageId]);

  useEffect(() => {
    void load();
  }, [load]);

  const compare = useCallback(async () => {
    if (fromVersion === null || toVersion === null) {
      return;
    }
    setBusy(true);
    try {
      setComparison(await client.compareContentVersions(packageId, fromVersion, toVersion));
    } catch (err) {
      onNotify("error", describe(err));
    } finally {
      setBusy(false);
    }
  }, [client, describe, fromVersion, onNotify, packageId, toVersion]);

  const restore = useCallback(
    async (version: number) => {
      setBusy(true);
      try {
        await client.restoreContentVersion(packageId, version);
        onNotify("success", t("contentRestored"));
        await load();
        onChanged();
      } catch (err) {
        onNotify("error", describe(err));
      } finally {
        setBusy(false);
      }
    },
    [client, describe, load, onChanged, onNotify, packageId, t],
  );

  return (
    <section className="panel">
      <header className="panel-header">
        <h3>{t("contentVersions")}</h3>
      </header>

      <ul className="content-list">
        {versions.map((version) => (
          <li key={version.id} className="content-list-item">
            <div>
              <strong>
                v{version.version} · {version.scope}
                {version.scope_id ? ` · ${version.scope_id.slice(0, 8)}` : ""}
              </strong>
              <p className="setting-hint">
                {version.change_summary} · {new Date(version.created_at).toLocaleString(locale)}
              </p>
            </div>
            <Button variant="ghost" onClick={() => void restore(version.version)} disabled={busy}>
              {t("contentRestore")}
            </Button>
          </li>
        ))}
        {versions.length === 0 ? <li className="setting-hint">{t("contentNoVersions")}</li> : null}
      </ul>

      <div className="form-grid">
        <label className="field">
          <span className="field-label">{t("contentFromVersion")}</span>
          <select
            value={fromVersion ?? ""}
            onChange={(event) => setFromVersion(Number(event.target.value))}
          >
            {versions.map((version) => (
              <option key={version.id} value={version.version}>
                v{version.version}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          <span className="field-label">{t("contentToVersion")}</span>
          <select
            value={toVersion ?? ""}
            onChange={(event) => setToVersion(Number(event.target.value))}
          >
            {versions.map((version) => (
              <option key={version.id} value={version.version}>
                v{version.version}
              </option>
            ))}
          </select>
        </label>
      </div>
      <Button variant="secondary" onClick={() => void compare()} disabled={busy}>
        {t("contentCompare")}
      </Button>

      {comparison ? (
        <div className="content-diff" data-testid="content-version-diff">
          <p className="setting-hint">
            {t("contentChanged", { count: (comparison.changed ?? []).length })}:{" "}
            {(comparison.changed ?? []).join(", ") || "—"}
          </p>
          <p className="setting-hint">
            {t("contentAdded", { count: (comparison.added ?? []).length })}:{" "}
            {(comparison.added ?? []).join(", ") || "—"}
          </p>
          <p className="setting-hint">
            {t("contentRemoved", { count: (comparison.removed ?? []).length })}:{" "}
            {(comparison.removed ?? []).join(", ") || "—"}
          </p>
        </div>
      ) : null}
    </section>
  );
}
