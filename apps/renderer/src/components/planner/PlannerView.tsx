import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import type { Project, TrainingSessionCreate } from "@aps/contracts";

import { ApiClient, ApiError } from "../../api/client";
import type { Locale } from "../../i18n";
import { Button } from "../ui/Button";
import type { ToastTone } from "../ui/Toast";
import {
  ConfirmDialog,
  DayFormDialog,
  ObjectiveFormDialog,
  PlanFormDialog,
  SessionFormDialog,
  TopicFormDialog,
  useT,
  type DayFormValues,
  type ObjectiveFormValues,
  type PlanFormValues,
  type SessionFormValues,
  type TopicFormValues,
} from "./PlannerForms";
import { PlanOverview, TimeAllocationPanel, ValidationPanel } from "./PlannerPanels";
import { DayPlannerPanel, ObjectivesPanel, TopicBuilderPanel } from "./PlannerEditors";
import type { PlanDay, PlanDetail, PlanObjective, PlanSession, PlanTopic } from "./types";

type Tab = "overview" | "days" | "topics" | "objectives" | "time" | "validation";

type DialogState =
  | { kind: "none" }
  | { kind: "plan"; mode: "create" | "edit" }
  | { kind: "day"; day: PlanDay | null }
  | { kind: "session"; day: PlanDay; session: PlanSession | null }
  | { kind: "topic"; sessionId: string; parentId: string | null; topic: PlanTopic | null }
  | { kind: "objective"; topicId: string; objective: PlanObjective | null }
  | {
      kind: "confirm";
      title: string;
      body: string;
      action: () => Promise<PlanDetail>;
    };

export interface PlannerViewProps {
  client: ApiClient;
  locale: Locale;
  projects: Project[];
  projectId: string | null;
  onProjectChange: (projectId: string) => void;
  onNotify: (tone: ToastTone, message: string) => void;
}

