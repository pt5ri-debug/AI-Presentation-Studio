import { useId, useState, type ReactNode } from "react";

import { translate, type Locale } from "../../i18n";
import { Button } from "../ui/Button";
import { Dialog } from "../ui/Dialog";
import { SelectField, TextAreaField, TextField } from "../ui/Field";

const LEVELS = ["beginner", "intermediate", "advanced", "expert"] as const;
const BLOOM = ["remember", "understand", "apply", "analyze", "evaluate", "create"] as const;
const PRIORITIES = ["low", "normal", "high", "critical"] as const;

export type T = (key: string, values?: Record<string, string | number>) => string;

export function useT(locale: Locale): T {
  return (key, values) => translate(locale, key, values);
}

export function levelOptions(t: T) {
  return LEVELS.map((value) => ({
    value,
    label: t(`level${value.charAt(0).toUpperCase()}${value.slice(1)}`),
  }));
}

export function languageOptions(t: T) {
  return [
    { value: "en", label: t("langEnglish") },
    { value: "ar", label: t("langArabic") },
    { value: "mixed", label: t("langMixed") },
  ];
}

const SESSION_TYPE_KEYS: Record<string, string> = {
  lecture: "plannerTypeLecture",
  practical_demonstration: "plannerTypePractical",
  workshop: "plannerTypeWorkshop",
  case_study: "plannerTypeCaseStudy",
  group_discussion: "plannerTypeDiscussion",
  assessment: "plannerTypeAssessment",
  review: "plannerTypeReview",
  break: "plannerTypeBreak",
};

export function sessionTypeOptions(t: T) {
  return Object.entries(SESSION_TYPE_KEYS).map(([value, key]) => ({ value, label: t(key) }));
}

export function bloomOptions(t: T) {
  return BLOOM.map((value) => ({
    value,
    label: t(`bloom${value.charAt(0).toUpperCase()}${value.slice(1)}`),
  }));
}

export function priorityOptions(t: T) {
  const keys: Record<string, string> = {
    low: "plannerPriorityLow",
    normal: "plannerPriorityNormal",
    high: "plannerPriorityHigh",
    critical: "plannerPriorityCritical",
  };
  return PRIORITIES.map((value) => ({ value, label: t(keys[value] ?? value) }));
}

function completionOptions(t: T) {
  return [
    { value: "not_started", label: t("plannerCompletionNotStarted") },
    { value: "in_progress", label: t("plannerCompletionInProgress") },
    { value: "complete", label: t("plannerCompletionComplete") },
  ];
}

interface FormDialogProps {
  open: boolean;
  title: string;
  t: T;
  busy?: boolean;
  error?: string | null;
  submitDisabled?: boolean;
  onCancel: () => void;
  onSubmit: () => void;
  children: ReactNode;
}

function FormDialog({
  open,
  title,
  t,
  busy,
  error,
  submitDisabled,
  onCancel,
  onSubmit,
  children,
}: FormDialogProps) {
  return (
    <Dialog
      open={open}
      title={title}
      onClose={onCancel}
      closeLabel={t("closeDialog")}
      footer={
        <>
          <Button variant="ghost" onClick={onCancel}>
            {t("plannerCancel")}
          </Button>
          <Button variant="primary" disabled={busy || submitDisabled} onClick={onSubmit}>
            {busy ? t("saving") : t("plannerSave")}
          </Button>
        </>
      }
    >
      <div className="form-grid">{children}</div>
      {error ? (
        <p className="field-error" role="alert">
          {error}
        </p>
      ) : null}
    </Dialog>
  );
}

export interface PlanFormValues {
  title: string;
  main_subject: string;
  description: string;
  target_audience: string;
  training_level: string;
  training_language: string;
  total_training_days: number;
  daily_training_hours: number;
}

