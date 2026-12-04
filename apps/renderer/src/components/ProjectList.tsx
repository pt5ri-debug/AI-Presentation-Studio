import type { Project } from "@aps/contracts";

import { translate, type Locale } from "../i18n";

interface ProjectListProps {
  locale: Locale;
  projects: Project[];
  onDelete: (projectId: string) => void;
}

export function ProjectList({ locale, projects, onDelete }: ProjectListProps) {
  if (projects.length === 0) {
    return <p className="empty-state">{translate(locale, "empty")}</p>;
  }

  return (
    <ul className="project-list">
      {projects.map((project) => {
        const days = project.duration_days ?? 1;
        const dayLabel =
          days === 1 ? translate(locale, "daySingular") : translate(locale, "dayPlural");
        return (
          <li key={project.id} className="project-card">
            <div className="project-card-main">
              <h3>{project.title}</h3>
              {project.description ? <p>{project.description}</p> : null}
              <div className="project-meta">
                <span className="chip">{project.language === "ar" ? "العربية" : "English"}</span>
                <span className="chip">
                  {days} {dayLabel}
                </span>
                <span className="chip" data-status={project.status}>
                  {project.status}
                </span>
                {project.target_audience ? (
                  <span className="chip chip-muted">{project.target_audience}</span>
                ) : null}
              </div>
            </div>
            <button
              type="button"
              className="ghost danger"
              onClick={() => onDelete(project.id)}
              aria-label={`${translate(locale, "delete")}: ${project.title}`}
            >
              {translate(locale, "delete")}
            </button>
          </li>
        );
      })}
    </ul>
  );
}
