import { useCallback, useEffect, useMemo, useState } from "react";
import type {
  GlossaryEntry,
  PresentationDetail,
  PresentationEditEvent,
  PresentationQualityFinding,
  Project,
  QualityApproval,
  QualityDashboard,
  QualityException,
  QualityFindingEvent,
  QualityReadiness,
  QualityReportPreview,
  QualityReportRecord,
  QualityReviewRun,
  QualityRules,
  QualityVersionComparison,
} from "@aps/contracts";

import { ApiError, type ApiClient } from "../../api/client";
import { translate, type Locale } from "../../i18n";
import { Button } from "../ui/Button";

const CATEGORIES = [
  "content",
  "language",
  "visual",
  "data",
  "notes",
  "references",
  "direction",
  "integrity",
] as const;
const SEVERITIES = ["CRITICAL", "MAJOR", "MINOR", "SUGGESTION"] as const;
const FINDING_STATUSES = [
  "OPEN",
  "IN_PROGRESS",
  "RESOLVED",
  "REJECTED",
  "ACCEPTED_WITH_JUSTIFICATION",
] as const;
type Category = (typeof CATEGORIES)[number];
type Tab =
  | "overview"
  | "findings"
  | "review"
  | "glossary"
  | "settings"
  | "approval"
  | "report"
  | "history";

export interface QualityViewProps {
  client: ApiClient;
  locale: Locale;
  onNotify: (tone: "success" | "error", message: string) => void;
  projectId?: string;
}