export function PlanFormDialog({
  open,
  t,
  busy,
  error,
  onCancel,
  initial,
  mode,
  onSubmit,
}: {
  open: boolean;
  t: T;
  busy?: boolean;
  error?: string | null;
  onCancel: () => void;
  initial?: Partial<PlanFormValues>;
  mode: "create" | "edit";
  onSubmit: (values: PlanFormValues) => void;
}) {
  const id = useId();
  const [values, setValues] = useState<PlanFormValues>({
    title: initial?.title ?? "",
    main_subject: initial?.main_subject ?? "",
    description: initial?.description ?? "",
    target_audience: initial?.target_audience ?? "",
    training_level: initial?.training_level ?? "intermediate",
    training_language: initial?.training_language ?? "en",
    total_training_days: initial?.total_training_days ?? 5,
    daily_training_hours: initial?.daily_training_hours ?? 6,
  });

  return (
    <FormDialog
      open={open}
      t={t}
      busy={busy}
      error={error}
      submitDisabled={values.title.trim().length === 0}
      title={t(mode === "create" ? "plannerNewPlanTitle" : "plannerEditPlan")}
      onCancel={onCancel}
      onSubmit={() => onSubmit({ ...values, title: values.title.trim() })}
    >
      <TextField
        id={`${id}-title`}
        label={t("plannerPlanTitle")}
        value={values.title}
        placeholder={t("plannerPlanTitlePlaceholder")}
        onChange={(event) => setValues({ ...values, title: event.target.value })}
      />
      <TextField
        id={`${id}-subject`}
        label={t("fieldSubject")}
        value={values.main_subject}
        onChange={(event) => setValues({ ...values, main_subject: event.target.value })}
      />
      <TextField
        id={`${id}-audience`}
        label={t("fieldAudience")}
        value={values.target_audience}
        onChange={(event) => setValues({ ...values, target_audience: event.target.value })}
      />
      <SelectField
        id={`${id}-level`}
        label={t("fieldLevel")}
        value={values.training_level}
        options={levelOptions(t)}
        onChange={(event) => setValues({ ...values, training_level: event.target.value })}
      />
      <SelectField
        id={`${id}-language`}
        label={t("fieldPresentationLanguage")}
        value={values.training_language}
        options={languageOptions(t)}
        onChange={(event) => setValues({ ...values, training_language: event.target.value })}
      />
      <TextField
        id={`${id}-days`}
        label={t("fieldDays")}
        type="number"
        min={1}
        max={60}
        value={values.total_training_days}
        onChange={(event) =>
          setValues({ ...values, total_training_days: Number(event.target.value) || 1 })
        }
      />
      <TextField
        id={`${id}-hours`}
        label={t("plannerDailyHours")}
        type="number"
        min={1}
        max={12}
        step={0.5}
        value={values.daily_training_hours}
        onChange={(event) =>
          setValues({ ...values, daily_training_hours: Number(event.target.value) || 1 })
        }
      />
      <TextAreaField
        id={`${id}-description`}
        label={t("fieldDescription")}
        rows={3}
        value={values.description}
        onChange={(event) => setValues({ ...values, description: event.target.value })}
      />
    </FormDialog>
  );
}

export interface DayFormValues {
  start_time: string;
  end_time: string;
  objectives: string;
  summary: string;
}

export function DayFormDialog({
  open,
  t,
  busy,
  error,
  onCancel,
  initial,
  onSubmit,
}: {
  open: boolean;
  t: T;
  busy?: boolean;
  error?: string | null;
  onCancel: () => void;
  initial?: Partial<DayFormValues>;
  onSubmit: (values: DayFormValues) => void;
}) {
  const id = useId();
  const [values, setValues] = useState<DayFormValues>({
    start_time: initial?.start_time ?? "09:00",
    end_time: initial?.end_time ?? "17:00",
    objectives: initial?.objectives ?? "",
    summary: initial?.summary ?? "",
  });

  return (
    <FormDialog
      open={open}
      t={t}
      busy={busy}
      error={error}
      title={t("plannerEditDay")}
      onCancel={onCancel}
      onSubmit={() => onSubmit(values)}
    >
      <TextField
        id={`${id}-start`}
        label={t("plannerSessionStart")}
        type="time"
        value={values.start_time}
        onChange={(event) => setValues({ ...values, start_time: event.target.value })}
      />
      <TextField
        id={`${id}-end`}
        label={t("plannerSessionEnd")}
        type="time"
        value={values.end_time}
        onChange={(event) => setValues({ ...values, end_time: event.target.value })}
      />
      <TextAreaField
        id={`${id}-objectives`}
        label={t("plannerDayObjectives")}
        rows={2}
        value={values.objectives}
        onChange={(event) => setValues({ ...values, objectives: event.target.value })}
      />
      <TextAreaField
        id={`${id}-summary`}
        label={t("plannerDaySummary")}
        rows={2}
        value={values.summary}
        onChange={(event) => setValues({ ...values, summary: event.target.value })}
      />
    </FormDialog>
  );
}

export interface SessionFormValues {
  title: string;
  description: string;
  start_time: string;
  end_time: string;
  session_type: string;
  trainer_notes: string;
}

