import { useCallback, useEffect, useMemo, useState } from "react";
import type { Project, ProjectCreate, ProjectUpdate } from "@aps/contracts";

import { ApiClient, ApiError, type ProjectSort } from "./api/client";
import { DashboardView } from "./components/dashboard/DashboardView";
import { Sidebar, type View } from "./components/layout/Sidebar";
import { TopBar } from "./components/layout/TopBar";
import { ConfirmDeleteDialog } from "./components/projects/ConfirmDeleteDialog";
import { ProjectDetailsDialog } from "./components/projects/ProjectDetailsDialog";
import { ProjectFormDialog, type FormMode } from "./components/projects/ProjectFormDialog";
import { ProjectsView } from "./components/projects/ProjectsView";
import { PlannerView } from "./components/planner/PlannerView";
import { AIStudioView } from "./components/ai/AIStudioView";
import { ContentView } from "./components/content/ContentView";
import { PresentationView } from "./components/presentation/PresentationView";
import { QualityView } from "./components/quality/QualityView";
import { SettingsView } from "./components/settings/SettingsView";
import { Button } from "./components/ui/Button";
import { Toast, type ToastMessage, type ToastTone } from "./components/ui/Toast";
import {
  useBackendHealth,
  useDebouncedValue,
  useProjectList,
  useRecentProjects,
} from "./hooks/useProjects";
import { translate, type Locale } from "./i18n";
import {
  applyPreferences,
  loadPreferences,
  savePreferences,
  type Preferences,
  type Theme,
} from "./state/preferences";

export interface AppProps {
  client: ApiClient;
  /** Platform label reported by the desktop shell (e.g. "win32"). */
  platform?: string;
  /** Shell version; the backend version wins once health responds. */
  appVersion?: string;
  /** Injected in tests so a case starts from a known theme and language. */
  initialPreferences?: Preferences;
  storage?: Storage;
}

type DialogState =
  | { kind: "none" }
  | { kind: "form"; mode: FormMode; project: Project | null }
  | { kind: "delete"; project: Project }
  | { kind: "details"; project: Project };

const VIEW_TITLE_KEY: Record<View, string> = {
  dashboard: "dashboardTitle",
  projects: "projectsTitle",
  planner: "plannerTitle",
  content: "contentTitle",
  presentations: "presentationsTitle",
  quality: "qualityTitle",
  ai: "aiTitle",
  settings: "settingsTitle",
};

const VIEW_SUBTITLE_KEY: Record<View, string> = {
  dashboard: "dashboardSubtitle",
  projects: "projectsSubtitle",
  planner: "plannerSubtitle",
  content: "contentSubtitle",
  presentations: "presentationsSubtitle",
  quality: "qualitySubtitle",
  ai: "aiSubtitle",
  settings: "settingsSubtitle",
};