export function PlannerView({
  client,
  locale,
  projects,
  projectId,
  onProjectChange,
  onNotify,
}: PlannerViewProps) {
  const t = useT(locale);
  const [planId, setPlanId] = useState<string | null>(null);
  const [plan, setPlan] = useState<PlanDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [busy, setBusy] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab>("overview");
  const [selectedDayId, setSelectedDayId] = useState<string | null>(null);
  const [selectedTopicId, setSelectedTopicId] = useState<string | null>(null);
  const [topicSessionId, setTopicSessionId] = useState<string | null>(null);
  const [dialog, setDialog] = useState<DialogState>({ kind: "none" });

  const describe = useCallback(
    (error: unknown): string => {
      if (error instanceof ApiError) {
        return error.isNetworkError ? t("networkError") : error.message;
      }
      return error instanceof Error ? error.message : t("saveFailed");
    },
    [t],
  );

  // Effects must not re-run when the parent passes fresh callbacks.
  const notifyRef = useRef(onNotify);
  const describeRef = useRef(describe);
  useEffect(() => {
    notifyRef.current = onNotify;
    describeRef.current = describe;
  }, [describe, onNotify]);

  const loadPlan = useCallback(
    async (id: string) => {
      setLoading(true);
      try {
        const detail = await client.getPlan(id);
        setPlan(detail);
        setSelectedDayId((current) =>
          current && detail.days?.some((day) => day.id === current)
            ? current
            : (detail.days?.[0]?.id ?? null),
        );
      } catch (error) {
        notifyRef.current("error", describeRef.current(error));
        setPlan(null);
      } finally {
        setLoading(false);
      }
    },
    [client],
  );

  useEffect(() => {
    let cancelled = false;
    if (!projectId) {
      setPlan(null);
      setPlanId(null);
      return () => {
        cancelled = true;
      };
    }
    setLoading(true);
    client
      .listPlans(projectId)
      .then((list) => {
        if (cancelled) return;
        const next = list.items[0]?.id ?? null;
        setPlanId(next);
        if (!next) {
          setPlan(null);
        }
      })
      .catch((error) => {
        if (!cancelled) {
          notifyRef.current("error", describeRef.current(error));
          setPlan(null);
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [client, projectId]);

  useEffect(() => {
    if (planId) {
      void loadPlan(planId);
    }
  }, [planId, loadPlan]);

  const run = useCallback(
    async (action: () => Promise<PlanDetail>, closeDialog = true) => {
      setBusy(true);
      setFormError(null);
      try {
        const detail = await action();
        setPlan(detail);
        setPlanId(detail.id);
        setSelectedDayId((current) =>
          current && detail.days?.some((day) => day.id === current)
            ? current
            : (detail.days?.[0]?.id ?? null),
        );
        if (closeDialog) {
          setDialog({ kind: "none" });
        }
        return true;
      } catch (error) {
        if (error instanceof ApiError && error.details.requires_confirmation) {
          setFormError(null);
          setDialog({
            kind: "confirm",
            title: t("plannerDelete"),
            body: error.message,
            action: () => action(),
          });
          return false;
        }
        const message = describe(error);
        setFormError(message);
        if (dialog.kind !== "none") {
          return false;
        }
        onNotify("error", message);
        return false;
      } finally {
        setBusy(false);
      }
    },
    [describe, dialog.kind, onNotify, t],
  );

  const move = useCallback(
    async (ids: string[], index: number, direction: -1 | 1, apply: (ids: string[]) => Promise<PlanDetail>) => {
      const target = index + direction;
      if (target < 0 || target >= ids.length) {
        return;
      }
      const next = [...ids];
      const current = next[index]!;
      next[index] = next[target]!;
      next[target] = current;
      await run(() => apply(next), false);
    },
    [run],
  );

  const openCreatePlan = () => {
    setFormError(null);
    setDialog({ kind: "plan", mode: "create" });
  };

  const days = plan?.days ?? [];
  const currentDay = days.find((day) => day.id === selectedDayId) ?? days[0] ?? null;

  const tabs = useMemo(
    () =>
      [
        { id: "overview" as Tab, label: t("plannerTabOverview") },
        { id: "days" as Tab, label: t("plannerTabDays") },
        { id: "topics" as Tab, label: t("plannerTabTopics") },
        { id: "objectives" as Tab, label: t("plannerTabObjectives") },
        { id: "time" as Tab, label: t("plannerTabTime") },
        { id: "validation" as Tab, label: t("plannerTabValidation") },
      ],
    [t],
  );

  const projectSelect = (
    <label className="inline-field">
      <span>{t("plannerProjectLabel")}</span>
      <select
        value={projectId ?? ""}
        onChange={(event) => onProjectChange(event.target.value)}
        aria-label={t("plannerProjectLabel")}
      >
        <option value="">{t("plannerNoProject")}</option>
        {projects.map((project) => (
          <option key={project.id} value={project.id}>
            {project.name}
          </option>
        ))}
      </select>
    </label>
  );

  if (!projectId) {
    return <section className="planner-shell">{projectSelect}</section>;
  }

  return (
    <section className="planner-shell">
      <header className="planner-header">
        {projectSelect}
        {plan ? (
          <div className="planner-header-actions">
            <strong>{plan.title}</strong>
            <span className="muted">{t("plannerRevision", { revision: plan.revision ?? 1 })}</span>
          </div>
        ) : null}
      </header>

      {loading && !plan ? <p className="empty-note">{t("plannerLoading")}</p> : null}

      {!loading && !plan ? (
        <div className="planner-empty">
          <h2>{t("plannerEmptyTitle")}</h2>
          <p className="muted">{t("plannerEmptyBody")}</p>
          <Button variant="primary" onClick={openCreatePlan}>
            {t("plannerCreatePlan")}
          </Button>
        </div>
      ) : null}

      {plan ? (
        <>
          <nav className="planner-tabs" aria-label={t("plannerTitle")}>
            {tabs.map((item) => (
              <button
                key={item.id}
                type="button"
                className="planner-tab"
                data-active={tab === item.id}
                aria-current={tab === item.id ? "page" : undefined}
                onClick={() => setTab(item.id)}
              >
                {item.label}
                {item.id === "validation" && plan.validation.error_count ? (
                  <span className="tab-badge">{plan.validation.error_count}</span>
                ) : null}
                {item.id === "validation" &&
                !plan.validation.error_count &&
                plan.validation.warning_count ? (
                  <span className="tab-badge tab-badge-warn">
                    {plan.validation.warning_count}
                  </span>
                ) : null}
              </button>
            ))}
          </nav>

          {tab === "overview" ? (
            <PlanOverview
              plan={plan}
              locale={locale}
              busy={busy}
              onEdit={() => setDialog({ kind: "plan", mode: "edit" })}
              onApprove={() =>
                void run(async () => {
                  const detail = await client.approvePlan(plan.id);
                  onNotify("success", t("plannerApproved"));
                  return detail;
                })
              }
              onSubmitReview={() =>
                void run(() => client.updatePlan(plan.id, { status: "under_review" }))
              }
              onDuplicate={() =>
                void run(async () => {
                  const copy = await client.duplicatePlan(plan.id);
                  onNotify("success", t("duplicatedSuccess"));
                  return copy;
                })
              }
              onArchive={() =>
                void run(async () => {
                  const archived = await client.archivePlan(plan.id);
                  onNotify("success", t("plannerSaved"));
                  return archived;
                })
              }
              onOpenValidation={() => setTab("validation")}
            />
          ) : null}

          {tab === "days" ? (
            <DayPlannerPanel
              plan={plan}
              locale={locale}
              selectedDayId={currentDay?.id ?? null}
              onSelectDay={setSelectedDayId}
              onAddDay={() =>
                void run(() =>
                  client.addDay(plan.id, {
                    day_number: days.length + 1,
                    start_time: "09:00",
                    end_time: "17:00",
                  }),
                )
              }
              onEditDay={(day) => setDialog({ kind: "day", day })}
              onDeleteDay={(day) =>
                void run(() => client.deleteDay(day.id)).then((ok) => {
                  if (!ok) {
                    setDialog({
                      kind: "confirm",
                      title: t("plannerDeleteDay"),
                      body: t("plannerDeleteConfirm"),
                      action: () => client.deleteDay(day.id, true),
                    });
                  }
                })
              }
              onDuplicateDay={(day) => void run(() => client.duplicateDay(day.id))}
              onMoveDay={(day, direction) =>
                void move(
                  days.map((item) => item.id),
                  days.findIndex((item) => item.id === day.id),
                  direction,
                  (ids) => client.reorderDays(plan.id, ids),
                )
              }
              onAddSession={(day) =>
                setDialog({ kind: "session", day, session: null })
              }
              onEditSession={(_day, session) =>
                setDialog({ kind: "session", day: currentDay ?? _day, session })
              }
              onDeleteSession={(day, session) =>
                void run(() => client.deleteSession(session.id)).then((ok) => {
                  if (!ok) {
                    setDialog({
                      kind: "confirm",
                      title: t("plannerDeleteSession"),
                      body: t("plannerDeleteConfirm"),
                      action: () => client.deleteSession(session.id, true),
                    });
                  }
                  void day;
                })
              }
              onDuplicateSession={(_day, session) =>
                void run(() => client.duplicateSession(session.id))
              }
              onMoveSession={(day, session, direction) =>
                void move(
                  (day.sessions ?? []).map((item) => item.id),
                  (day.sessions ?? []).findIndex((item) => item.id === session.id),
                  direction,
                  (ids) => client.reorderSessions(day.id, ids),
                )
              }
              onManageTopics={(_day, session) => {
                setTopicSessionId(session.id);
                setTab("topics");
              }}
            />
          ) : null}

          {tab === "topics" ? (
            <TopicBuilderPanel
              plan={plan}
              locale={locale}
              initialSessionId={topicSessionId}
              onAddTopic={(sessionId) =>
                setDialog({ kind: "topic", sessionId, parentId: null, topic: null })
              }
              onAddSubtopic={(topic) =>
                setDialog({
                  kind: "topic",
                  sessionId: topic.session_id,
                  parentId: topic.id,
                  topic: null,
                })
              }
              onEditTopic={(topic) =>
                setDialog({
                  kind: "topic",
                  sessionId: topic.session_id,
                  parentId: topic.parent_id ?? null,
                  topic,
                })
              }
              onDeleteTopic={(topic) =>
                void run(() => client.deleteTopic(topic.id)).then((ok) => {
                  if (!ok) {
                    setDialog({
                      kind: "confirm",
                      title: t("plannerDeleteTopic"),
                      body: t("plannerDeleteConfirm"),
                      action: () => client.deleteTopic(topic.id, true),
                    });
                  }
                })
              }
              onDuplicateTopic={(topic) => void run(() => client.duplicateTopic(topic.id))}
              onMoveTopic={(topic, direction) => {
                const session = (plan.days ?? [])
                  .flatMap((day) => day.sessions ?? [])
                  .find((item) => item.id === topic.session_id);
                const siblings = topic.parent_id
                  ? findTopic(session?.topics ?? [], topic.parent_id)?.children ?? []
                  : session?.topics ?? [];
                void move(
                  siblings.map((item) => item.id),
                  siblings.findIndex((item) => item.id === topic.id),
                  direction,
                  (ids) => client.reorderTopics(topic.session_id, ids, topic.parent_id ?? null),
                );
              }}
              onOpenObjectives={(topic) => {
                setSelectedTopicId(topic.id);
                setTab("objectives");
              }}
            />
          ) : null}

          {tab === "objectives" ? (
            <ObjectivesPanel
              plan={plan}
              locale={locale}
              selectedTopicId={selectedTopicId}
              onSelectTopic={setSelectedTopicId}
              onAddObjective={(topicId) =>
                setDialog({ kind: "objective", topicId, objective: null })
              }
              onEditObjective={(objective) =>
                setDialog({
                  kind: "objective",
                  topicId: objective.topic_id,
                  objective,
                })
              }
              onDeleteObjective={(objective) =>
                void run(() => client.deleteObjective(objective.id))
              }
            />
          ) : null}

          {tab === "time" ? <TimeAllocationPanel plan={plan} locale={locale} /> : null}

          {tab === "validation" ? (
            <ValidationPanel
              plan={plan}
              locale={locale}
              onNavigate={(issue) => {
                if (issue.target_type === "day") {
                  setSelectedDayId(issue.target_id ?? null);
                  setTab("days");
                } else if (issue.target_type === "session") {
                  const day = (plan.days ?? []).find((item) =>
                    (item.sessions ?? []).some((session) => session.id === issue.target_id),
                  );
                  if (day) {
                    setSelectedDayId(day.id);
                  }
                  setTab("days");
                } else if (issue.target_type === "topic") {
                  setSelectedTopicId(issue.target_id ?? null);
                  setTab("topics");
                }
              }}
            />
          ) : null}
        </>
      ) : null}

      {dialog.kind === "plan" ? (
        <PlanFormDialog
          open
          t={t}
          mode={dialog.mode}
          busy={busy}
          error={formError}
          initial={
            dialog.mode === "edit" && plan
              ? {
                  title: plan.title,
                  main_subject: plan.main_subject ?? "",
                  description: plan.description ?? "",
                  target_audience: plan.target_audience ?? "",
                  training_level: plan.training_level ?? "intermediate",
                  training_language: plan.training_language ?? "en",
                  total_training_days: plan.total_training_days ?? 1,
                  daily_training_hours: plan.daily_training_hours ?? 6,
                }
              : undefined
          }
          onCancel={() => setDialog({ kind: "none" })}
          onSubmit={(values: PlanFormValues) => {
            if (dialog.mode === "create") {
              if (!projectId) return;
              void run(() =>
                client.createPlan(projectId, {
                  title: values.title,
                  main_subject: values.main_subject,
                  description: values.description,
                  target_audience: values.target_audience,
                  training_level: values.training_level as "beginner",
                  training_language: values.training_language as "en",
                  total_training_days: values.total_training_days,
                  daily_training_hours: values.daily_training_hours,
                }),
              );
              return;
            }
            if (plan) {
              void run(() =>
                client.updatePlan(plan.id, {
                  title: values.title,
                  main_subject: values.main_subject,
                  description: values.description,
                  target_audience: values.target_audience,
                  training_level: values.training_level as "beginner",
                  training_language: values.training_language as "en",
                  total_training_days: values.total_training_days,
                  daily_training_hours: values.daily_training_hours,
                  expected_revision: plan.revision,
                }),
              );
            }
          }}
        />
      ) : null}

      {dialog.kind === "day" && dialog.day ? (
        <DayFormDialog
          open
          t={t}
          busy={busy}
          error={formError}
          initial={{
            start_time: dialog.day.start_time ?? "09:00",
            end_time: dialog.day.end_time ?? "17:00",
            objectives: dialog.day.objectives ?? "",
            summary: dialog.day.summary ?? "",
          }}
          onCancel={() => setDialog({ kind: "none" })}
          onSubmit={(values: DayFormValues) =>
            void run(() => client.updateDay(dialog.day!.id, values))
          }
        />
      ) : null}

      {dialog.kind === "session" ? (
        <SessionFormDialog
          open
          t={t}
          mode={dialog.session ? "edit" : "create"}
          busy={busy}
          error={formError}
          initial={
            dialog.session
              ? {
                  title: dialog.session.title,
                  description: dialog.session.description ?? "",
                  start_time: dialog.session.start_time ?? "09:00",
                  end_time: dialog.session.end_time ?? "10:00",
                  session_type: dialog.session.session_type ?? "lecture",
                  trainer_notes: dialog.session.trainer_notes ?? "",
                }
              : undefined
          }
          onCancel={() => setDialog({ kind: "none" })}
          onSubmit={(values: SessionFormValues) => {
            if (dialog.session) {
              void run(() =>
                client.updateSession(dialog.session!.id, {
                  ...values,
                  session_type: values.session_type as TrainingSessionCreate["session_type"],
                }),
              );
              return;
            }
            void run(() =>
              client.addSession(dialog.day.id, {
                ...values,
                session_type: values.session_type as TrainingSessionCreate["session_type"],
              }),
            );
          }}
        />
      ) : null}

      {dialog.kind === "topic" ? (
        <TopicFormDialog
          open
          t={t}
          mode={dialog.topic ? "edit" : dialog.parentId ? "subtopic" : "create"}
          busy={busy}
          error={formError}
          initial={
            dialog.topic
              ? {
                  title: dialog.topic.title,
                  description: dialog.topic.description ?? "",
                  estimated_minutes: dialog.topic.estimated_minutes ?? 0,
                  difficulty: dialog.topic.difficulty ?? "intermediate",
                  priority: dialog.topic.priority ?? "normal",
                  prerequisites: dialog.topic.prerequisites ?? "",
                  is_flexible: dialog.topic.is_flexible ?? false,
                  completion_status: dialog.topic.completion_status ?? "not_started",
                  trainer_notes: dialog.topic.trainer_notes ?? "",
                }
              : undefined
          }
          onCancel={() => setDialog({ kind: "none" })}
          onSubmit={(values: TopicFormValues) => {
            if (dialog.topic) {
              void run(() =>
                client.updateTopic(dialog.topic!.id, {
                  ...values,
                  difficulty: values.difficulty as "beginner",
                  priority: values.priority as "normal",
                  completion_status: values.completion_status as "not_started",
                }),
              );
              return;
            }
            void run(() =>
              client.addTopic(dialog.sessionId, {
                ...values,
                parent_id: dialog.parentId,
                difficulty: values.difficulty as "beginner",
                priority: values.priority as "normal",
                completion_status: values.completion_status as "not_started",
              }),
            );
          }}
        />
      ) : null}

      {dialog.kind === "objective" ? (
        <ObjectiveFormDialog
          open
          t={t}
          mode={dialog.objective ? "edit" : "create"}
          busy={busy}
          error={formError}
          initial={
            dialog.objective
              ? {
                  description: dialog.objective.description,
                  measurable_outcome: dialog.objective.measurable_outcome ?? "",
                  bloom_level: dialog.objective.bloom_level ?? "understand",
                  assessment_method: dialog.objective.assessment_method ?? "",
                  priority: dialog.objective.priority ?? "normal",
                }
              : undefined
          }
          onCancel={() => setDialog({ kind: "none" })}
          onSubmit={(values: ObjectiveFormValues) => {
            if (dialog.objective) {
              void run(() =>
                client.updateObjective(dialog.objective!.id, {
                  ...values,
                  bloom_level: values.bloom_level as "understand",
                  priority: values.priority as "normal",
                }),
              );
              return;
            }
            void run(() =>
              client.addObjective(dialog.topicId, {
                ...values,
                bloom_level: values.bloom_level as "understand",
                priority: values.priority as "normal",
              }),
            );
          }}
        />
      ) : null}

      {dialog.kind === "confirm" ? (
        <ConfirmDialog
          open
          t={t}
          busy={busy}
          title={dialog.title}
          body={dialog.body}
          confirmLabel={t("plannerConfirmDelete")}
          onCancel={() => setDialog({ kind: "none" })}
          onConfirm={() => {
            const action = dialog.action;
            void run(action);
          }}
        />
      ) : null}
    </section>
  );
}

function findTopic(topics: PlanTopic[], id: string): PlanTopic | null {
  for (const topic of topics) {
    if (topic.id === id) {
      return topic;
    }
    const found = findTopic(topic.children ?? [], id);
    if (found) {
      return found;
    }
  }
  return null;
}
