import { useCallback, useEffect, useState } from "react";
import type {
  ActivityTimeCheck,
  ContentActivity,
  ContentPackageDetail,
} from "@aps/contracts";

import { ApiError, type ApiClient } from "../../api/client";
import { translate, type Locale } from "../../i18n";
import { Button } from "../ui/Button";

const KINDS = [
  "individual_exercise",
  "group_activity",
  "discussion",
  "case_study",
  "role_play",
  "simulation",
  "quiz",
  "reflection",
  "homework",
] as const;
const FORMATS = ["individual", "pair", "group", "plenary"] as const;

export interface ActivityPanelProps {
  client: ApiClient;
  locale: Locale;
  packageId: string;
  detail: ContentPackageDetail;
  onNotify: (tone: "success" | "error", message: string) => void;
  onChanged: () => void;
}

export function ActivityPanel({
  client,
  locale,
  packageId,
  detail,
  onNotify,
  onChanged,
}: ActivityPanelProps) {
  const t = useCallback(
    (key: string, values?: Record<string, string | number>) => translate(locale, key, values),
    [locale],
  );
  const sessions = (detail.days ?? []).flatMap((day) => day.sessions ?? []);
  const [sessionId, setSessionId] = useState(sessions[0]?.id ?? "");
  const [items, setItems] = useState<ContentActivity[]>([]);
  const [check, setCheck] = useState<ActivityTimeCheck | null>(null);
  const [busy, setBusy] = useState(false);
  const [form, setForm] = useState({
    title: "",
    kind: "individual_exercise",
    format: "individual",
    group_size: "",
    duration_minutes: 20,
    purpose: "",
    instructions: "",
    expected_output: "",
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
    if (!sessionId) {
      return;
    }
    try {
      const [activities, timeCheck] = await Promise.all([
        client.listContentActivities(packageId, sessionId),
        client.contentTimeCheck(packageId, sessionId),
      ]);
      setItems(activities);
      setCheck(timeCheck);
    } catch (err) {
      onNotify("error", describe(err));
    }
  }, [client, describe, onNotify, packageId, sessionId]);

  useEffect(() => {
    void load();
  }, [load]);

  const add = useCallback(async () => {
    if (!form.title.trim()) {
      return;
    }
    setBusy(true);
    try {
      await client.addContentActivity(packageId, {
        session_id: sessionId,
        title: form.title,
        kind: form.kind as ContentActivity["kind"],
        format: form.format as ContentActivity["format"],
        group_size: form.group_size,
        duration_minutes: Number(form.duration_minutes) || 0,
        purpose: form.purpose,
        instructions: form.instructions,
        expected_output: form.expected_output,
      });
      setForm({ ...form, title: "", purpose: "", instructions: "", expected_output: "" });
      await load();
      onChanged();
      onNotify("success", t("contentActivityAdded"));
    } catch (err) {
      onNotify("error", describe(err));
    } finally {
      setBusy(false);
    }
  }, [client, describe, form, load, onChanged, onNotify, packageId, sessionId, t]);

  return (
    <section className="panel">
      <header className="panel-header">
        <h3>{t("contentActivities")}</h3>
      </header>

      <label className="field">
        <span className="field-label">{t("contentSession")}</span>
        <select value={sessionId} onChange={(event) => setSessionId(event.target.value)}>
          {sessions.map((session) => (
            <option key={session.id} value={session.id}>
              {session.title}
            </option>
          ))}
        </select>
      </label>

      {check ? (
        <div
          className={`banner ${check.overallocated ? "banner-warning" : "banner-info"}`}
          data-testid="content-time-check"
        >
          <span>
            {t("contentTimeCheck", {
              used: check.activity_minutes,
              total: check.session_minutes,
            })}
            {check.overallocated
              ? ` · ${t("contentOverallocated", { minutes: check.overallocated_minutes ?? 0 })}`
              : ""}
          </span>
        </div>
      ) : null}

      <ul className="content-list">
        {items.map((activity) => (
          <li key={activity.id} className="content-list-item">
            <div>
              <strong>{activity.title}</strong>
              <p className="setting-hint">
                {activity.kind} · {activity.format} · {activity.duration_minutes} min
                {activity.group_size ? ` · ${activity.group_size}` : ""}
              </p>
            </div>
            <Button
              variant="ghost"
              onClick={() =>
                void client.deleteContentActivity(activity.id).then(async () => {
                  await load();
                  onChanged();
                })
              }
            >
              {t("delete")}
            </Button>
          </li>
        ))}
        {items.length === 0 ? <li className="setting-hint">{t("contentNoActivities")}</li> : null}
      </ul>

      <div className="form-grid">
        <label className="field">
          <span className="field-label">{t("contentTitle")}</span>
          <input value={form.title} onChange={(event) => setForm({ ...form, title: event.target.value })} />
        </label>
        <label className="field">
          <span className="field-label">{t("contentActivityKind")}</span>
          <select value={form.kind} onChange={(event) => setForm({ ...form, kind: event.target.value })}>
            {KINDS.map((kind) => (
              <option key={kind} value={kind}>
                {t(`contentActivityKind_${kind}`)}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          <span className="field-label">{t("contentFormat")}</span>
          <select
            value={form.format}
            onChange={(event) => setForm({ ...form, format: event.target.value })}
          >
            {FORMATS.map((format) => (
              <option key={format} value={format}>
                {t(`contentFormat_${format}`)}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          <span className="field-label">{t("contentDuration")}</span>
          <input
            type="number"
            min={0}
            value={form.duration_minutes}
            onChange={(event) =>
              setForm({ ...form, duration_minutes: Number(event.target.value) })
            }
          />
        </label>
        {form.format === "group" || form.format === "pair" ? (
          <label className="field">
            <span className="field-label">{t("contentGroupSize")}</span>
            <input
              value={form.group_size}
              onChange={(event) => setForm({ ...form, group_size: event.target.value })}
              placeholder={t("contentGroupSizeHint")}
            />
          </label>
        ) : null}
      </div>
      <label className="field">
        <span className="field-label">{t("contentPurpose")}</span>
        <textarea
          rows={2}
          value={form.purpose}
          onChange={(event) => setForm({ ...form, purpose: event.target.value })}
        />
      </label>
      <label className="field">
        <span className="field-label">{t("contentInstructions")}</span>
        <textarea
          rows={3}
          value={form.instructions}
          onChange={(event) => setForm({ ...form, instructions: event.target.value })}
        />
      </label>
      <Button variant="secondary" onClick={() => void add()} disabled={busy}>
        {t("contentAddActivity")}
      </Button>
    </section>
  );
}
