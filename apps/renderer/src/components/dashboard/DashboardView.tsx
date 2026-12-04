import type { Project } from "@aps/contracts";

import { formatDate, translate, type Locale } from "../../i18n";
import { Button } from "../ui/Button";
import { EmptyState } from "../ui/EmptyState";
import { DashboardIcon, PlusIcon } from "../ui/Icons";

interface DashboardViewProps {
  locale: Locale;
  totalProjects: number;
  totalDays: number;
  recent: Project[];
  recentLoading: boolean;
  recentError: string | null;
  offline: boolean;
  onNew: () => void;
  onOpen: (project: Project) => void;
  onViewAll: () => void;
  onRetry: () => void;
}

export function DashboardView({
  locale,
  totalProjects,
  totalDays,
  recent,
  recentLoading,
  recentError,
  offline,
  onNew,
  onOpen,
  onViewAll,
  onRetry,
}: DashboardViewProps) {
  const t = (key: string, values?: Record<string, string | number>) =>
    translate(locale, key, values);
  const lastOpened = recent[0];

  return (
    <section className="view">
      <div className="stat-grid">
        <article className="stat-card">
          <span className="stat-label">{t("statProjects")}</span>
          <strong className="stat-value" data-testid="stat-projects">
            {totalProjects}
          </strong>
        </article>
        <article className="stat-card">
          <span className="stat-label">{t("statDays")}</span>
          <strong className="stat-value" data-testid="stat-days">
            {totalDays}
          </strong>
        </article>
        <article className="stat-card">
          <span className="stat-label">{t("statLastOpened")}</span>
          <strong className="stat-value stat-value-small">
            {lastOpened
              ? formatDate(locale, lastOpened.last_opened_at ?? lastOpened.updated_at)
              : t("neverOpened")}
          </strong>
        </article>
      </div>

      <section className="panel">
        <header className="panel-header">
          <h2>{t("recentProjects")}</h2>
          {totalProjects > 0 ? (
            <Button variant="ghost" onClick={onViewAll}>
              {t("viewAll")}
            </Button>
          ) : null}
        </header>

        {recentError ? (
          <div className="banner banner-error" role="alert">
            <div>
              <strong>{t("loadFailed")}</strong>
              <p className="banner-detail">{recentError}</p>
            </div>
            <Button variant="ghost" onClick={onRetry}>
              {t("retry")}
            </Button>
          </div>
        ) : null}

        {recentLoading && recent.length === 0 ? (
          <p className="muted">{t("loading")}</p>
        ) : recent.length === 0 ? (
          <EmptyState
            icon={<DashboardIcon width={26} height={26} />}
            title={offline ? t("offlineTitle") : t("getStartedTitle")}
            body={offline ? t("offlineBody") : t("getStartedBody")}
            action={
              offline ? (
                <Button variant="secondary" onClick={onRetry}>
                  {t("retry")}
                </Button>
              ) : (
                <Button variant="primary" icon={<PlusIcon width={16} height={16} />} onClick={onNew}>
                  {t("createFirstProject")}
                </Button>
              )
            }
          />
        ) : (
          <ul className="recent-list">
            {recent.map((project) => (
              <li key={project.id}>
                <button type="button" className="recent-item" onClick={() => onOpen(project)}>
                  <span className="recent-name">{project.name}</span>
                  <span className="recent-meta">
                    {project.main_subject || t("notSet")} ·{" "}
                    {formatDate(locale, project.last_opened_at ?? project.updated_at)}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>
    </section>
  );
}
