import type { Project } from "@aps/contracts";

import { translate, type Locale } from "../../i18n";
import { Button } from "../ui/Button";
import { Dialog } from "../ui/Dialog";

interface ConfirmDeleteDialogProps {
  project: Project;
  locale: Locale;
  busy: boolean;
  onCancel: () => void;
  onConfirm: () => void;
}

export function ConfirmDeleteDialog({ project, locale, busy, onCancel, onConfirm }: ConfirmDeleteDialogProps) {
  const t = (key: string, values?: Record<string, string | number>) =>
    translate(locale, key, values);

  return (
    <Dialog
      open
      size="sm"
      title={t("deleteTitle")}
      onClose={onCancel}
      closeLabel={t("closeDialog")}
      footer={
        <>
          <Button variant="ghost" onClick={onCancel} disabled={busy}>
            {t("cancel")}
          </Button>
          <Button variant="danger" onClick={onConfirm} disabled={busy} data-testid="confirm-delete">
            {t("deleteConfirm")}
          </Button>
        </>
      }
    >
      <p className="dialog-text">{t("deleteBody", { name: project.name })}</p>
    </Dialog>
  );
}
