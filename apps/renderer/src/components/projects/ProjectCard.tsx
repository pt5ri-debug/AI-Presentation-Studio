import type { Project } from "@aps/contracts";

import { formatDate, translate, type Locale } from "../../i18n";
import { CopyIcon, EditIcon, OpenIcon, TrashIcon } from "../ui/Icons";

interface ProjectCardProps {
  project: Project;
  locale: Locale;
  onOpen: (project: Project) => void;
  onEdit: (project: Project) => void;
  onDuplicate: (project: Project) => void;
  onDelete: (project: Project) => void;
}

export function ProjectCard({ project, locale, onOpen, onEdit, onDuplicate, onDelete }: ProjectCardProps) {
  const t = (key: string, values?: Record<string, string | number>) =>
    translate(locale, key, values);
  const days = project.training_days ?? 1;
  const levelKey = `level${(project.training_level ?? "intermediate").replace(/^./, (c) => c.toUpperCase())}`;
  const languageKey =
    project.presentation_language === "ar"
      ? "langArabic"
      : project.presentation_language === "mixed"
        ? "langMixed"
        : "langEnglish";

  return (
    <article className="project-card" data-testid="project-card">
      <header className="project-card-header">
        <button type="button" className="project-card-title" onClick={() => onOpen(project)}>
          {project.name}
        </button>
        <span className="badge">{days === 1 ? t("oneDay") : t("daysCount", { count: days })}</span>
      </header>

      {project.description ? <p className="project-card-description">{project.description}</p> : null}

      <dl className="project-card-meta">
        <div>
          <dt>{t("subjectLabel")}</dt>
          <dd>{project.main_subject || t("notSet")}</dd>
        </div>
        <div>
          <dt>{t("levelLabel")}</dt>
          <dd>{t(levelKey)}</dd>
        </div>
        <div>
          <dt>{t("language")}</dt>
          <dd>{t(languageKey)}</dd>
        </div>
        <div>
          <dt>{t("updatedLabel")}</dt>
          <dd>{formatDate(locale, project.updated_at)}</dd>
        </div>
      </dl>

      <footer className="project-card-actions">
        <button type="button" className="link-btn" onClick={() => onOpen(project)}>
          <OpenIcon width={16} height={16} />
          {t("open")}
        </button>
        <button
          type="button"
          className="icon-btn"
          onClick={() => onEdit(project)}
          title={t("edit")}
          aria-label={`${t("edit")}: ${project.name}`}
        >
          <EditIcon width={16} height={16} />
        </button>
        <button
          type="button"
          className="icon-btn"
          onClick={() => onDuplicate(project)}
          title={t("duplicate")}
          aria-label={`${t("duplicate")}: ${project.name}`}
        >
          <CopyIcon width={16} height={16} />
        </button>
        <button
          type="button"
          className="icon-btn icon-btn-danger"
          onClick={() => onDelete(project)}
          title={t("delete")}
          aria-label={`${t("delete")}: ${project.name}`}
        >
          <TrashIcon width={16} height={16} />
        </button>
      </footer>
    </article>
  );
}
