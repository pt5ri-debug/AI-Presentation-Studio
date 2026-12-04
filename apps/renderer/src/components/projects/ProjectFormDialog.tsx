import { useEffect, useState, type FormEvent } from "react";
import type { Project, ProjectCreate, ProjectUpdate } from "@aps/contracts";

import { translate, type Locale } from "../../i18n";
import { chooseProjectDirectory, hasDesktopBridge } from "../../runtime";
import { Button } from "../ui/Button";
import { Dialog } from "../ui/Dialog";
import { SelectField, TextAreaField, TextField } from "../ui/Field";
import { FolderIcon } from "../ui/Icons";

export type FormMode = "create" | "edit" | "rename";

interface ProjectFormDialogProps {
  mode: FormMode;
  project: Project | null;
  locale: Locale;
  busy: boolean;
  error: string | null;
  onCancel: () => void;
  onCreate: (payload: ProjectCreate) => void;
  onUpdate: (payload: ProjectUpdate) => void;
}

interface FormValues {
  name: string;
  description: string;
  main_subject: string;
  presentation_language: "en" | "ar" | "mixed";
  interface_language: "en" | "ar";
  target_audience: string;
  training_level: "beginner" | "intermediate" | "advanced" | "expert";
  training_days: number;
  location: string;
}

const emptyValues: FormValues = {
  name: "",
  description: "",
  main_subject: "",
  presentation_language: "en",
  interface_language: "en",
  target_audience: "",
  training_level: "intermediate",
  training_days: 5,
  location: "",
};

function fromProject(project: Project | null, locale: Locale): FormValues {
  if (!project) {
    return { ...emptyValues, interface_language: locale };
  }
  return {
    name: project.name,
    description: project.description ?? "",
    main_subject: project.main_subject ?? "",
    presentation_language: project.presentation_language ?? "en",
    interface_language: project.interface_language ?? locale,
    target_audience: project.target_audience ?? "",
    training_level: project.training_level ?? "intermediate",
    training_days: project.training_days ?? 5,
    location: project.location ?? "",
  };
}