export function QualityView({ client, locale, onNotify, projectId }: QualityViewProps) {
  const t = useCallback(
    (key: string, values?: Record<string, string | number>) => translate(locale, key, values),
    [locale],
  );
  const [projects, setProjects] = useState<Project[]>([]);
  const [activeProject, setActiveProject] = useState(projectId ?? "");
  const [presentations, setPresentations] = useState<PresentationDetail[]>([]);
  const [presentationId, setPresentationId] = useState("");
  const [detail, setDetail] = useState<PresentationDetail | null>(null);
  const [dashboard, setDashboard] = useState<QualityDashboard | null>(null);
  const [readiness, setReadiness] = useState<QualityReadiness | null>(null);
  const [findings, setFindings] = useState<PresentationQualityFinding[]>([]);
  const [runs, setRuns] = useState<QualityReviewRun[]>([]);
  const [glossary, setGlossary] = useState<GlossaryEntry[]>([]);
  const [approvals, setApprovals] = useState<QualityApproval[]>([]);
  const [approvalExceptions, setApprovalExceptions] = useState<QualityException[]>([]);
  const [reports, setReports] = useState<QualityReportRecord[]>([]);
  const [edits, setEdits] = useState<PresentationEditEvent[]>([]);
  const [preview, setPreview] = useState<QualityReportPreview | null>(null);
  const [comparison, setComparison] = useState<QualityVersionComparison | null>(null);
  const [events, setEvents] = useState<QualityFindingEvent[]>([]);
  const [rules, setRules] = useState<QualityRules | null>(null);
  const [tab, setTab] = useState<Tab>("overview");
  const [category, setCategory] = useState<Category | "all">("all");
  const [severity, setSeverity] = useState("");
  const [status, setStatus] = useState("");
  const [search, setSearch] = useState("");
  const [selectedFindingId, setSelectedFindingId] = useState("");
  const [reviewSlideId, setReviewSlideId] = useState("");
  const [resolutionNote, setResolutionNote] = useState("");
  const [resolutionStatus, setResolutionStatus] =
    useState<(typeof FINDING_STATUSES)[number]>("RESOLVED");
  const [exceptionNotes, setExceptionNotes] = useState<Record<string, string>>({});
  const [glossaryTerm, setGlossaryTerm] = useState("");
  const [glossaryPreferred, setGlossaryPreferred] = useState("");
  const [glossaryLanguage, setGlossaryLanguage] = useState<"en" | "ar" | "mixed">("en");
  const [fromVersion, setFromVersion] = useState("1");
  const [toVersion, setToVersion] = useState("1");
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const selectedFinding = useMemo(
    () => findings.find((finding) => finding.id === selectedFindingId) ?? null,
    [findings, selectedFindingId],
  );

  const describe = useCallback(
    (err: unknown) =>
      err instanceof ApiError
        ? err.isNetworkError
          ? t("networkError")
          : err.message
        : err instanceof Error
          ? err.message
          : t("qualityActionFailed"),
    [t],
  );

  const run = useCallback(
    async <T,>(action: () => Promise<T>, message?: string): Promise<T | null> => {
      setBusy(true);
      setError(null);
      try {
        const result = await action();
        if (message) onNotify("success", message);
        return result;
      } catch (err) {
        const text = describe(err);
        setError(text);
        onNotify("error", text);
        return null;
      } finally {
        setBusy(false);
      }
    },
    [describe, onNotify],
  );

  const loadQuality = useCallback(
    async (id: string) => {
      const loaded = await run(() => client.getPresentation(id));
      if (!loaded) return;
      setDetail(loaded);
      setPresentationId(id);
      setReviewSlideId((current) => current || loaded.slides?.[0]?.id || "");
      const [dash, ready, findingList, runList, glossaryList, approvalList, reportList, editList] =
        await Promise.all([
          client.getQualityDashboard(id),
          client.getQualityReadiness(id),
          client.listQualityFindings(id, {
            category: category === "all" ? undefined : category,
            severity: severity || undefined,
            status: status || undefined,
            search: search || undefined,
            limit: 500,
          }),
          client.listQualityReviews(id, 20),
          client.listGlossary(id),
          client.listQualityApprovals(id),
          client.listQualityReports(id),
          client.listPresentationEdits(id, 50),
        ]);
      setDashboard(dash);
      setReadiness(ready);
      setFindings(findingList.items ?? []);
      setRuns(runList.items ?? []);
      setGlossary(glossaryList.items ?? []);
      setApprovals(approvalList.items ?? []);
      setApprovalExceptions(approvalList.exceptions ?? []);
      setReports(reportList.items ?? []);
      setEdits(editList.items ?? []);
      setPreview(await client.previewQualityReport(id, dash.latest_run_id ?? undefined));
      setFromVersion(String(Math.max(1, (loaded.current_version ?? 1) - 1)));
      setToVersion(String(loaded.current_version ?? 1));
      const first = findingList.items?.[0];
      if (first) {
        setSelectedFindingId(first.id);
        setResolutionStatus(first.status ?? "OPEN");
        setResolutionNote(first.resolution_note ?? "");
      } else {
        setSelectedFindingId("");
      }
    },
    [category, client, run, search, severity, status],
  );

  useEffect(() => {
    void run(async () => {
      const listing = await client.listProjects({ limit: 200 });
      setProjects(listing.items);
      setActiveProject((current) => current || listing.items[0]?.id || "");
      return listing;
    }).finally(() => setLoading(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [client]);

  useEffect(() => {
    if (projectId) setActiveProject(projectId);
  }, [projectId]);

  useEffect(() => {
    if (!activeProject) return;
    void run(async () => {
      const listing = await client.listPresentations(activeProject, true);
      const decks = await Promise.all(listing.items.map((item) => client.getPresentation(item.id)));
      setPresentations(decks);
      const current = decks.find((item) => item.id === presentationId) ?? decks[0];
      if (current) await loadQuality(current.id);
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeProject, client]);

  useEffect(() => {
    if (!presentationId) return;
    void run(async () => {
      const [qualitySettings, findingList, previewReport] = await Promise.all([
        client.getQualitySettings(activeProject),
        client.listQualityFindings(presentationId, {
          category: category === "all" ? undefined : category,
          severity: severity || undefined,
          status: status || undefined,
          search: search || undefined,
          limit: 500,
        }),
        client.previewQualityReport(presentationId, dashboard?.latest_run_id ?? undefined),
      ]);
      setRules(qualitySettings.rules ?? null);
      setFindings(findingList.items ?? []);
      setPreview(previewReport);
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [category, severity, status, search, presentationId]);

  const refresh = useCallback(async () => {
    if (presentationId) await loadQuality(presentationId);
  }, [loadQuality, presentationId]);

  const startReview = async (scope: "full" | "slide" = "full") => {
    if (!presentationId || !detail) return;
    const slideId = reviewSlideId || detail.slides?.[0]?.id;
    const review = await run(
      () =>
        client.startQualityReview(presentationId, {
          scope,
          slide_ids: scope === "slide" && slideId ? [slideId] : [],
          categories: [],
          actor: "owner",
        }),
      t("qualityReviewComplete"),
    );
    if (review) await refresh();
  };

  const reviewCategory = async (next: Category) => {
    if (!presentationId) return;
    const review = await run(
      () =>
        client.startQualityReview(presentationId, {
          scope: "full",
          categories: [next],
          actor: "owner",
        }),
      t("qualityReviewComplete"),
    );
    if (review) {
      setCategory(next);
      await refresh();
    }
  };

  const selectFinding = async (finding: PresentationQualityFinding) => {
    setSelectedFindingId(finding.id);
    setResolutionStatus(finding.status ?? "OPEN");
    setResolutionNote(finding.resolution_note ?? "");
    const history = await run(() => client.getQualityFindingEvents(finding.id));
    if (history) setEvents(history);
  };

  const saveFinding = async () => {
    if (!selectedFinding) return;
    const updated = await run(
      () =>
        client.updateQualityFinding(selectedFinding.id, {
          status: resolutionStatus,
          reviewer: "owner",
          resolution_note: resolutionNote,
        }),
      t("qualityFindingUpdated"),
    );
    if (updated) {
      setFindings((current) => current.map((item) => (item.id === updated.id ? updated : item)));
      setSelectedFindingId(updated.id);
      await refresh();
    }
  };

  const decide = async (decision: "submit" | "approve" | "reject" | "revision_required") => {
    if (!presentationId) return;
    const blocking = readiness?.blocking_finding_ids ?? [];
    const exceptions = blocking
      .filter((id) => (exceptionNotes[id] ?? "").trim().length >= 3)
      .map((id) => ({ finding_id: id, justification: exceptionNotes[id] ?? "" }));
    if (decision === "approve" && blocking.length > exceptions.length) {
      onNotify("error", t("qualityExceptionRequired"));
      return;
    }
    const result = await run(
      () =>
        client.decideQualityApproval(presentationId, {
          decision,
          actor: "owner",
          notes: decision === "approve" ? t("qualityApprovedNote") : t("qualityDecisionNote"),
          exceptions,
        }),
      t("qualityDecisionSaved"),
    );
    if (result) {
      setApprovals(result.items ?? []);
      setApprovalExceptions(result.exceptions ?? []);
      setExceptionNotes({});
      await refresh();
    }
  };

  const saveSettings = async () => {
    if (!rules) return;
    const updated = await run(
      () => client.updateQualitySettings({ rules }, activeProject),
      t("qualitySettingsSaved"),
    );
    if (updated) {
      setRules(updated.rules ?? null);
      await refresh();
    }
  };

  const addGlossary = async () => {
    if (!activeProject || !glossaryTerm.trim() || !glossaryPreferred.trim()) return;
    const entry = await run(
      () =>
        client.createGlossary({
          project_id: activeProject,
          source_term: glossaryTerm.trim(),
          preferred_term: glossaryPreferred.trim(),
          language: glossaryLanguage,
        }),
      t("qualityTermAdded"),
    );
    if (entry) {
      setGlossary((current) => [...current, entry]);
      setGlossaryTerm("");
      setGlossaryPreferred("");
    }
  };

  const toggleGlossary = async (entry: GlossaryEntry) => {
    const updated = await run(() => client.updateGlossary(entry.id, { active: !entry.active }));
    if (updated) {
      setGlossary((current) => current.map((item) => (item.id === updated.id ? updated : item)));
    }
  };

  const removeGlossary = async (entry: GlossaryEntry) => {
    const result = await run(() => client.deleteGlossary(entry.id));
    if (result !== null) {
      setGlossary((current) => current.filter((item) => item.id !== entry.id));
    }
  };

  const generateReport = async () => {
    if (!presentationId) return;
    const record = await run(
      () => client.generateQualityReport(presentationId, dashboard?.latest_run_id ?? undefined),
      t("qualityReportGenerated"),
    );
    if (record) {
      setReports((current) => [record, ...current]);
      await refresh();
    }
  };

  const downloadReport = async (record: QualityReportRecord) => {
    const blob = await run(() => client.downloadQualityReport(record.id));
    if (!blob) return;
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = record.filename;
    anchor.click();
    URL.revokeObjectURL(url);
  };

  const undo = async () => {
    if (!presentationId) return;
    const restored = await run(
      () => client.undoPresentationEdit(presentationId),
      t("qualityUndone"),
    );
    if (restored) await refresh();
  };

  const redo = async () => {
    if (!presentationId) return;
    const restored = await run(
      () => client.redoPresentationEdit(presentationId),
      t("qualityRedone"),
    );
    if (restored) await refresh();
  };

  const compare = async () => {
    if (!presentationId) return;
    const result = await run(() =>
      client.comparePresentationVersions(presentationId, Number(fromVersion), Number(toVersion)),
    );
    if (result) setComparison(result);
  };

  const statusClass = (value: string) => `quality-status quality-status-${value.toLowerCase()}`;

  if (loading) {
    return <p className="muted">{t("qualityLoading")}</p>;
  }

  return (
    <section className="content-view quality-view">
      <div className="content-toolbar">
        <label className="content-inline-field">
          <span>{t("qualityProject")}</span>
          <select value={activeProject} onChange={(event) => setActiveProject(event.target.value)}>
            <option value="">{t("presentationSelectProject")}</option>
            {projects.map((project) => (
              <option key={project.id} value={project.id}>
                {project.name}
              </option>
            ))}
          </select>
        </label>
        <label className="content-inline-field">
          <span>{t("qualityDeck")}</span>
          <select value={presentationId} onChange={(event) => void loadQuality(event.target.value)}>
            {presentations.map((deck) => (
              <option key={deck.id} value={deck.id}>
                {deck.title}
              </option>
            ))}
          </select>
        </label>
        <Button variant="secondary" disabled={busy || !presentationId} onClick={() => void refresh()}>
          {t("qualityRefresh")}
        </Button>
      </div>

      {error ? <p className="form-error">{error}</p> : null}

      {!detail ? (
        <p className="muted">{t("qualityNoDecks")}</p>
      ) : (
        <>
          <header className="content-panel-header">
            <div>
              <h2>{detail.title}</h2>
              <p className="muted">
                {detail.theme?.name ?? detail.theme_key} · v{detail.current_version} ·{" "}
                {detail.slides?.length ?? 0} {t("presentationSlides")}
              </p>
            </div>
            <div className="quality-header-actions">
              {dashboard ? (
                <span className={statusClass(dashboard.overall_status ?? "not_reviewed")}>
                  {t(`qualityOverall_${dashboard.overall_status ?? "not_reviewed"}`)}
                </span>
              ) : null}
              {readiness ? (
                <span className={statusClass(readiness.status)}>
                  {t(`qualityApproval_${readiness.status}`)}
                </span>
              ) : null}
              <Button variant="primary" disabled={busy} onClick={() => void startReview("full")}>
                {busy ? t("qualityReviewing") : t("qualityRunReview")}
              </Button>
            </div>
          </header>

          <div className="quality-tabs" role="tablist">
            {(
              [
                "overview",
                "findings",
                "review",
                "glossary",
                "settings",
                "approval",
                "report",
                "history",
              ] as Tab[]
            ).map((item) => (
              <button
                key={item}
                type="button"
                role="tab"
                aria-selected={tab === item}
                className={tab === item ? "is-active" : ""}
                onClick={() => setTab(item)}
              >
                {t(`qualityTab_${item}`)}
              </button>
            ))}
          </div>

          {tab === "overview" ? (
            <div className="content-stack">
              <div className="quality-metrics">
                <Metric label={t("qualityChecks")} value={dashboard?.total_checks ?? 0} />
                <Metric label={t("qualityPassed")} value={dashboard?.checks_passed ?? 0} />
                <Metric label={t("qualityFailed")} value={dashboard?.checks_failed ?? 0} />
                <Metric
                  label={t("qualityCritical")}
                  value={dashboard?.critical ?? 0}
                  tone="critical"
                />
                <Metric label={t("qualityMajor")} value={dashboard?.major ?? 0} tone="major" />
                <Metric label={t("qualityMinor")} value={dashboard?.minor ?? 0} tone="minor" />
                <Metric label={t("qualitySuggestion")} value={dashboard?.suggestions ?? 0} />
                <Metric label={t("qualityStale")} value={dashboard?.stale ?? 0} />
              </div>
              <div className="quality-category-grid">
                {(dashboard?.category_statuses ?? []).map((item) => (
                  <button
                    key={item.category}
                    type="button"
                    className={`quality-category-card ${statusClass(item.status)}`}
                    onClick={() => {
                      setCategory(item.category as Category);
                      setTab("findings");
                    }}
                  >
                    <strong>{t(`qualityCategory_${item.category}`)}</strong>
                    <span>{t(`qualityOverall_${item.status}`)}</span>
                    <small>
                      {item.open_count} {t("qualityOpen")}
                    </small>
                  </button>
                ))}
              </div>
              <section>
                <h4>{t("qualityRecentRuns")}</h4>
                {runs.length === 0 ? <p className="muted">{t("qualityNoRuns")}</p> : null}
                <ul className="content-list">
                  {runs.map((item) => (
                    <li key={item.id} className="content-list-item">
                      <div>
                        <strong>
                          v{item.version} · {item.scope} · {item.status}
                        </strong>
                        <p className="muted">
                          {item.checks_total} {t("qualityChecks")} · {item.critical_count} critical ·{" "}
                          {item.completed_at ?? item.created_at}
                        </p>
                      </div>
                    </li>
                  ))}
                </ul>
              </section>
            </div>
          ) : null}

          {tab === "findings" ? (
            <div className="quality-findings-layout">
              <div className="content-stack">
                <div className="content-toolbar">
                  <label className="content-inline-field">
                    <span>{t("qualityCategory")}</span>
                    <select
                      value={category}
                      onChange={(event) => setCategory(event.target.value as Category | "all")}
                    >
                      <option value="all">{t("qualityAll")}</option>
                      {CATEGORIES.map((item) => (
                        <option key={item} value={item}>
                          {t(`qualityCategory_${item}`)}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label className="content-inline-field">
                    <span>{t("qualitySeverity")}</span>
                    <select value={severity} onChange={(event) => setSeverity(event.target.value)}>
                      <option value="">{t("qualityAll")}</option>
                      {SEVERITIES.map((item) => (
                        <option key={item} value={item}>
                          {item}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label className="content-inline-field">
                    <span>{t("qualityStatus")}</span>
                    <select value={status} onChange={(event) => setStatus(event.target.value)}>
                      <option value="">{t("qualityAll")}</option>
                      {FINDING_STATUSES.map((item) => (
                        <option key={item} value={item}>
                          {item}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label className="content-inline-field">
                    <span>{t("qualitySearch")}</span>
                    <input value={search} onChange={(event) => setSearch(event.target.value)} />
                  </label>
                </div>
                {findings.length === 0 ? (
                  <p className="muted">{t("qualityNoFindings")}</p>
                ) : (
                  <ul className="quality-finding-list">
                    {findings.map((finding) => (
                      <li key={finding.id}>
                        <button
                          type="button"
                          className={`quality-finding${finding.id === selectedFindingId ? " is-active" : ""}`}
                          onClick={() => void selectFinding(finding)}
                        >
                          <span
                            className={`quality-severity quality-severity-${finding.severity.toLowerCase()}`}
                          >
                            {finding.severity}
                          </span>
                          <span>
                            <strong>{finding.title}</strong>
                            <small>
                              {t(`qualityCategory_${finding.category}`)} · {finding.status} ·{" "}
                              {finding.code}
                            </small>
                          </span>
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
              </div>

              <div className="quality-finding-detail">
                {selectedFinding ? (
                  <>
                    <h3>{selectedFinding.title}</h3>
                    <p className="muted">
                      {selectedFinding.severity} · {selectedFinding.category} ·{" "}
                      {selectedFinding.detection_method} · {selectedFinding.confidence}
                    </p>
                    <p>
                      <strong>{t("qualityEvidence")}:</strong>{" "}
                      {selectedFinding.description || "—"}
                    </p>
                    <p>
                      <strong>{t("qualityReason")}:</strong> {selectedFinding.reason || "—"}
                    </p>
                    <p>
                      <strong>{t("qualityRecommendation")}:</strong>{" "}
                      {selectedFinding.recommendation || "—"}
                    </p>
                    <label className="content-inline-field">
                      <span>{t("qualityStatus")}</span>
                      <select
                        value={resolutionStatus}
                        onChange={(event) =>
                          setResolutionStatus(
                            event.target.value as (typeof FINDING_STATUSES)[number],
                          )
                        }
                      >
                        {FINDING_STATUSES.map((item) => (
                          <option key={item} value={item}>
                            {item}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label className="content-inline-field">
                      <span>{t("qualityResolutionNote")}</span>
                      <textarea
                        rows={3}
                        value={resolutionNote}
                        onChange={(event) => setResolutionNote(event.target.value)}
                      />
                    </label>
                    <Button variant="primary" disabled={busy} onClick={() => void saveFinding()}>
                      {t("qualitySaveFinding")}
                    </Button>
                    <h4>{t("qualityEvents")}</h4>
                    <ul className="quality-event-list">
                      {events.map((event) => (
                        <li key={event.id}>
                          <strong>{event.action}</strong> {event.from_status ?? ""} →{" "}
                          {event.to_status ?? ""}
                          <span className="muted">
                            {" "}
                            · {event.actor} · {event.created_at}
                          </span>
                          {event.note ? <p>{event.note}</p> : null}
                        </li>
                      ))}
                    </ul>
                  </>
                ) : (
                  <p className="muted">{t("qualitySelectFinding")}</p>
                )}
              </div>
            </div>
          ) : null}

          {tab === "review" ? (
            <div className="content-stack">
              <p className="muted">{t("qualityReviewHint")}</p>
              <label className="content-inline-field">
                <span>{t("qualitySelectSlide")}</span>
                <select
                  value={reviewSlideId}
                  onChange={(event) => setReviewSlideId(event.target.value)}
                >
                  {(detail.slides ?? []).map((slide, index) => (
                    <option key={slide.id} value={slide.id}>
                      {index + 1}. {slide.title || t("presentationUntitled")}
                    </option>
                  ))}
                </select>
              </label>
              <div className="quality-category-grid">
                {CATEGORIES.map((item) => {
                  const state = dashboard?.category_statuses?.find(
                    (entry) => entry.category === item,
                  );
                  return (
                    <div
                      key={item}
                      className={`quality-category-card ${statusClass(
                        state?.status ?? "not_reviewed",
                      )}`}
                    >
                      <strong>{t(`qualityCategory_${item}`)}</strong>
                      <span>{t(`qualityOverall_${state?.status ?? "not_reviewed"}`)}</span>
                      <small>
                        {state?.open_count ?? 0} {t("qualityOpen")}
                      </small>
                      <Button
                        variant="secondary"
                        disabled={busy}
                        onClick={() => void reviewCategory(item)}
                      >
                        {t("qualityReviewCategory")}
                      </Button>
                    </div>
                  );
                })}
              </div>
              <div className="content-toolbar">
                <Button variant="secondary" disabled={busy} onClick={() => void startReview("slide")}>
                  {t("qualityRecheckSlide")}
                </Button>
                <Button variant="primary" disabled={busy} onClick={() => void startReview("full")}>
                  {t("qualityRunReview")}
                </Button>
              </div>
            </div>
          ) : null}

          {tab === "glossary" ? (
            <div className="content-stack">
              <p className="muted">{t("qualityGlossaryHint")}</p>
              <div className="content-toolbar">
                <label className="content-inline-field">
                  <span>{t("qualitySourceTerm")}</span>
                  <input
                    value={glossaryTerm}
                    onChange={(event) => setGlossaryTerm(event.target.value)}
                  />
                </label>
                <label className="content-inline-field">
                  <span>{t("qualityPreferredTerm")}</span>
                  <input
                    value={glossaryPreferred}
                    onChange={(event) => setGlossaryPreferred(event.target.value)}
                  />
                </label>
                <label className="content-inline-field">
                  <span>{t("qualityLanguage")}</span>
                  <select
                    value={glossaryLanguage}
                    onChange={(event) =>
                      setGlossaryLanguage(event.target.value as "en" | "ar" | "mixed")
                    }
                  >
                    <option value="en">en</option>
                    <option value="ar">ar</option>
                    <option value="mixed">mixed</option>
                  </select>
                </label>
                <Button variant="primary" disabled={busy} onClick={() => void addGlossary()}>
                  {t("qualityAddTerm")}
                </Button>
              </div>
              <ul className="content-list">
                {glossary.map((entry) => (
                  <li key={entry.id} className="content-list-item">
                    <div>
                      <strong>
                        {entry.source_term} → {entry.preferred_term}
                      </strong>
                      <p className="muted">
                        {entry.language} · {entry.active ? t("qualityActive") : t("qualityInactive")}
                        {entry.notes ? ` · ${entry.notes}` : ""}
                      </p>
                    </div>
                    <div className="content-toolbar">
                      <Button variant="secondary" onClick={() => void toggleGlossary(entry)}>
                        {entry.active ? t("qualityDisable") : t("qualityEnable")}
                      </Button>
                      <Button variant="danger" onClick={() => void removeGlossary(entry)}>
                        {t("presentationDelete")}
                      </Button>
                    </div>
                  </li>
                ))}
              </ul>
            </div>
          ) : null}

          {tab === "settings" && rules ? (
            <div className="content-stack quality-settings">
              <div className="quality-settings-grid">
                <NumberField
                  label={t("qualityMaxBullets")}
                  value={rules.max_bullets ?? 0}
                  onChange={(value) => setRules({ ...rules, max_bullets: value })}
                />
                <NumberField
                  label={t("qualityMaxChars")}
                  value={rules.max_chars_per_bullet ?? 0}
                  onChange={(value) => setRules({ ...rules, max_chars_per_bullet: value })}
                />
                <NumberField
                  label={t("qualityMaxText")}
                  value={rules.max_text_chars_per_slide ?? 0}
                  onChange={(value) => setRules({ ...rules, max_text_chars_per_slide: value })}
                />
                <NumberField
                  label={t("qualityMaxElements")}
                  value={rules.max_elements_per_slide ?? 0}
                  onChange={(value) => setRules({ ...rules, max_elements_per_slide: value })}
                />
                <NumberField
                  label={t("qualityMinFont")}
                  value={rules.min_font_pt ?? 0}
                  step={0.5}
                  onChange={(value) => setRules({ ...rules, min_font_pt: value })}
                />
                <NumberField
                  label={t("qualityMinContrast")}
                  value={rules.min_contrast_ratio ?? 0}
                  step={0.5}
                  onChange={(value) => setRules({ ...rules, min_contrast_ratio: value })}
                />
              </div>
              <div className="quality-toggle-grid">
                {(
                  [
                    ["require_notes", "qualityRequireNotes"],
                    ["require_objectives_slide", "qualityRequireObjectives"],
                    ["require_summary_slide", "qualityRequireSummary"],
                    ["require_references", "qualityRequireReferences"],
                    ["require_pptx", "qualityRequirePptx"],
                    ["require_pdf", "qualityRequirePdf"],
                    ["major_blocks_approval", "qualityMajorBlocks"],
                    ["allow_major_exceptions", "qualityAllowExceptions"],
                    ["ai_review_enabled", "qualityAiReview"],
                  ] as Array<[keyof QualityRules, string]>
                ).map(([key, label]) => (
                  <label key={key} className="quality-toggle">
                    <input
                      type="checkbox"
                      checked={Boolean(rules[key])}
                      onChange={(event) => setRules({ ...rules, [key]: event.target.checked })}
                    />
                    <span>{t(label)}</span>
                  </label>
                ))}
              </div>
              <Button variant="primary" disabled={busy} onClick={() => void saveSettings()}>
                {t("qualitySaveSettings")}
              </Button>
            </div>
          ) : null}

          {tab === "approval" ? (
            <div className="content-stack">
              {readiness ? (
                <>
                  <div className="quality-readiness">
                    <strong>{t("qualityReadiness")}</strong>
                    <span className={statusClass(readiness.status)}>
                      {t(`qualityApproval_${readiness.status}`)}
                    </span>
                    <p className="muted">
                      {t("qualityReadinessMeta", {
                        version: readiness.current_version ?? 1,
                        run: readiness.latest_run_version ?? "—",
                      })}
                    </p>
                    {(readiness.reasons ?? []).length ? (
                      <ul className="presentation-warnings">
                        {(readiness.reasons ?? []).map((reason) => (
                          <li key={reason}>{reason}</li>
                        ))}
                      </ul>
                    ) : null}
                  </div>
                  <div className="content-toolbar">
                    <Button
                      variant="secondary"
                      disabled={busy || !readiness.can_submit}
                      onClick={() => void decide("submit")}
                    >
                      {t("qualitySubmit")}
                    </Button>
                    <Button variant="primary" disabled={busy} onClick={() => void decide("approve")}>
                      {t("qualityApprove")}
                    </Button>
                    <Button
                      variant="secondary"
                      disabled={busy}
                      onClick={() => void decide("revision_required")}
                    >
                      {t("qualityRequestRevision")}
                    </Button>
                    <Button variant="danger" disabled={busy} onClick={() => void decide("reject")}>
                      {t("qualityRejectDeck")}
                    </Button>
                  </div>
                  {(readiness.blocking_finding_ids ?? []).length ? (
                    <section>
                      <h4>{t("qualityBlockingFindings")}</h4>
                      <ul className="content-list">
                        {(readiness.blocking_finding_ids ?? []).map((findingId) => {
                          const finding = findings.find((item) => item.id === findingId);
                          return (
                            <li key={findingId} className="content-list-item quality-blocking">
                              <div>
                                <strong>{finding?.title ?? findingId}</strong>
                                <p className="muted">
                                  {finding?.severity} · {finding?.recommendation ?? ""}
                                </p>
                              </div>
                              {finding?.severity === "MAJOR" ? (
                                <label className="content-inline-field">
                                  <span>{t("qualityExceptionJustification")}</span>
                                  <input
                                    value={exceptionNotes[findingId] ?? ""}
                                    onChange={(event) =>
                                      setExceptionNotes((current) => ({
                                        ...current,
                                        [findingId]: event.target.value,
                                      }))
                                    }
                                  />
                                </label>
                              ) : null}
                            </li>
                          );
                        })}
                      </ul>
                    </section>
                  ) : null}
                  <section>
                    <h4>{t("qualityApprovalHistory")}</h4>
                    {approvals.length === 0 ? (
                      <p className="muted">{t("qualityNoApprovals")}</p>
                    ) : null}
                    <ul className="content-list">
                      {approvals.map((approval) => (
                        <li key={approval.id} className="content-list-item">
                          <div>
                            <strong>
                              {approval.decision} · v{approval.version}
                            </strong>
                            <p className="muted">
                              {approval.actor} · {approval.created_at}
                              {approval.notes ? ` · ${approval.notes}` : ""}
                            </p>
                            {approvalExceptions.filter(
                              (exception) => exception.approval_id === approval.id,
                            ).length ? (
                              <ul className="presentation-warnings">
                                {approvalExceptions
                                  .filter((exception) => exception.approval_id === approval.id)
                                  .map((exception) => {
                                    const finding = findings.find(
                                      (item) => item.id === exception.finding_id,
                                    );
                                    return (
                                      <li key={exception.id}>
                                        {t("qualityExceptionFor", {
                                          finding: finding?.title ?? exception.finding_id,
                                        })}{" "}
                                        — {exception.justification}
                                      </li>
                                    );
                                  })}
                              </ul>
                            ) : null}
                          </div>
                        </li>
                      ))}
                    </ul>
                  </section>
                </>
              ) : (
                <p className="muted">{t("qualityRunFirst")}</p>
              )}
            </div>
          ) : null}

          {tab === "report" ? (
            <div className="content-stack">
              <div className="content-toolbar">
                <Button
                  variant="primary"
                  disabled={busy || !dashboard?.latest_run_id}
                  onClick={() => void generateReport()}
                >
                  {t("qualityGenerateReport")}
                </Button>
                <Button
                  variant="secondary"
                  disabled={busy || reports.length === 0}
                  onClick={() => reports[0] && void downloadReport(reports[0])}
                >
                  {t("qualityDownloadReport")}
                </Button>
              </div>
              {preview ? (
                <div className="quality-report-preview">
                  <h3>{preview.title}</h3>
                  <p className="muted">
                    {preview.project_name} · v{preview.version} · {preview.scope} ·{" "}
                    {preview.overall_result}
                  </p>
                  <p>
                    {t("qualityReportSummary", {
                      total: preview.findings_summary?.total ?? 0,
                      open: preview.findings_summary?.open ?? 0,
                      resolved: preview.findings_summary?.resolved ?? 0,
                    })}
                  </p>
                  <p>
                    <strong>{t("qualityChecksPerformed")}:</strong>{" "}
                    {(preview.checks_performed ?? []).join(", ")}
                  </p>
                  <div className="quality-metrics">
                    {SEVERITIES.map((item) => (
                      <Metric
                        key={item}
                        label={item}
                        value={preview.severity_distribution?.[item] ?? 0}
                        tone={item.toLowerCase()}
                      />
                    ))}
                  </div>
                  <p className="muted">{t("qualityReportDisclaimer")}</p>
                </div>
              ) : null}
              <section>
                <h4>{t("qualityReports")}</h4>
                <ul className="content-list">
                  {reports.map((record) => (
                    <li key={record.id} className="content-list-item">
                      <div>
                        <strong>{record.filename}</strong>
                        <p className="muted">
                          {record.byte_size} B · {record.created_at}
                        </p>
                      </div>
                      <Button variant="secondary" onClick={() => void downloadReport(record)}>
                        {t("presentationDownload")}
                      </Button>
                    </li>
                  ))}
                </ul>
              </section>
            </div>
          ) : null}

          {tab === "history" ? (
            <div className="content-stack">
              <div className="content-toolbar">
                <Button variant="secondary" disabled={busy} onClick={() => void undo()}>
                  {t("qualityUndo")}
                </Button>
                <Button variant="secondary" disabled={busy} onClick={() => void redo()}>
                  {t("qualityRedo")}
                </Button>
              </div>
              <div className="content-toolbar">
                <NumberField
                  label={t("qualityFromVersion")}
                  value={Number(fromVersion)}
                  onChange={(value) => setFromVersion(String(value))}
                />
                <NumberField
                  label={t("qualityToVersion")}
                  value={Number(toVersion)}
                  onChange={(value) => setToVersion(String(value))}
                />
                <Button variant="secondary" disabled={busy} onClick={() => void compare()}>
                  {t("qualityCompare")}
                </Button>
              </div>
              {comparison ? (
                <div className="quality-comparison">
                  <p>
                    v{comparison.from_version} → v{comparison.to_version}
                  </p>
                  <p>
                    <strong>{t("qualityAdded")}:</strong>{" "}
                    {(comparison.added ?? []).map((item) => item.title).join(", ") || "—"}
                  </p>
                  <p>
                    <strong>{t("qualityRemoved")}:</strong>{" "}
                    {(comparison.removed ?? []).map((item) => item.title).join(", ") || "—"}
                  </p>
                  <p>
                    <strong>{t("qualityChanged")}:</strong>{" "}
                    {(comparison.changed ?? [])
                      .map((item) => `${item.title} (${(item.fields ?? []).join(", ")})`)
                      .join(", ") || "—"}
                  </p>
                </div>
              ) : null}
              <ul className="content-list">
                {edits.length === 0 ? <p className="muted">{t("qualityNoEdits")}</p> : null}
                {edits.map((event) => (
                  <li key={event.id} className="content-list-item">
                    <div>
                      <strong>
                        {event.summary || event.action} · {event.action}
                      </strong>
                      <p className="muted">
                        {event.actor} · {event.created_at}
                        {event.undone ? ` · ${t("qualityUndoneState")}` : ""}
                      </p>
                    </div>
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
        </>
      )}
    </section>
  );
}

function Metric({ label, value, tone }: { label: string; value: number; tone?: string }) {
  return (
    <div className={`quality-metric${tone ? ` quality-metric-${tone}` : ""}`}>
      <strong>{value}</strong>
      <span>{label}</span>
    </div>
  );
}

function NumberField({
  label,
  value,
  step = 1,
  onChange,
}: {
  label: string;
  value: number;
  step?: number;
  onChange: (value: number) => void;
}) {
  return (
    <label className="content-inline-field">
      <span>{label}</span>
      <input
        type="number"
        step={step}
        value={value}
        onChange={(event) => onChange(Number(event.target.value))}
      />
    </label>
  );
}