export function SessionFormDialog({
  open,
  t,
  busy,
  error,
  onCancel,
  initial,
  mode,
  onSubmit,
}: {
  open: boolean;
  t: T;
  busy?: boolean;
  error?: string | null;
  onCancel: () => void;
  initial?: Partial<SessionFormValues>;
  mode: "create" | "edit";
  onSubmit: (values: SessionFormValues) => void;
}) {
  const id = useId();
  const [values, setValues] = useState<SessionFormValues>({
    title: initial?.title ?? "",
    description: initial?.description ?? "",
    start_time: initial?.start_time ?? "09:00",
    end_time: initial?.end_time ?? "10:00",
    session_type: initial?.session_type ?? "lecture",
    trainer_notes: initial?.trainer_notes ?? "",
  });

  return (
    <FormDialog
      open={open}
      t={t}
      busy={busy}
      error={error}
      submitDisabled={values.title.trim().length === 0}
      title={t(mode === "create" ? "plannerAddSession" : "plannerEditSession")}
      onCancel={onCancel}
      onSubmit={() => onSubmit({ ...values, title: values.title.trim() })}
    >
      <TextField
        id={`${id}-title`}
        label={t("plannerSessionTitle")}
        value={values.title}
        onChange={(event) => setValues({ ...values, title: event.target.value })}
      />
      <SelectField
        id={`${id}-type`}
        label={t("plannerSessionType")}
        value={values.session_type}
        options={sessionTypeOptions(t)}
        onChange={(event) => setValues({ ...values, session_type: event.target.value })}
      />
      <TextField
        id={`${id}-start`}
        label={t("plannerSessionStart")}
        type="time"
        value={values.start_time}
        onChange={(event) => setValues({ ...values, start_time: event.target.value })}
      />
      <TextField
        id={`${id}-end`}
        label={t("plannerSessionEnd")}
        type="time"
        value={values.end_time}
        onChange={(event) => setValues({ ...values, end_time: event.target.value })}
      />
      <TextAreaField
        id={`${id}-description`}
        label={t("plannerSessionDescription")}
        rows={2}
        value={values.description}
        onChange={(event) => setValues({ ...values, description: event.target.value })}
      />
      <TextAreaField
        id={`${id}-notes`}
        label={t("plannerTrainerNotes")}
        rows={2}
        value={values.trainer_notes}
        onChange={(event) => setValues({ ...values, trainer_notes: event.target.value })}
      />
    </FormDialog>
  );
}

export interface TopicFormValues {
  title: string;
  description: string;
  estimated_minutes: number;
  difficulty: string;
  priority: string;
  prerequisites: string;
  is_flexible: boolean;
  completion_status: string;
  trainer_notes: string;
}

export function TopicFormDialog({
  open,
  t,
  busy,
  error,
  onCancel,
  initial,
  mode,
  onSubmit,
}: {
  open: boolean;
  t: T;
  busy?: boolean;
  error?: string | null;
  onCancel: () => void;
  initial?: Partial<TopicFormValues>;
  mode: "create" | "edit" | "subtopic";
  onSubmit: (values: TopicFormValues) => void;
}) {
  const id = useId();
  const [values, setValues] = useState<TopicFormValues>({
    title: initial?.title ?? "",
    description: initial?.description ?? "",
    estimated_minutes: initial?.estimated_minutes ?? 30,
    difficulty: initial?.difficulty ?? "intermediate",
    priority: initial?.priority ?? "normal",
    prerequisites: initial?.prerequisites ?? "",
    is_flexible: initial?.is_flexible ?? false,
    completion_status: initial?.completion_status ?? "not_started",
    trainer_notes: initial?.trainer_notes ?? "",
  });
  const titleKey =
    mode === "subtopic"
      ? "plannerAddSubtopic"
      : mode === "edit"
        ? "plannerEditTopic"
        : "plannerAddTopic";

  return (
    <FormDialog
      open={open}
      t={t}
      busy={busy}
      error={error}
      submitDisabled={values.title.trim().length === 0}
      title={t(titleKey)}
      onCancel={onCancel}
      onSubmit={() => onSubmit({ ...values, title: values.title.trim() })}
    >
      <TextField
        id={`${id}-title`}
        label={t("plannerTopicTitle")}
        value={values.title}
        onChange={(event) => setValues({ ...values, title: event.target.value })}
      />
      <TextField
        id={`${id}-minutes`}
        label={t("plannerTopicMinutes")}
        type="number"
        min={0}
        max={600}
        value={values.estimated_minutes}
        onChange={(event) =>
          setValues({ ...values, estimated_minutes: Number(event.target.value) || 0 })
        }
      />
      <SelectField
        id={`${id}-difficulty`}
        label={t("plannerTopicDifficulty")}
        value={values.difficulty}
        options={levelOptions(t)}
        onChange={(event) => setValues({ ...values, difficulty: event.target.value })}
      />
      <SelectField
        id={`${id}-priority`}
        label={t("plannerTopicPriority")}
        value={values.priority}
        options={priorityOptions(t)}
        onChange={(event) => setValues({ ...values, priority: event.target.value })}
      />
      <SelectField
        id={`${id}-completion`}
        label={t("plannerTopicCompletion")}
        value={values.completion_status}
        options={completionOptions(t)}
        onChange={(event) => setValues({ ...values, completion_status: event.target.value })}
      />
      <label className="checkbox-field" htmlFor={`${id}-flexible`}>
        <input
          id={`${id}-flexible`}
          type="checkbox"
          checked={values.is_flexible}
          onChange={(event) => setValues({ ...values, is_flexible: event.target.checked })}
        />
        <span>{t("plannerTopicFlexible")}</span>
      </label>
      <TextAreaField
        id={`${id}-description`}
        label={t("plannerTopicDescription")}
        rows={2}
        value={values.description}
        onChange={(event) => setValues({ ...values, description: event.target.value })}
      />
      <TextAreaField
        id={`${id}-prerequisites`}
        label={t("plannerTopicPrerequisites")}
        rows={2}
        value={values.prerequisites}
        onChange={(event) => setValues({ ...values, prerequisites: event.target.value })}
      />
    </FormDialog>
  );
}

