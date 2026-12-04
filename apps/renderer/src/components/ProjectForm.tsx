import { useState, type FormEvent } from "react";
import type { ProjectCreate } from "@aps/contracts";

import { translate, type Locale } from "../i18n";

interface ProjectFormProps {
  locale: Locale;
  busy: boolean;
  error: string | null;
  onSubmit: (payload: ProjectCreate) => Promise<void> | void;
}

const MAX_TITLE = 200;
const MAX_DESCRIPTION = 4000;
const MAX_AUDIENCE = 500;

export function ProjectForm({ locale, busy, error, onSubmit }: ProjectFormProps) {
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [audience, setAudience] = useState("");
  const [durationDays, setDurationDays] = useState(5);
  const [validationError, setValidationError] = useState<string | null>(null);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!title.trim()) {
      setValidationError(translate(locale, "titleRequired"));
      return;
    }
    setValidationError(null);
    await onSubmit({
      title: title.trim(),
      description: description.trim(),
      target_audience: audience.trim(),
      duration_days: durationDays,
      language: locale,
    });
    setTitle("");
    setDescription("");
    setAudience("");
  };

  return (
    <form className="project-form" onSubmit={handleSubmit} noValidate>
      <div className="field field-wide">
        <label htmlFor="project-title">{translate(locale, "title")}</label>
        <input
          id="project-title"
          name="title"
          value={title}
          maxLength={MAX_TITLE}
          placeholder={translate(locale, "titlePlaceholder")}
          onChange={(event) => setTitle(event.target.value)}
          required
        />
      </div>

      <div className="field field-wide">
        <label htmlFor="project-description">{translate(locale, "description")}</label>
        <textarea
          id="project-description"
          name="description"
          rows={2}
          value={description}
          maxLength={MAX_DESCRIPTION}
          placeholder={translate(locale, "descriptionPlaceholder")}
          onChange={(event) => setDescription(event.target.value)}
        />
      </div>

      <div className="field">
        <label htmlFor="project-audience">{translate(locale, "targetAudience")}</label>
        <input
          id="project-audience"
          name="target_audience"
          value={audience}
          maxLength={MAX_AUDIENCE}
          placeholder={translate(locale, "targetAudiencePlaceholder")}
          onChange={(event) => setAudience(event.target.value)}
        />
      </div>

      <div className="field field-narrow">
        <label htmlFor="project-duration">{translate(locale, "durationDays")}</label>
        <input
          id="project-duration"
          name="duration_days"
          type="number"
          min={1}
          max={60}
          value={durationDays}
          onChange={(event) => setDurationDays(Number(event.target.value))}
        />
      </div>

      <div className="form-actions">
        <button type="submit" className="primary" disabled={busy}>
          {busy ? translate(locale, "creating") : translate(locale, "create")}
        </button>
        {(validationError ?? error) && (
          <p className="form-error" role="alert">
            {validationError ?? error}
          </p>
        )}
      </div>
    </form>
  );
}
