import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type {
  ContentPackageDetail,
  ContentSessionSummary,
  GenerationJob,
  GenerationStartRequest,
} from "@aps/contracts";

import { ApiError, type ApiClient } from "../../api/client";
import { translate, type Locale } from "../../i18n";
import { Button } from "../ui/Button";

const SCOPES = [
  "program",
  "day",
  "session",
  "topic",
  "objectives",
  "guide",
  "learner_materials",
  "assessment",
] as const;

const DEPTHS = ["concise", "standard", "detailed", "comprehensive"] as const;

const SECTIONS = [
  "introduction",
  "prerequisites",
  "key_concepts",
  "detailed_explanation",
  "procedures",
  "common_mistakes",
  "best_practices",
  "discussion_questions",
  "key_takeaways",
  "summary",
] as const;

export interface GenerationPanelProps {
  client: ApiClient;
  locale: Locale;
  packageId: string;
  detail: ContentPackageDetail;
  onNotify: (tone: "success" | "error", message: string) => void;
  onChanged: () => void;
}

function sessionOptions(detail: ContentPackageDetail): ContentSessionSummary[] {
  return (detail.days ?? []).flatMap((day) => day.sessions ?? []);
}

export function GenerationPanel({
  client,
  locale,
  packageId,
  detail,
  onNotify,
  onChanged,
}: GenerationPanelProps) {
  const t = useCallback(
    (key: string, values?: Record<string, string | number>) => translate(locale, key, values),
    [locale],
  );
  const [scope, setScope] = useState<(typeof SCOPES)[number]>("session");
  const [target, setTarget] = useState("");
  const [depth, setDepth] = useState(detail.content_depth ?? "comprehensive");
  const [force, setForce] = useState(false);
  const [sections, setSections] = useState<string[]>([]);
  const [jobs, setJobs] = useState<GenerationJob[]>([]);
  const [busy, setBusy] = useState(false);

  const sessions = useMemo(() => sessionOptions(detail), [detail]);
  const topics = useMemo(
    () => sessions.flatMap((session) => session.topics ?? []),
    [sessions],
  );

  const describe = useCallback(
    (err: unknown) =>
      err instanceof ApiError
        ? err.isNetworkError
          ? t("networkError")
          : err.message
        : t("contentActionFailed"),
    [t],
  );

  const onChangedRef = useRef(onChanged);
  useEffect(() => {
    onChangedRef.current = onChanged;
  }, [onChanged]);
  const reported = useRef(new Set<string>());

  const loadJobs = useCallback(async () => {
    try {
      const items = await client.listContentJobs(packageId, 8);
      setJobs(items);
      const fresh = items.filter(
        (job) => job.status === "completed" && !reported.current.has(job.id),
      );
      if (fresh.length > 0) {
        fresh.forEach((job) => reported.current.add(job.id));
        onChangedRef.current();
      }
    } catch {
      // A stale job list is not worth an error banner.
    }
  }, [client, packageId]);

  useEffect(() => {
    void loadJobs();
  }, [loadJobs]);

  const running = jobs.some((job) => job.status === "queued" || job.status === "running");
  useEffect(() => {
    if (!running) {
      return;
    }
    const timer = window.setInterval(() => void loadJobs(), 1500);
    return () => window.clearInterval(timer);
  }, [loadJobs, running]);

  const targets = useMemo(() => {
    switch (scope) {
      case "day":
        return (detail.days ?? []).map((day) => ({
          id: day.id,
          label: `${t("contentDay")} ${day.day_number}`,
        }));
      case "session":
      case "guide":
      case "learner_materials":
      case "assessment":
        return sessions.map((session) => ({ id: session.id, label: session.title }));
      case "topic":
      case "objectives":
        return topics.map((topic) => ({ id: topic.topic_id, label: topic.title }));
      default:
        return [];
    }
  }, [detail.days, scope, sessions, t, topics]);

  useEffect(() => {
    setTarget(targets[0]?.id ?? "");
  }, [targets]);

  const start = useCallback(async () => {
    setBusy(true);
    try {
      const payload: GenerationStartRequest = { scope, depth, force };
      if (targets.length > 0) {
        payload.scope_id = target;
      }
      if (scope === "topic" && sections.length > 0) {
        payload.regenerate_sections = sections;
      }
      const job = await client.startContentGeneration(packageId, payload);
      onNotify("success", t("contentJobStarted"));
      setJobs((current) => [job, ...current]);
    } catch (err) {
      onNotify("error", describe(err));
    } finally {
      setBusy(false);
    }
  }, [client, depth, describe, force, onNotify, packageId, scope, sections, t, target, targets.length]);

  const cancel = useCallback(
    async (job: GenerationJob) => {
      try {
        const updated = await client.cancelContentJob(job.id);
        setJobs((current) => current.map((item) => (item.id === updated.id ? updated : item)));
      } catch (err) {
        onNotify("error", describe(err));
      }
    },
    [client, describe, onNotify],
  );

  return (
    <section className="panel" aria-labelledby="content-generation-heading">
      <header className="panel-header">
        <h3 id="content-generation-heading">{t("contentGenerateTitle")}</h3>
      </header>
      <p className="setting-hint">{t("contentGenerateHint")}</p>

      <div className="form-grid">
        <label className="field">
          <span className="field-label">{t("contentScope")}</span>
          <select value={scope} onChange={(event) => setScope(event.target.value as typeof scope)}>
            {SCOPES.map((option) => (
              <option key={option} value={option}>
                {t(`contentScope_${option}`)}
              </option>
            ))}
          </select>
        </label>
        {targets.length > 0 ? (
          <label className="field">
            <span className="field-label">{t("contentTarget")}</span>
            <select value={target} onChange={(event) => setTarget(event.target.value)}>
              {targets.map((option) => (
                <option key={option.id} value={option.id}>
                  {option.label}
                </option>
              ))}
            </select>
          </label>
        ) : null}
        <label className="field">
          <span className="field-label">{t("contentDepth")}</span>
          <select value={depth} onChange={(event) => setDepth(event.target.value as typeof depth)}>
            {DEPTHS.map((option) => (
              <option key={option} value={option}>
                {t(`contentDepth_${option}`)}
              </option>
            ))}
          </select>
        </label>
        <label className="checkbox-field">
          <input
            type="checkbox"
            checked={force}
            onChange={(event) => setForce(event.target.checked)}
          />
          <span>{t("contentForce")}</span>
        </label>
      </div>

      {scope === "topic" ? (
        <fieldset className="content-sections-picker">
          <legend>{t("contentRegenerateSections")}</legend>
          {SECTIONS.map((section) => (
            <label key={section} className="checkbox-field">
              <input
                type="checkbox"
                checked={sections.includes(section)}
                onChange={(event) =>
                  setSections((current) =>
                    event.target.checked
                      ? [...current, section]
                      : current.filter((item) => item !== section),
                  )
                }
              />
              <span>{t(`contentSection_${section}`)}</span>
            </label>
          ))}
        </fieldset>
      ) : null}

      <div className="ai-actions">
        <Button variant="primary" onClick={() => void start()} disabled={busy || running}>
          {t("contentGenerate")}
        </Button>
      </div>

      <ul className="ai-list" data-testid="content-job-list">
        {jobs.map((job) => (
          <li key={job.id} className="ai-list-item">
            <div>
              <strong>
                {t(`contentScope_${job.scope}`)} · {job.status}
              </strong>
              <p className="setting-hint">
                {job.status === "failed" && job.error_message
                  ? job.error_message
                  : job.message || job.result_summary || "—"}
                {job.error_code ? ` · ${job.error_code}` : ""}
              </p>
            </div>
            <div className="ai-actions">
              <span className="status-text">{job.progress}%</span>
              {job.status === "running" || job.status === "queued" ? (
                <Button variant="ghost" onClick={() => void cancel(job)}>
                  {t("cancel")}
                </Button>
              ) : null}
            </div>
          </li>
        ))}
        {jobs.length === 0 ? <li className="setting-hint">{t("contentNoJobs")}</li> : null}
      </ul>
    </section>
  );
}
