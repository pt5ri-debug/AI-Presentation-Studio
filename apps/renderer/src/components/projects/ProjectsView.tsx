import type { Project } from "@aps/contracts";

import type { ProjectSort } from "../../api/client";
import type { ProjectListState } from "../../hooks/useProjects";
import { translate, type Locale } from "../../i18n";
import { Button } from "../ui/Button";
import { EmptyState } from "../ui/EmptyState";
import { PlusIcon, ProjectsIcon, SearchIcon } from "../ui/Icons";
import { ProjectCard } from "./ProjectCard";

interface ProjectsViewProps {
  locale: Locale;
  list: ProjectListState;
  search: string;
  sort: ProjectSort;
  offline: boolean;
  onSearchChange: (value: string) => void;
  onSortChange: (value: ProjectSort) => void;
  onNew: () => void;
  onRetry: () => void;
  onOpen: (project: Project) => void;
  onEdit: (project: Project) => void;
  onDuplicate: (project: Project) => void;
  onDelete: (project: Project) => void;
}

export function ProjectsView({
  locale,
  list,
  search,
  sort,
  offline,
  onSearchChange,
  onSortChange,
  onNew,
  onRetry,
  onOpen,
  onEdit,
  onDuplicate,
  onDelete,
}: ProjectsViewProps) {
  const t = (key: string, values?: Record<string, string | number>) =>
    translate(locale, key, values);
  const hasQuery = search.trim().length > 0;

  return (
    <section className="view" aria-labelledby="projects-heading">
      <div className="toolbar">
        <div className="search-box">
          <SearchIcon width={16} height={16} />
          <input
            type="search"
            value={search}
            placeholder={t("searchPlaceholder")}
            aria-label={t("searchProjects")}
            onChange={(event) => onSearchChange(event.target.value)}
          />
        </div>

        <label className="sort-control">
          <span>{t("sortLabel")}</span>
          <select
            value={sort}
            onChange={(event) => onSortChange(event.target.value as ProjectSort)}
          >
            <option value="updated">{t("sortUpdated")}</option>
            <option value="created">{t("sortCreated")}</option>
            <option value="name">{t("sortName")}</option>
            <option value="recent">{t("sortRecent")}</option>
          </select>
        </label>

        <Button variant="primary" icon={<PlusIcon width={16} height={16} />} onClick={onNew} disabled={offline}>
          {t("newProject")}
        </Button>
      </div>

      {list.error ? (
        <div className="banner banner-error" role="alert">
          <div>
            <strong>{t("loadFailed")}</strong>
            <p className="banner-detail">{list.error}</p>
          </div>
          <Button variant="ghost" onClick={onRetry}>
            {t("retry")}
          </Button>
        </div>
      ) : null}

      {list.loading && list.items.length === 0 ? (
        <div className="card-grid" aria-busy="true">
          {[0, 1, 2].map((index) => (
            <div key={index} className="project-card skeleton" aria-hidden="true" />
          ))}
        </div>
      ) : null}

      {!list.loading && list.items.length === 0 && !list.error ? (
        hasQuery ? (
          <EmptyState
            icon={<SearchIcon width={26} height={26} />}
            title={t("noResultsTitle")}
            body={t("noResultsBody")}
            action={
              <Button variant="secondary" onClick={() => onSearchChange("")}>
                {t("clearSearch")}
              </Button>
            }
          />
        ) : (
          <EmptyState
            icon={<ProjectsIcon width={26} height={26} />}
            title={t("emptyTitle")}
            body={t("emptyBody")}
            action={
              <Button variant="primary" icon={<PlusIcon width={16} height={16} />} onClick={onNew}>
                {t("createFirstProject")}
              </Button>
            }
          />
        )
      ) : null}

      {list.items.length > 0 ? (
        <>
          <div className="card-grid">
            {list.items.map((project) => (
              <ProjectCard
                key={project.id}
                project={project}
                locale={locale}
                onOpen={onOpen}
                onEdit={onEdit}
                onDuplicate={onDuplicate}
                onDelete={onDelete}
              />
            ))}
          </div>
          <p className="list-summary">
            {t("showingCount", { shown: list.items.length, total: list.total })}
          </p>
        </>
      ) : null}
    </section>
  );
}