export function ProjectFormDialog({
  mode,
  project,
  locale,
  busy,
  error,
  onCancel,
  onCreate,
  onUpdate,
}: ProjectFormDialogProps) {
  const t = (key: string) => translate(locale, key);
  const [values, setValues] = useState<FormValues>(() => fromProject(project, locale));
  const [nameError, setNameError] = useState<string | null>(null);
  const [daysError, setDaysError] = useState<string | null>(null);

  useEffect(() => {
    setValues(fromProject(project, locale));
    setNameError(null);
    setDaysError(null);
  }, [project, mode, locale]);

  const set = <K extends keyof FormValues>(key: K, value: FormValues[K]) =>
    setValues((current) => ({ ...current, [key]: value }));

  const title =
    mode === "create" ? t("formCreateTitle") : mode === "rename" ? t("formRenameTitle") : t("formEditTitle");

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const trimmed = values.name.trim();
    let valid = true;
    if (!trimmed) {
      setNameError(t("nameRequired"));
      valid = false;
    } else if (trimmed.length > 200) {
      setNameError(t("nameTooLong"));
      valid = false;
    } else {
      setNameError(null);
    }
    if (mode !== "rename" && (values.training_days < 1 || values.training_days > 60)) {
      setDaysError(t("daysRange"));
      valid = false;
    } else {
      setDaysError(null);
    }
    if (!valid) {
      return;
    }

    if (mode === "rename") {
      onUpdate({ name: trimmed });
      return;
    }

    const payload: ProjectCreate = {
      name: trimmed,
      description: values.description.trim(),
      main_subject: values.main_subject.trim(),
      presentation_language: values.presentation_language,
      interface_language: values.interface_language,
      target_audience: values.target_audience.trim(),
      training_level: values.training_level,
      training_days: values.training_days,
      location: values.location.trim(),
    };

    if (mode === "create") {
      onCreate(payload);
    } else {
      onUpdate(payload);
    }
  };

  const browse = async () => {
    const directory = await chooseProjectDirectory();
    if (directory) {
      set("location", directory);
    }
  };

  const languageOptions = [
    { value: "en", label: t("langEnglish") },
    { value: "ar", label: t("langArabic") },
  ];
  const presentationOptions = [...languageOptions, { value: "mixed", label: t("langMixed") }];
  const levelOptions = [
    { value: "beginner", label: t("levelBeginner") },
    { value: "intermediate", label: t("levelIntermediate") },
    { value: "advanced", label: t("levelAdvanced") },
    { value: "expert", label: t("levelExpert") },
  ];

  return (
    <Dialog
      open
      title={title}
      description={mode === "rename" ? t("renameHint") : undefined}
      onClose={onCancel}
      closeLabel={t("closeDialog")}
      size="lg"
      footer={
        <>
          <Button variant="ghost" onClick={onCancel} disabled={busy}>
            {t("cancel")}
          </Button>
          <Button type="submit" form="project-form" variant="primary" disabled={busy}>
            {busy ? (mode === "create" ? t("creating") : t("saving")) : mode === "create" ? t("create") : t("saveChanges")}
          </Button>
        </>
      }
    >
      <form id="project-form" className="project-form" onSubmit={handleSubmit} noValidate>
        {error ? (
          <p className="form-banner" role="alert">
            {error}
          </p>
        ) : null}

        <TextField
          id="project-name"
          label={t("fieldName")}
          value={values.name}
          maxLength={200}
          placeholder={t("fieldNamePlaceholder")}
          error={nameError}
          onChange={(event) => set("name", event.target.value)}
          required
        />

        {mode !== "rename" ? (
          <>
            <TextAreaField
              id="project-description"
              label={t("fieldDescription")}
              rows={3}
              maxLength={4000}
              value={values.description}
              placeholder={t("fieldDescriptionPlaceholder")}
              onChange={(event) => set("description", event.target.value)}
            />

            <div className="form-grid">
              <TextField
                id="project-subject"
                label={t("fieldSubject")}
                value={values.main_subject}
                maxLength={200}
                placeholder={t("fieldSubjectPlaceholder")}
                onChange={(event) => set("main_subject", event.target.value)}
              />
              <TextField
                id="project-audience"
                label={t("fieldAudience")}
                value={values.target_audience}
                maxLength={500}
                placeholder={t("fieldAudiencePlaceholder")}
                onChange={(event) => set("target_audience", event.target.value)}
              />
              <SelectField
                id="project-presentation-language"
                label={t("fieldPresentationLanguage")}
                value={values.presentation_language}
                options={presentationOptions}
                onChange={(event) =>
                  set("presentation_language", event.target.value as FormValues["presentation_language"])
                }
              />
              <SelectField
                id="project-interface-language"
                label={t("fieldInterfaceLanguage")}
                value={values.interface_language}
                options={languageOptions}
                onChange={(event) =>
                  set("interface_language", event.target.value as FormValues["interface_language"])
                }
              />
              <SelectField
                id="project-level"
                label={t("fieldLevel")}
                value={values.training_level}
                options={levelOptions}
                onChange={(event) =>
                  set("training_level", event.target.value as FormValues["training_level"])
                }
              />
              <TextField
                id="project-days"
                label={t("fieldDays")}
                type="number"
                min={1}
                max={60}
                value={values.training_days}
                error={daysError}
                onChange={(event) => set("training_days", Number(event.target.value))}
              />
            </div>

            <div className="field">
              <label htmlFor="project-location">{t("fieldLocation")}</label>
              <div className="input-with-button">
                <input
                  id="project-location"
                  value={values.location}
                  maxLength={1000}
                  placeholder={t("fieldLocationPlaceholder")}
                  onChange={(event) => set("location", event.target.value)}
                />
                {hasDesktopBridge() ? (
                  <Button variant="secondary" icon={<FolderIcon width={16} height={16} />} onClick={() => void browse()}>
                    {t("browse")}
                  </Button>
                ) : null}
              </div>
            </div>
          </>
        ) : null}
      </form>
    </Dialog>
  );
}
