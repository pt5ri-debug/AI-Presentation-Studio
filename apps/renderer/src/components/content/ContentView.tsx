import { useCallback, useEffect, useMemo, useState } from "react";
import type {
  ContentPackage,
  ContentPackageDetail,
  Project,
  TrainingPlanSummary,
} from "@aps/contracts";

import { ApiError, type ApiClient } from "../../api/client";
import { translate, type Locale } from "../../i18n";
import { Button } from "../ui/Button";
import { ActivityPanel } from "./ActivityPanel";
import { AssessmentPanel } from "./AssessmentPanel";
import { GenerationPanel } from "./GenerationPanel";
import { GuidePanel } from "./GuidePanel";
import { QualityPanel } from "./QualityPanel";
import { ReferencePanel } from "./ReferencePanel";
import { ReviewPanel } from "./ReviewPanel";
import { TopicPanel } from "./TopicPanel";
import { VersionPanel } from "./VersionPanel";

const TABS = [
  "dashboard",
  "topics",
  "activities",
  "assessment",
  "references",
  "guides",
  "quality",
  "versions",
  "review",
] as const;

const LEVELS = ["beginner", "intermediate", "advanced", "expert"] as const;
const DEPTHS = ["concise", "standard", "detailed", "comprehensive"] as const;

export interface ContentViewProps {
  client: ApiClient;
  locale: Locale;
  onNotify: (tone: "success" | "error", message: string) => void;
  projectId?: string;
  initialPackageId?: string;
  onProjectChange?: (projectId: string) => void;
  onOpenPresentation?: (presentationId: string, projectId: string) => void;
}