export interface ObjectiveFormValues {
  description: string;
  measurable_outcome: string;
  bloom_level: string;
  assessment_method: string;
  priority: string;
}

export function ObjectiveFormDialog({
  open,
  t,
  busy,
  error,
  onCancel,
  initial,
  mode,
  onSubmit,
}: {
  open: boolean;
  t: T;
  busy?: boolean;
  error?: string | null;
  onCancel: () => void;
  initial?: Partial<ObjectiveFormValues>;
  mode: "create" | "edit";
  onSubmit: (values: ObjectiveFormValues) => void;
}) {
  const id = useId();
  const [values, setValues] = useState<ObjectiveFormValues>({
    description: initial?.description ?? "",
    measurable_outcome: initial?.measurable_outcome ?? "",
    bloom_level: initial?.bloom_level ?? "understand",
    assessment_method: initial?.assessment_method ?? "",
    priority: initial?.priority ?? "normal",
  });

  return (
    <FormDialog
      open={open}
      t={t}
      busy={busy}
      error={error}
      submitDisabled={values.description.trim().length === 0}
      title={t(mode === "create" ? "plannerAddObjective" : "plannerEditObjective")}
      onCancel={onCancel}
      onSubmit={() => onSubmit({ ...values, description: values.description.trim() })}
    >
      <TextAreaField
        id={`${id}-description`}
        label={t("plannerObjectiveDescription")}
        rows={2}
        value={values.description}
        onChange={(event) => setValues({ ...values, description: event.target.value })}
      />
      <TextAreaField
        id={`${id}-outcome`}
        label={t("plannerObjectiveOutcome")}
        rows={2}
        value={values.measurable_outcome}
        onChange={(event) => setValues({ ...values, measurable_outcome: event.target.value })}
      />
      <SelectField
        id={`${id}-bloom`}
        label={t("plannerObjectiveBloom")}
        value={values.bloom_level}
        options={bloomOptions(t)}
        onChange={(event) => setValues({ ...values, bloom_level: event.target.value })}
      />
      <TextField
        id={`${id}-assessment`}
        label={t("plannerObjectiveAssessment")}
        value={values.assessment_method}
        onChange={(event) => setValues({ ...values, assessment_method: event.target.value })}
      />
      <SelectField
        id={`${id}-priority`}
        label={t("plannerTopicPriority")}
        value={values.priority}
        options={priorityOptions(t)}
        onChange={(event) => setValues({ ...values, priority: event.target.value })}
      />
    </FormDialog>
  );
}

export function ConfirmDialog({
  open,
  t,
  busy,
  title,
  body,
  confirmLabel,
  onCancel,
  onConfirm,
}: {
  open: boolean;
  t: T;
  busy?: boolean;
  title: string;
  body: string;
  confirmLabel: string;
  onCancel: () => void;
  onConfirm: () => void;
}) {
  return (
    <Dialog
      open={open}
      title={title}
      onClose={onCancel}
      closeLabel={t("closeDialog")}
      footer={
        <>
          <Button variant="ghost" onClick={onCancel}>
            {t("plannerCancel")}
          </Button>
          <Button variant="danger" disabled={busy} onClick={onConfirm}>
            {confirmLabel}
          </Button>
        </>
      }
    >
      <p>{body}</p>
    </Dialog>
  );
}