export function App({
  client,
  platform = "web",
  appVersion: shellVersion = "—",
  initialPreferences,
  storage,
}: AppProps) {
  const [preferences, setPreferences] = useState<Preferences>(
    () => initialPreferences ?? loadPreferences(storage),
  );
  const [view, setView] = useState<View>("dashboard");
  const [plannerProjectId, setPlannerProjectId] = useState<string | null>(null);
  const [presentationFocusId, setPresentationFocusId] = useState<string | null>(null);
  const [contentPackageFocusId, setContentPackageFocusId] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [sort, setSort] = useState<ProjectSort>("updated");
  const [dialog, setDialog] = useState<DialogState>({ kind: "none" });
  const [busy, setBusy] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [toast, setToast] = useState<ToastMessage | null>(null);

  const locale = preferences.locale;
  const t = useCallback(
    (key: string, values?: Record<string, string | number>) => translate(locale, key, values),
    [locale],
  );

  const debouncedSearch = useDebouncedValue(search, 250);
  const projects = useProjectList(client, { search: debouncedSearch, sort, limit: 200 });
  const recent = useRecentProjects(client, 5);
  const { status, schema, refresh: refreshHealth } = useBackendHealth(client);

  useEffect(() => {
    applyPreferences(preferences);
    savePreferences(preferences, storage);
  }, [preferences, storage]);

  useEffect(() => {
    document.title = `${translate(locale, VIEW_TITLE_KEY[view])} · ${translate(locale, "appName")}`;
  }, [locale, view]);

  const notify = useCallback((tone: ToastTone, message: string) => {
    setToast({ id: Date.now(), tone, message });
  }, []);

  const navigate = useCallback((next: View) => {
    setPresentationFocusId(null);
    setContentPackageFocusId(null);
    setView(next);
  }, []);

  const openPresentation = useCallback((presentationId: string, projectId: string) => {
    setPlannerProjectId(projectId);
    setPresentationFocusId(presentationId);
    setView("presentations");
  }, []);

  const openContentPackage = useCallback((packageId: string, projectId: string) => {
    setPlannerProjectId(projectId);
    setContentPackageFocusId(packageId);
    setView("content");
  }, []);

  const reloadAll = useCallback(async () => {
    await Promise.all([projects.reload(), recent.reload()]);
  }, [projects, recent]);

  const closeDialog = useCallback(() => {
    setDialog({ kind: "none" });
    setFormError(null);
  }, []);

  const describeError = useCallback(
    (error: unknown, fallbackKey: string): string => {
      if (error instanceof ApiError) {
        return error.isNetworkError ? t("networkError") : error.message;
      }
      return error instanceof Error ? error.message : t(fallbackKey);
    },
    [t],
  );

  const handleCreate = useCallback(
    async (payload: ProjectCreate) => {
      setBusy(true);
      setFormError(null);
      try {
        await client.createProject(payload);
        closeDialog();
        notify("success", t("createdSuccess"));
        setView("projects");
        await reloadAll();
      } catch (error) {
        setFormError(describeError(error, "saveFailed"));
      } finally {
        setBusy(false);
      }
    },
    [client, closeDialog, describeError, notify, reloadAll, t],
  );

  const handleUpdate = useCallback(
    async (project: Project, payload: ProjectUpdate, mode: FormMode) => {
      setBusy(true);
      setFormError(null);
      try {
        const updated = await client.updateProject(project.id, payload);
        closeDialog();
        notify("success", t(mode === "rename" ? "renamedSuccess" : "updatedSuccess"));
        await reloadAll();
        if (dialog.kind === "details") {
          setDialog({ kind: "details", project: updated });
        }
      } catch (error) {
        setFormError(describeError(error, "saveFailed"));
      } finally {
        setBusy(false);
      }
    },
    [client, closeDialog, describeError, dialog.kind, notify, reloadAll, t],
  );

  const handleDuplicate = useCallback(
    async (project: Project) => {
      try {
        await client.duplicateProject(project.id);
        notify("success", t("duplicatedSuccess"));
        await reloadAll();
      } catch (error) {
        notify("error", describeError(error, "duplicateFailed"));
      }
    },
    [client, describeError, notify, reloadAll, t],
  );

  const handleDelete = useCallback(
    async (project: Project) => {
      setBusy(true);
      try {
        await client.deleteProject(project.id);
        closeDialog();
        notify("success", t("deletedSuccess"));
        await reloadAll();
      } catch (error) {
        notify("error", describeError(error, "deleteFailed"));
      } finally {
        setBusy(false);
      }
    },
    [client, closeDialog, describeError, notify, reloadAll, t],
  );

  const handleOpen = useCallback(
    async (project: Project) => {
      try {
        const opened = await client.openProject(project.id);
        setDialog({ kind: "details", project: opened });
        notify("success", t("openedSuccess"));
        await reloadAll();
      } catch (error) {
        notify("error", describeError(error, "openFailed"));
      }
    },
    [client, describeError, notify, reloadAll, t],
  );

  const openForm = useCallback((mode: FormMode, project: Project | null) => {
    setFormError(null);
    setDialog({ kind: "form", mode, project });
  }, []);

  const totalDays = useMemo(
    () => projects.items.reduce((sum, project) => sum + (project.training_days ?? 0), 0),
    [projects.items],
  );

  const offline = status.kind === "offline";
  const appVersion = status.kind === "online" ? status.version : shellVersion;

  const changeTheme = (theme: Theme) => setPreferences((current) => ({ ...current, theme }));
  const changeLocale = (next: Locale) => setPreferences((current) => ({ ...current, locale: next }));

  return (
    <div className="app-shell">
      <Sidebar
        locale={locale}
        view={view}
        status={status}
        appVersion={appVersion}
        onNavigate={navigate}
      />

      <div className="app-main">
        <TopBar
          locale={locale}
          title={t(VIEW_TITLE_KEY[view])}
          subtitle={t(VIEW_SUBTITLE_KEY[view])}
          theme={preferences.theme}
          onLocaleChange={changeLocale}
          onThemeChange={changeTheme}
        />

        <main className="app-content">
          {offline ? (
            <div className="banner banner-error" role="alert">
              <div>
                <strong>{t("offlineTitle")}</strong>
                <p className="banner-detail">{t("offlineBody")}</p>
              </div>
              <Button
                variant="ghost"
                onClick={() => {
                  void refreshHealth();
                  void reloadAll();
                }}
              >
                {t("retry")}
              </Button>
            </div>
          ) : null}

          {view === "dashboard" ? (
            <DashboardView
              locale={locale}
              totalProjects={projects.total}
              totalDays={totalDays}
              recent={recent.items}
              recentLoading={recent.loading}
              recentError={offline ? null : recent.error}
              offline={offline}
              onNew={() => openForm("create", null)}
              onOpen={(project) => void handleOpen(project)}
              onViewAll={() => setView("projects")}
              onRetry={() => {
                void recent.reload();
                void refreshHealth();
              }}
            />
          ) : null}

          {view === "projects" ? (
            <ProjectsView
              locale={locale}
              list={projects}
              search={search}
              sort={sort}
              offline={offline}
              onSearchChange={setSearch}
              onSortChange={setSort}
              onNew={() => openForm("create", null)}
              onRetry={() => void projects.reload()}
              onOpen={(project) => void handleOpen(project)}
              onEdit={(project) => openForm("edit", project)}
              onDuplicate={(project) => void handleDuplicate(project)}
              onDelete={(project) => setDialog({ kind: "delete", project })}
            />
          ) : null}

          {view === "planner" ? (
            <PlannerView
              client={client}
              locale={locale}
              projects={projects.items}
              projectId={plannerProjectId}
              onProjectChange={setPlannerProjectId}
              onNotify={notify}
            />
          ) : null}

          {view === "content" ? (
            <ContentView
              client={client}
              locale={locale}
              onNotify={notify}
              projectId={plannerProjectId ?? undefined}
              initialPackageId={contentPackageFocusId ?? undefined}
              onProjectChange={setPlannerProjectId}
              onOpenPresentation={openPresentation}
            />
          ) : null}

          {view === "presentations" ? (
            <PresentationView
              client={client}
              locale={locale}
              onNotify={notify}
              projectId={plannerProjectId ?? undefined}
              initialPresentationId={presentationFocusId ?? undefined}
              onProjectChange={setPlannerProjectId}
              onOpenContent={openContentPackage}
            />
          ) : null}

          {view === "quality" ? (
            <QualityView
              client={client}
              locale={locale}
              onNotify={notify}
              projectId={plannerProjectId ?? undefined}
            />
          ) : null}

          {view === "ai" ? (
            <AIStudioView client={client} locale={locale} onNotify={notify} />
          ) : null}

          {view === "settings" ? (
            <SettingsView
              locale={locale}
              theme={preferences.theme}
              status={status}
              schema={schema}
              appVersion={appVersion}
              platform={platform}
              apiBaseUrl={client.baseUrl}
              onThemeChange={changeTheme}
              onLocaleChange={changeLocale}
            />
          ) : null}
        </main>
      </div>

      {dialog.kind === "form" ? (
        <ProjectFormDialog
          mode={dialog.mode}
          project={dialog.project}
          locale={locale}
          busy={busy}
          error={formError}
          onCancel={closeDialog}
          onCreate={(payload) => void handleCreate(payload)}
          onUpdate={(payload) => {
            if (dialog.project) {
              void handleUpdate(dialog.project, payload, dialog.mode);
            }
          }}
        />
      ) : null}

      {dialog.kind === "delete" ? (
        <ConfirmDeleteDialog
          project={dialog.project}
          locale={locale}
          busy={busy}
          onCancel={closeDialog}
          onConfirm={() => void handleDelete(dialog.project)}
        />
      ) : null}

      {dialog.kind === "details" ? (
        <ProjectDetailsDialog
          project={dialog.project}
          locale={locale}
          onClose={closeDialog}
          onEdit={(project) => openForm("edit", project)}
          onRename={(project) => openForm("rename", project)}
          onDuplicate={(project) => {
            closeDialog();
            void handleDuplicate(project);
          }}
          onDelete={(project) => setDialog({ kind: "delete", project })}
          onOpenPlanner={(project) => {
            setPlannerProjectId(project.id);
            setView("planner");
            closeDialog();
          }}
        />
      ) : null}

      <Toast toast={toast} onDismiss={() => setToast(null)} dismissLabel={t("dismiss")} />
    </div>
  );
}
