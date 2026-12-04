import type { Project } from "@aps/contracts";

import { formatDate, translate, type Locale } from "../../i18n";
import { Button } from "../ui/Button";
import { Dialog } from "../ui/Dialog";
import { CopyIcon, EditIcon, TrashIcon } from "../ui/Icons";

interface ProjectDetailsDialogProps {
  project: Project;
  locale: Locale;
  onClose: () => void;
  onEdit: (project: Project) => void;
  onRename: (project: Project) => void;
  onDuplicate: (project: Project) => void;
  onDelete: (project: Project) => void;
  onOpenPlanner: (project: Project) => void;
}

export function ProjectDetailsDialog({
  project,
  locale,
  onClose,
  onEdit,
  onRename,
  onDuplicate,
  onDelete,
  onOpenPlanner,
}: ProjectDetailsDialogProps) {
  const t = (key: string, values?: Record<string, string | number>) =>
    translate(locale, key, values);

  const rows: Array<[string, string]> = [
    [t("subjectLabel"), project.main_subject || t("notSet")],
    [t("audienceLabel"), project.target_audience || t("notSet")],
    [t("fieldLevel"), t(`level${(project.training_level ?? "intermediate").replace(/^./, (c) => c.toUpperCase())}`)],
    [
      t("fieldPresentationLanguage"),
      project.presentation_language === "ar"
        ? t("langArabic")
        : project.presentation_language === "mixed"
          ? t("langMixed")
          : t("langEnglish"),
    ],
    [t("fieldDays"), project.training_days === 1 ? t("oneDay") : t("daysCount", { count: project.training_days ?? 1 })],
    [t("locationLabel"), project.location || t("notSet")],
    [t("createdLabel"), formatDate(locale, project.created_at)],
    [t("updatedLabel"), formatDate(locale, project.updated_at)],
    [t("openedLabel"), project.last_opened_at ? formatDate(locale, project.last_opened_at) : t("neverOpened")],
    [t("idLabel"), project.id],
  ];

  return (
    <Dialog
      open
      title={project.name}
      description={project.description || undefined}
      onClose={onClose}
      closeLabel={t("closeDialog")}
      size="md"
      footer={
        <>
          <Button variant="ghost" icon={<CopyIcon width={16} height={16} />} onClick={() => onDuplicate(project)}>
            {t("duplicate")}
          </Button>
          <Button variant="ghost" onClick={() => onRename(project)}>
            {t("rename")}
          </Button>
          <Button variant="primary" onClick={() => onOpenPlanner(project)}>
            {t("plannerCreatePlan")}
          </Button>
          <Button variant="secondary" icon={<EditIcon width={16} height={16} />} onClick={() => onEdit(project)}>
            {t("edit")}
          </Button>
          <Button variant="danger" icon={<TrashIcon width={16} height={16} />} onClick={() => onDelete(project)}>
            {t("delete")}
          </Button>
        </>
      }
    >
      <dl className="details-grid">
        {rows.map(([label, value]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
    </Dialog>
  );
}
