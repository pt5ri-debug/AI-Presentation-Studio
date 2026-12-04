import { useCallback, useEffect, useMemo, useState } from "react";
import type { Project, ProjectCreate } from "@aps/contracts";

import { ApiClient, ApiError, type HealthStatus } from "./api/client";
import { Header, type BackendStatus } from "./components/Header";
import { ProjectForm } from "./components/ProjectForm";
import { ProjectList } from "./components/ProjectList";
import { directionFor, translate, type Locale } from "./i18n";

interface AppProps {
  client: ApiClient;
  initialLocale?: Locale;
}

type BackendState = { kind: "checking" } | { kind: "online"; health: HealthStatus } | { kind: "offline"; message: string };

export function App({ client, initialLocale = "en" }: AppProps) {
  const [locale, setLocale] = useState<Locale>(initialLocale);
  const [backend, setBackend] = useState<BackendState>({ kind: "checking" });
  const [projects, setProjects] = useState<Project[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const t = useMemo(() => (key: string) => translate(locale, key), [locale]);

  useEffect(() => {
    document.documentElement.lang = locale;
    document.documentElement.dir = directionFor(locale);
  }, [locale]);

  const refresh = useCallback(async () => {
    setBackend({ kind: "checking" });
    try {
      const health = await client.health();
      const list = await client.listProjects();
      setBackend({ kind: "online", health });
      setProjects(list.items);
      setTotal(list.total);
    } catch (error) {
      setBackend({
        kind: "offline",
        message: error instanceof Error ? error.message : String(error),
      });
    } finally {
      setLoading(false);
    }
  }, [client]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const handleCreate = async (payload: ProjectCreate) => {
    setBusy(true);
    setFormError(null);
    try {
      const created = await client.createProject(payload);
      setProjects((current) => [created, ...current]);
      setTotal((current) => current + 1);
    } catch (error) {
      const code = error instanceof ApiError ? ` (${error.code})` : "";
      setFormError(`${translate(locale, "formError")}${code}`);
    } finally {
      setBusy(false);
    }
  };

  const handleDelete = async (projectId: string) => {
    try {
      await client.deleteProject(projectId);
      setProjects((current) => current.filter((project) => project.id !== projectId));
      setTotal((current) => Math.max(0, current - 1));
    } catch (error) {
      setFormError(error instanceof ApiError ? error.message : translate(locale, "formError"));
    }
  };

  const status: BackendStatus =
    backend.kind === "online"
      ? { kind: "online", version: backend.health.version }
      : backend.kind === "offline"
        ? { kind: "offline", message: backend.message }
        : { kind: "checking" };

  return (
    <div className="app-shell">
      <Header
        locale={locale}
        onLocaleChange={setLocale}
        status={status}
        appVersion={backend.kind === "online" ? backend.health.version : "0.1.0"}
      />

      <main className="app-main">
        {backend.kind === "offline" && (
          <section className="banner banner-error" role="alert">
            <div>
              <strong>{t("offlineHint")}</strong>
              <p className="banner-detail">{backend.message}</p>
            </div>
            <button type="button" className="ghost" onClick={() => void refresh()}>
              {t("retry")}
            </button>
          </section>
        )}

        {backend.kind === "online" && backend.health.status === "degraded" && (
          <section className="banner banner-warning" role="status">
            <strong>{t("statusDegraded")}</strong>
          </section>
        )}

        <section className="panel">
          <div className="panel-header">
            <div>
              <h2>{t("projects")}</h2>
              <p>{t("projectsHint")}</p>
            </div>
            <span className="panel-counter">
              {t("totalProjects")}: {total}
            </span>
          </div>

          <ProjectForm locale={locale} busy={busy} error={formError} onSubmit={handleCreate} />

          {loading ? (
            <p className="empty-state">{t("loading")}</p>
          ) : (
            <ProjectList locale={locale} projects={projects} onDelete={handleDelete} />
          )}
        </section>
      </main>

      <footer className="app-footer">
        <span>{t("phase")}</span>
        {backend.kind === "online" && (
          <span>
            {t("schema")} {backend.health.migrations.join(", ")} · {backend.health.environment}
          </span>
        )}
      </footer>
    </div>
  );
}
