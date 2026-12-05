import type { ReactNode } from "react";

import { translate, type Locale } from "../../i18n";
import { StatusPill, type BackendState } from "../ui/StatusPill";
import {
  CalendarIcon,
  ContentIcon,
  DashboardIcon,
  SlidesIcon,
  ProjectsIcon,
  SettingsIcon,
  ShieldIcon,
  SparkIcon,
} from "../ui/Icons";

export type View =
  | "dashboard"
  | "projects"
  | "planner"
  | "content"
  | "presentations"
  | "quality"
  | "ai"
  | "settings";

interface SidebarProps {
  locale: Locale;
  view: View;
  status: BackendState;
  appVersion: string;
  onNavigate: (view: View) => void;
}

export function Sidebar({ locale, view, status, appVersion, onNavigate }: SidebarProps) {
  const t = (key: string) => translate(locale, key);
  const items: Array<{ id: View; label: string; icon: ReactNode }> = [
    { id: "dashboard", label: t("navDashboard"), icon: <DashboardIcon /> },
    { id: "projects", label: t("navProjects"), icon: <ProjectsIcon /> },
    { id: "planner", label: t("navPlanner"), icon: <CalendarIcon /> },
    { id: "content", label: t("navContent"), icon: <ContentIcon /> },
    { id: "presentations", label: t("navPresentations"), icon: <SlidesIcon /> },
    { id: "quality", label: t("navQuality"), icon: <ShieldIcon /> },
    { id: "ai", label: t("navAI"), icon: <SparkIcon /> },
    { id: "settings", label: t("navSettings"), icon: <SettingsIcon /> },
  ];

  return (
    <aside className="sidebar">
      <div className="brand">
        <span className="brand-mark" aria-hidden="true">
          APS
        </span>
        <span className="brand-name">{t("appName")}</span>
      </div>

      <nav className="sidebar-nav" aria-label={t("navigation")}>
        {items.map((item) => (
          <button
            key={item.id}
            type="button"
            className="nav-item"
            aria-current={view === item.id ? "page" : undefined}
            data-active={view === item.id}
            onClick={() => onNavigate(item.id)}
          >
            {item.icon}
            <span>{item.label}</span>
          </button>
        ))}
      </nav>

      <footer className="sidebar-footer">
        <StatusPill locale={locale} status={status} />
        <span className="version-tag">
          {t("versionLabel")} {appVersion}
        </span>
      </footer>
    </aside>
  );
}