export function ContentView({
  client,
  locale,
  onNotify,
  projectId,
  initialPackageId,
  onProjectChange,
  onOpenPresentation,
}: ContentViewProps) {
  const t = useCallback(
    (key: string, values?: Record<string, string | number>) => translate(locale, key, values),
    [locale],
  );
  const [projects, setProjects] = useState<Project[]>([]);
  const [activeProject, setActiveProject] = useState(projectId ?? "");
  const [plans, setPlans] = useState<TrainingPlanSummary[]>([]);
  const [packages, setPackages] = useState<ContentPackage[]>([]);
  const [packageId, setPackageId] = useState(initialPackageId ?? "");
  const [detail, setDetail] = useState<ContentPackageDetail | null>(null);
  const [tab, setTab] = useState<(typeof TABS)[number]>("dashboard");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [selectedPlan, setSelectedPlan] = useState("");
  const [settings, setSettings] = useState({
    title: "",
    description: "",
    training_level: "intermediate",
    target_audience: "",
    content_depth: "comprehensive",
  });

  const describe = useCallback(
    (err: unknown) =>
      err instanceof ApiError
        ? err.isNetworkError
          ? t("networkError")
          : err.message
        : t("contentLoadFailed"),
    [t],
  );

  const reloadDetail = useCallback(async () => {
    if (!packageId) {
      setDetail(null);
      return;
    }
    try {
      const loaded = await client.getContentPackage(packageId);
      setDetail(loaded);
      setSettings({
        title: loaded.title,
        description: loaded.description ?? "",
        training_level: loaded.training_level ?? "intermediate",
        target_audience: loaded.target_audience ?? "",
        content_depth: loaded.content_depth ?? "comprehensive",
      });
    } catch (err) {
      setError(describe(err));
    }
  }, [client, describe, packageId]);

  const loadLists = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [projectList, planList, packageList] = await Promise.all([
        client.listProjects({ limit: 100 }),
        activeProject ? client.listPlans(activeProject) : Promise.resolve({ items: [], total: 0 }),
        client.listContentPackages({ projectId: activeProject || undefined }),
      ]);
      setProjects(projectList.items);
      setPlans(planList.items);
      setPackages(packageList.items);
      setActiveProject((current) => current || projectList.items[0]?.id || "");
      if (!packageId && packageList.items[0]) {
        setPackageId(packageList.items[0].id);
      }
    } catch (err) {
      setError(describe(err));
    } finally {
      setLoading(false);
    }
  }, [activeProject, client, describe, packageId]);

  useEffect(() => {
    if (projectId) setActiveProject(projectId);
  }, [projectId]);

  useEffect(() => {
    if (initialPackageId) setPackageId(initialPackageId);
  }, [initialPackageId]);

  useEffect(() => {
    void loadLists();
  }, [loadLists]);

  useEffect(() => {
    void reloadDetail();
  }, [reloadDetail]);

  const reload = useCallback(() => {
    void reloadDetail();
  }, [reloadDetail]);

  const availablePlans = useMemo(
    () =>
      plans.filter(
        (plan) =>
          plan.status === "approved" &&
          !packages.some((item) => item.plan_id === plan.id),
      ),
    [packages, plans],
  );

  const createPackage = useCallback(async () => {
    if (!selectedPlan) {
      return;
    }
    setBusy(true);
    try {
      const created = await client.createContentPackage({ plan_id: selectedPlan });
      setPackageId(created.id);
      setDetail(created);
      setSelectedPlan("");
      await loadLists();
      onNotify("success", t("contentPackageCreated"));
    } catch (err) {
      onNotify("error", describe(err));
    } finally {
      setBusy(false);
    }
  }, [client, describe, loadLists, onNotify, selectedPlan, t]);

  const saveSettings = useCallback(async () => {
    if (!detail) {
      return;
    }
    setBusy(true);
    try {
      const updated = await client.updateContentPackage(detail.id, {
        title: settings.title,
        description: settings.description,
        training_level: settings.training_level as ContentPackageDetail["training_level"],
        target_audience: settings.target_audience,
        content_depth: settings.content_depth as ContentPackageDetail["content_depth"],
      });
      setDetail(updated);
      onNotify("success", t("contentSaved"));
      await loadLists();
    } catch (err) {
      onNotify("error", describe(err));
    } finally {
      setBusy(false);
    }
  }, [client, describe, detail, loadLists, onNotify, settings, t]);

  const archive = useCallback(async () => {
    if (!detail) {
      return;
    }
    setBusy(true);
    try {
      await client.archiveContentPackage(detail.id);
      onNotify("success", t("contentArchived"));
      setPackageId("");
      setDetail(null);
      await loadLists();
    } catch (err) {
      onNotify("error", describe(err));
    } finally {
      setBusy(false);
    }
  }, [client, describe, detail, loadLists, onNotify, t]);

  const openPresentation = useCallback(async () => {
    if (!detail) {
      return;
    }
    setBusy(true);
    try {
      const listing = await client.listPresentations(detail.project_id);
      const linked = listing.items.find((item) => item.package_id === detail.id);
      if (linked) {
        onOpenPresentation?.(linked.id, detail.project_id);
        return;
      }
      const created = await client.createPresentation({
        project_id: detail.project_id,
        plan_id: detail.plan_id,
        package_id: detail.id,
        title: detail.title,
        language: detail.language ?? undefined,
      });
      try {
        await client.planPresentation(created.id);
        await client.generatePresentation(created.id);
        onNotify("success", t("contentPresentationCreated"));
      } catch (err) {
        onNotify("error", describe(err));
      }
      onOpenPresentation?.(created.id, detail.project_id);
    } catch (err) {
      onNotify("error", describe(err));
    } finally {
      setBusy(false);
    }
  }, [client, describe, detail, onNotify, onOpenPresentation, t]);

  const currentPackage = packages.find((item) => item.id === packageId);

  return (
    <section className="view content-view" data-testid="content-view">
      <header className="view-header">
        <div>
          <h2>{t("contentTitle")}</h2>
          <p className="view-subtitle">{t("contentSubtitle")}</p>
        </div>
        <div className="ai-actions">
          <label className="field content-inline-field">
            <span className="field-label">{t("contentProject")}</span>
            <select
              value={activeProject}
              onChange={(event) => {
                const next = event.target.value;
                setActiveProject(next);
                setPackageId("");
                setDetail(null);
                onProjectChange?.(next);
              }}
            >
              {projects.map((project) => (
                <option key={project.id} value={project.id}>
                  {project.name}
                </option>
              ))}
            </select>
          </label>
          <Button variant="ghost" onClick={() => void loadLists()} disabled={loading}>
            {t("refresh")}
          </Button>
        </div>
      </header>

      {error ? (
        <div className="banner banner-error" role="alert">
          <div>
            <strong>{t("contentLoadFailed")}</strong>
            <p className="banner-detail">{error}</p>
          </div>
          <Button variant="ghost" onClick={() => void loadLists()}>
            {t("retry")}
          </Button>
        </div>
      ) : null}

      {!detail ? (
        <div className="content-start">
          <section className="panel">
            <header className="panel-header">
              <h3>{t("contentPackages")}</h3>
            </header>
            <ul className="content-list" data-testid="content-package-list">
              {packages.map((item) => (
                <li key={item.id} className="content-list-item">
                  <div>
                    <strong>{item.title}</strong>
                    <p className="setting-hint">
                      {item.status} · {item.content_depth}
                      {item.last_generated_at
                        ? ` · ${t("contentGeneratedAt")}`
                        : ` · ${t("contentNotGenerated")}`}
                    </p>
                  </div>
                  <Button variant="secondary" onClick={() => setPackageId(item.id)}>
                    {t("open")}
                  </Button>
                </li>
              ))}
              {packages.length === 0 ? (
                <li className="setting-hint">{t("contentNoPackages")}</li>
              ) : null}
            </ul>

            <div className="content-create">
              <h4>{t("contentCreatePackage")}</h4>
              <p className="setting-hint">{t("contentCreateHint")}</p>
              <div className="ai-actions">
                <select
                  value={selectedPlan}
                  onChange={(event) => setSelectedPlan(event.target.value)}
                >
                  <option value="">{t("contentSelectPlan")}</option>
                  {availablePlans.map((plan) => (
                    <option key={plan.id} value={plan.id}>
                      {plan.title}
                    </option>
                  ))}
                </select>
                <Button
                  variant="primary"
                  onClick={() => void createPackage()}
                  disabled={!selectedPlan || busy}
                >
                  {t("contentCreate")}
                </Button>
              </div>
              {availablePlans.length === 0 ? (
                <p className="setting-hint">{t("contentNoApprovedPlans")}</p>
              ) : null}
            </div>
          </section>
        </div>
      ) : (
        <>
          <section className="panel content-summary">
            <header className="panel-header">
              <h3>{detail.title}</h3>
              <div className="ai-actions">
                <span className="badge">{detail.status}</span>
                <span className="badge">{detail.approval_status}</span>
                <Button variant="primary" onClick={() => void openPresentation()} disabled={busy}>
                  {t("contentOpenPresentation")}
                </Button>
                <Button variant="ghost" onClick={() => void archive()} disabled={busy}>
                  {t("contentArchive")}
                </Button>
              </div>
            </header>
            <p className="setting-hint">
              {t("contentPackageMeta", {
                level: detail.training_level ?? "—",
                depth: detail.content_depth ?? "—",
                version: detail.current_version,
              })}
            </p>
            <div className="stat-grid">
              {(
                [
                  ["topics_total", "contentStatTopics"],
                  ["topics_with_content", "contentStatWithContent"],
                  ["activities", "contentStatActivities"],
                  ["questions", "contentStatQuestions"],
                  ["references", "contentStatReferences"],
                  ["trainer_guides", "contentStatGuides"],
                  ["learner_materials", "contentStatMaterials"],
                  ["errors", "contentStatErrors"],
                  ["warnings", "contentStatWarnings"],
                ] as const
              ).map(([key, label]) => (
                <div key={key} className="stat-card">
                  <span className="stat-label">{t(label)}</span>
                  <span className="stat-value">{detail.counts?.[key] ?? 0}</span>
                </div>
              ))}
            </div>
          </section>

          <div className="planner-tabs" role="tablist">
            {TABS.map((option) => (
              <button
                key={option}
                type="button"
                role="tab"
                aria-selected={tab === option}
                className={`planner-tab${tab === option ? " is-active" : ""}`}
                onClick={() => setTab(option)}
              >
                {t(`contentTab_${option}`)}
              </button>
            ))}
          </div>

          {tab === "dashboard" ? (
            <div className="content-stack">
              <section className="panel">
                <header className="panel-header">
                  <h3>{t("contentSettings")}</h3>
                  <Button
                    variant="primary"
                    onClick={() => void saveSettings()}
                    disabled={busy}
                  >
                    {t("save")}
                  </Button>
                </header>
                <div className="form-grid">
                  <label className="field">
                    <span className="field-label">{t("contentTitle")}</span>
                    <input
                      value={settings.title}
                      onChange={(event) =>
                        setSettings({ ...settings, title: event.target.value })
                      }
                    />
                  </label>
                  <label className="field">
                    <span className="field-label">{t("contentTrainingLevel")}</span>
                    <select
                      value={settings.training_level}
                      onChange={(event) =>
                        setSettings({ ...settings, training_level: event.target.value })
                      }
                    >
                      {LEVELS.map((level) => (
                        <option key={level} value={level}>
                          {t(`contentLevel_${level}`)}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label className="field">
                    <span className="field-label">{t("contentTargetAudience")}</span>
                    <input
                      value={settings.target_audience}
                      onChange={(event) =>
                        setSettings({ ...settings, target_audience: event.target.value })
                      }
                    />
                  </label>
                  <label className="field">
                    <span className="field-label">{t("contentDepth")}</span>
                    <select
                      value={settings.content_depth}
                      onChange={(event) =>
                        setSettings({ ...settings, content_depth: event.target.value })
                      }
                    >
                      {DEPTHS.map((depth) => (
                        <option key={depth} value={depth}>
                          {t(`contentDepth_${depth}`)}
                        </option>
                      ))}
                    </select>
                  </label>
                </div>
                <label className="field">
                  <span className="field-label">{t("contentDescription")}</span>
                  <textarea
                    rows={2}
                    value={settings.description}
                    onChange={(event) =>
                      setSettings({ ...settings, description: event.target.value })
                    }
                  />
                </label>
              </section>

              <GenerationPanel
                client={client}
                locale={locale}
                packageId={detail.id}
                detail={detail}
                onNotify={onNotify}
                onChanged={reload}
              />
            </div>
          ) : null}

          {tab === "topics" ? (
            <TopicPanel
              client={client}
              locale={locale}
              packageId={detail.id}
              detail={detail}
              onNotify={onNotify}
              onChanged={reload}
            />
          ) : null}

          {tab === "activities" ? (
            <ActivityPanel
              client={client}
              locale={locale}
              packageId={detail.id}
              detail={detail}
              onNotify={onNotify}
              onChanged={reload}
            />
          ) : null}

          {tab === "assessment" ? (
            <AssessmentPanel
              client={client}
              locale={locale}
              packageId={detail.id}
              detail={detail}
              onNotify={onNotify}
              onChanged={reload}
            />
          ) : null}

          {tab === "references" ? (
            <ReferencePanel
              client={client}
              locale={locale}
              packageId={detail.id}
              detail={detail}
              onNotify={onNotify}
              onChanged={reload}
            />
          ) : null}

          {tab === "guides" ? (
            <GuidePanel
              client={client}
              locale={locale}
              packageId={detail.id}
              detail={detail}
              onNotify={onNotify}
              onChanged={reload}
            />
          ) : null}

          {tab === "quality" ? (
            <QualityPanel
              client={client}
              locale={locale}
              packageId={detail.id}
              onNotify={onNotify}
              onChanged={reload}
            />
          ) : null}

          {tab === "versions" ? (
            <VersionPanel
              client={client}
              locale={locale}
              packageId={detail.id}
              onNotify={onNotify}
              onChanged={reload}
            />
          ) : null}

          {tab === "review" ? (
            <ReviewPanel
              client={client}
              locale={locale}
              detail={detail}
              onNotify={onNotify}
              onChanged={reload}
            />
          ) : null}

          {currentPackage ? (
            <p className="setting-hint">
              {t("contentCurrentPackage", { title: currentPackage.title })}
            </p>
          ) : null}
        </>
      )}
    </section>
  );
}
