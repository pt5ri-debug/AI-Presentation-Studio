import { useCallback, useEffect, useState } from "react";
import type { ContentPackageDetail, ContentReference } from "@aps/contracts";

import { ApiError, type ApiClient } from "../../api/client";
import { translate, type Locale } from "../../i18n";
import { Button } from "../ui/Button";

const SOURCE_TYPES = [
  "standard",
  "book",
  "article",
  "vendor_documentation",
  "course",
  "website",
  "other",
] as const;
const VERIFICATION = [
  "verified",
  "user_provided",
  "ai_generated",
  "unverified",
  "outdated",
] as const;

export interface ReferencePanelProps {
  client: ApiClient;
  locale: Locale;
  packageId: string;
  detail: ContentPackageDetail;
  onNotify: (tone: "success" | "error", message: string) => void;
  onChanged: () => void;
}

export function ReferencePanel({
  client,
  locale,
  packageId,
  detail,
  onNotify,
  onChanged,
}: ReferencePanelProps) {
  const t = useCallback(
    (key: string, values?: Record<string, string | number>) => translate(locale, key, values),
    [locale],
  );
  const topics = (detail.days ?? []).flatMap((day) =>
    (day.sessions ?? []).flatMap((session) => session.topics ?? []),
  );
  const [items, setItems] = useState<ContentReference[]>([]);
  const [unverified, setUnverified] = useState(0);
  const [busy, setBusy] = useState(false);
  const [form, setForm] = useState({
    title: "",
    author: "",
    url: "",
    publication: "",
    source_type: "book",
    verification_status: "user_provided",
    notes: "",
    topic_id: "",
  });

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
      const response = await client.listContentReferences(packageId);
      setItems(response.items);
      setUnverified(response.unverified_count ?? 0);
    } catch (err) {
      onNotify("error", describe(err));
    }
  }, [client, describe, onNotify, packageId]);

  useEffect(() => {
    void load();
  }, [load]);

  const add = useCallback(async () => {
    if (!form.title.trim()) {
      return;
    }
    setBusy(true);
    try {
      await client.addContentReference(packageId, {
        title: form.title,
        author: form.author,
        url: form.url,
        publisher: form.publication,
        source_type: form.source_type as ContentReference["source_type"],
        verification_status: form.verification_status as ContentReference["verification_status"],
        notes: form.notes,
        topic_id: form.topic_id || undefined,
      });
      setForm({ ...form, title: "", author: "", url: "", publication: "", notes: "" });
      await load();
      onChanged();
      onNotify("success", t("contentReferenceAdded"));
    } catch (err) {
      onNotify("error", describe(err));
    } finally {
      setBusy(false);
    }
  }, [client, describe, form, load, onChanged, onNotify, packageId, t]);

  return (
    <section className="panel">
      <header className="panel-header">
        <h3>{t("contentReferences")}</h3>
      </header>
      {unverified > 0 ? (
        <div className="banner banner-warning" role="status">
          {t("contentUnverifiedReferences", { count: unverified })}
        </div>
      ) : null}
      <p className="setting-hint">{t("contentReferenceHint")}</p>

      <ul className="content-list">
        {items.map((reference) => (
          <li key={reference.id} className="content-list-item">
            <div>
              <strong>{reference.title}</strong>
              <p className="setting-hint">
                {[reference.author, reference.publisher].filter(Boolean).join(" · ")}
                {reference.url ? ` · ${reference.url}` : ""}
              </p>
              <p className="setting-hint">
                <span className="badge">{t(`contentVerification_${reference.verification_status}`)}</span>
                {reference.notes ? ` · ${reference.notes}` : ""}
              </p>
            </div>
            <Button
              variant="ghost"
              onClick={() =>
                void client.deleteContentReference(reference.id).then(async () => {
                  await load();
                  onChanged();
                })
              }
            >
              {t("delete")}
            </Button>
          </li>
        ))}
        {items.length === 0 ? <li className="setting-hint">{t("contentNoReferences")}</li> : null}
      </ul>

      <div className="form-grid">
        <label className="field">
          <span className="field-label">{t("contentTitle")}</span>
          <input value={form.title} onChange={(event) => setForm({ ...form, title: event.target.value })} />
        </label>
        <label className="field">
          <span className="field-label">{t("contentAuthor")}</span>
          <input value={form.author} onChange={(event) => setForm({ ...form, author: event.target.value })} />
        </label>
        <label className="field">
          <span className="field-label">{t("contentUrl")}</span>
          <input value={form.url} onChange={(event) => setForm({ ...form, url: event.target.value })} />
        </label>
        <label className="field">
          <span className="field-label">{t("contentSourceType")}</span>
          <select
            value={form.source_type}
            onChange={(event) => setForm({ ...form, source_type: event.target.value })}
          >
            {SOURCE_TYPES.map((option) => (
              <option key={option} value={option}>
                {t(`contentSourceType_${option}`)}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          <span className="field-label">{t("contentVerification")}</span>
          <select
            value={form.verification_status}
            onChange={(event) => setForm({ ...form, verification_status: event.target.value })}
          >
            {VERIFICATION.map((option) => (
              <option key={option} value={option}>
                {t(`contentVerification_${option}`)}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          <span className="field-label">{t("contentTopic")}</span>
          <select
            value={form.topic_id}
            onChange={(event) => setForm({ ...form, topic_id: event.target.value })}
          >
            <option value="">{t("contentAllTopics")}</option>
            {topics.map((topic) => (
              <option key={topic.topic_id} value={topic.topic_id}>
                {topic.title}
              </option>
            ))}
          </select>
        </label>
      </div>
      <label className="field">
        <span className="field-label">{t("contentNotes")}</span>
        <textarea
          rows={2}
          value={form.notes}
          onChange={(event) => setForm({ ...form, notes: event.target.value })}
        />
      </label>
      <Button variant="secondary" onClick={() => void add()} disabled={busy}>
        {t("contentAddReference")}
      </Button>
    </section>
  );
}
