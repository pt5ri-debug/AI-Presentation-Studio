import { useEffect, useMemo, useState } from "react";

import type { Locale } from "../../i18n";
import { Button } from "../ui/Button";
import { formatDuration, StatusPill } from "./PlannerPanels";
import { sessionTypeOptions, useT } from "./PlannerForms";
import {
  flattenTopics,
  sessionMinutes,
  type PlanDay,
  type PlanDetail,
  type PlanObjective,
  type PlanSession,
  type PlanTopic,
} from "./types";

export function DayPlannerPanel({
  plan,
  locale,
  selectedDayId,
  onSelectDay,
  onAddDay,
  onEditDay,
  onDeleteDay,
  onDuplicateDay,
  onMoveDay,
  onAddSession,
  onEditSession,
  onDeleteSession,
  onDuplicateSession,
  onMoveSession,
  onManageTopics,
}: {
  plan: PlanDetail;
  locale: Locale;
  selectedDayId: string | null;
  onSelectDay: (dayId: string) => void;
  onAddDay: () => void;
  onEditDay: (day: PlanDay) => void;
  onDeleteDay: (day: PlanDay) => void;
  onDuplicateDay: (day: PlanDay) => void;
  onMoveDay: (day: PlanDay, direction: -1 | 1) => void;
  onAddSession: (day: PlanDay) => void;
  onEditSession: (day: PlanDay, session: PlanSession) => void;
  onDeleteSession: (day: PlanDay, session: PlanSession) => void;
  onDuplicateSession: (day: PlanDay, session: PlanSession) => void;
  onMoveSession: (day: PlanDay, session: PlanSession, direction: -1 | 1) => void;
  onManageTopics: (day: PlanDay, session: PlanSession) => void;
}) {
  const t = useT(locale);
  const days = plan.days ?? [];
  const day = days.find((item) => item.id === selectedDayId) ?? days[0];
  const typeLabels = new Map(sessionTypeOptions(t).map((option) => [option.value, option.label]));

  return (
    <section className="planner-days">
      <div className="day-tabs" role="tablist">
        {days.map((item, index) => (
          <div
            key={item.id}
            role="tab"
            tabIndex={0}
            aria-selected={item.id === day?.id}
            className="day-tab"
            data-active={item.id === day?.id}
            onClick={() => onSelectDay(item.id)}
            onKeyDown={(event) => {
              if (event.key === "Enter" || event.key === " ") {
                event.preventDefault();
                onSelectDay(item.id);
              }
            }}
          >
            <span className="day-tab-label">{t("plannerDay", { number: item.day_number })}</span>
            <span className="muted">
              <span className="time-value" dir="ltr">
                {item.start_time}–{item.end_time}
              </span>
            </span>
            <span className="day-tab-meta">
              {t("plannerSessionsCount", { count: item.sessions?.length ?? 0 })}
            </span>
            <span className="day-tab-order">
              <button
                type="button"
                className="icon-btn"
                aria-label={t("plannerMoveUp")}
                disabled={index === 0}
                onClick={(event) => {
                  event.stopPropagation();
                  onMoveDay(item, -1);
                }}
              >
                ↑
              </button>
              <button
                type="button"
                className="icon-btn"
                aria-label={t("plannerMoveDown")}
                disabled={index === days.length - 1}
                onClick={(event) => {
                  event.stopPropagation();
                  onMoveDay(item, 1);
                }}
              >
                ↓
              </button>
            </span>
          </div>
        ))}
        <Button variant="secondary" onClick={onAddDay}>
          {t("plannerAddDay")}
        </Button>
      </div>

      {!day ? (
        <p className="empty-note">{t("plannerNoDays")}</p>
      ) : (
        <article className="day-card">
          <header className="day-card-head">
            <div>
              <h2>
                {t("plannerDay", { number: day.day_number })}
                <span className="muted">
                  {" "}
                  ·{" "}
                  <span className="time-value" dir="ltr">
                    {day.start_time}–{day.end_time}
                  </span>
                </span>
              </h2>
              {day.objectives ? <p className="muted">{day.objectives}</p> : null}
            </div>
            <div className="day-card-actions">
              <Button variant="ghost" onClick={() => onEditDay(day)}>
                {t("plannerEditDay")}
              </Button>
              <Button variant="ghost" onClick={() => onDuplicateDay(day)}>
                {t("plannerDuplicateDay")}
              </Button>
              <Button variant="ghost" onClick={() => onDeleteDay(day)}>
                {t("plannerDeleteDay")}
              </Button>
              <Button variant="primary" onClick={() => onAddSession(day)}>
                {t("plannerAddSession")}
              </Button>
            </div>
          </header>

          {(day.sessions ?? []).length === 0 ? (
            <p className="empty-note">{t("plannerNoSessions")}</p>
          ) : (
            <ul className="session-list">
              {(day.sessions ?? []).map((session, index) => {
                const minutes = sessionMinutes(session.start_time, session.end_time);
                const topicCount = flattenTopics(session.topics ?? []).length;
                return (
                  <li key={session.id} className="session-card">
                    <div className="session-time">
                      <strong className="time-value" dir="ltr">
                        {session.start_time}
                      </strong>
                      <span className="time-value" dir="ltr">
                        {session.end_time}
                      </span>
                      <span className="muted">{formatDuration(locale, minutes)}</span>
                    </div>
                    <div className="session-body">
                      <div className="session-title-row">
                        <h3>{session.title}</h3>
                        <span className="pill pill-muted">
                          {typeLabels.get(session.session_type ?? "lecture") ?? session.session_type}
                        </span>
                        <span className="muted">
                          {t("plannerSessionsCount", { count: topicCount })}
                        </span>
                      </div>
                      {session.description ? (
                        <p className="muted session-description">{session.description}</p>
                      ) : null}
                    </div>
                    <div className="session-actions">
                      <Button variant="ghost" onClick={() => onManageTopics(day, session)}>
                        {t("plannerManageTopics")}
                      </Button>
                      <Button variant="ghost" onClick={() => onEditSession(day, session)}>
                        {t("plannerEdit")}
                      </Button>
                      <Button variant="ghost" onClick={() => onDuplicateSession(day, session)}>
                        {t("plannerDuplicate")}
                      </Button>
                      <Button variant="ghost" onClick={() => onDeleteSession(day, session)}>
                        {t("plannerDelete")}
                      </Button>
                      <div className="order-buttons">
                        <button
                          type="button"
                          className="icon-btn"
                          aria-label={t("plannerMoveUp")}
                          disabled={index === 0}
                          onClick={() => onMoveSession(day, session, -1)}
                        >
                          ↑
                        </button>
                        <button
                          type="button"
                          className="icon-btn"
                          aria-label={t("plannerMoveDown")}
                          disabled={index === (day.sessions ?? []).length - 1}
                          onClick={() => onMoveSession(day, session, 1)}
                        >
                          ↓
                        </button>
                      </div>
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </article>
      )}
    </section>
  );
}

function TopicNode({
  topic,
  depth,
  locale,
  onAddSubtopic,
  onEditTopic,
  onDeleteTopic,
  onDuplicateTopic,
  onMoveTopic,
  onOpenObjectives,
  isFirst,
  isLast,
}: {
  topic: PlanTopic;
  depth: number;
  locale: Locale;
  onAddSubtopic: (topic: PlanTopic) => void;
  onEditTopic: (topic: PlanTopic) => void;
  onDeleteTopic: (topic: PlanTopic) => void;
  onDuplicateTopic: (topic: PlanTopic) => void;
  onMoveTopic: (topic: PlanTopic, direction: -1 | 1) => void;
  onOpenObjectives: (topic: PlanTopic) => void;
  isFirst: boolean;
  isLast: boolean;
}) {
  const t = useT(locale);
  const objectives = topic.objectives?.length ?? 0;
  return (
    <>
      <li className="topic-row" style={{ paddingInlineStart: `${depth * 22}px` }}>
        <div className="topic-main">
          <span className="topic-title">{topic.title}</span>
          <span className="muted">{formatDuration(locale, topic.estimated_minutes ?? 0)}</span>
          {topic.is_flexible ? <span className="pill pill-muted">{t("plannerTopicFlexible")}</span> : null}
          <span className="pill pill-muted">
            {t(`plannerCompletion${(topic.completion_status ?? "not_started")
              .split("_")
              .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
              .join("")}`)}
          </span>
          <span className="muted">
            {objectives} · {t("plannerTabObjectives")}
          </span>
        </div>
        <div className="topic-actions">
          <Button variant="ghost" onClick={() => onAddSubtopic(topic)}>
            {t("plannerAddSubtopic")}
          </Button>
          <Button variant="ghost" onClick={() => onOpenObjectives(topic)}>
            {t("plannerManageObjectives")}
          </Button>
          <Button variant="ghost" onClick={() => onEditTopic(topic)}>
            {t("plannerEdit")}
          </Button>
          <Button variant="ghost" onClick={() => onDuplicateTopic(topic)}>
            {t("plannerDuplicate")}
          </Button>
          <Button variant="ghost" onClick={() => onDeleteTopic(topic)}>
            {t("plannerDelete")}
          </Button>
          <div className="order-buttons">
            <button
              type="button"
              className="icon-btn"
              aria-label={t("plannerMoveUp")}
              disabled={isFirst}
              onClick={() => onMoveTopic(topic, -1)}
            >
              ↑
            </button>
            <button
              type="button"
              className="icon-btn"
              aria-label={t("plannerMoveDown")}
              disabled={isLast}
              onClick={() => onMoveTopic(topic, 1)}
            >
              ↓
            </button>
          </div>
        </div>
      </li>
      {(topic.children ?? []).map((child, index) => (
        <TopicNode
          key={child.id}
          topic={child}
          depth={depth + 1}
          locale={locale}
          onAddSubtopic={onAddSubtopic}
          onEditTopic={onEditTopic}
          onDeleteTopic={onDeleteTopic}
          onDuplicateTopic={onDuplicateTopic}
          onMoveTopic={onMoveTopic}
          onOpenObjectives={onOpenObjectives}
          isFirst={index === 0}
          isLast={index === (topic.children ?? []).length - 1}
        />
      ))}
    </>
  );
}

export function TopicBuilderPanel({
  plan,
  locale,
  initialSessionId,
  onAddTopic,
  onAddSubtopic,
  onEditTopic,
  onDeleteTopic,
  onDuplicateTopic,
  onMoveTopic,
  onOpenObjectives,
}: {
  plan: PlanDetail;
  locale: Locale;
  initialSessionId?: string | null;
  onAddTopic: (sessionId: string) => void;
  onAddSubtopic: (topic: PlanTopic) => void;
  onEditTopic: (topic: PlanTopic) => void;
  onDeleteTopic: (topic: PlanTopic) => void;
  onDuplicateTopic: (topic: PlanTopic) => void;
  onMoveTopic: (topic: PlanTopic, direction: -1 | 1) => void;
  onOpenObjectives: (topic: PlanTopic) => void;
}) {
  const t = useT(locale);
  const sessions = useMemo(
    () => (plan.days ?? []).flatMap((day) => (day.sessions ?? []).map((session) => ({ day, session }))),
    [plan.days],
  );
  const [sessionId, setSessionId] = useState<string | null>(
    initialSessionId ?? sessions[0]?.session.id ?? null,
  );
  const [filter, setFilter] = useState("");

  useEffect(() => {
    if (initialSessionId) {
      setSessionId(initialSessionId);
    }
  }, [initialSessionId]);

  useEffect(() => {
    if (sessionId && !sessions.some((entry) => entry.session.id === sessionId)) {
      setSessionId(sessions[0]?.session.id ?? null);
    }
  }, [sessionId, sessions]);

  const current = sessions.find((entry) => entry.session.id === sessionId);
  const topics = current?.session.topics ?? [];
  const needle = filter.trim().toLowerCase();
  const matches = (topic: PlanTopic): boolean => {
    if (!needle) {
      return true;
    }
    if (topic.title.toLowerCase().includes(needle)) {
      return true;
    }
    return (topic.children ?? []).some(matches);
  };
  const visible = needle ? topics.filter(matches) : topics;

  return (
    <section className="planner-topics">
      <header className="planner-toolbar">
        <label className="inline-field">
          <span>{t("plannerTabDays")}</span>
          <select
            value={sessionId ?? ""}
            onChange={(event) => setSessionId(event.target.value || null)}
          >
            {sessions.map(({ day, session }) => (
              <option key={session.id} value={session.id}>
                {t("plannerDay", { number: day.day_number })} · {session.title}
              </option>
            ))}
          </select>
        </label>
        <label className="inline-field">
          <span>{t("plannerTopicSearch")}</span>
          <input value={filter} onChange={(event) => setFilter(event.target.value)} />
        </label>
        {sessionId ? (
          <Button variant="primary" onClick={() => onAddTopic(sessionId)}>
            {t("plannerAddTopic")}
          </Button>
        ) : null}
      </header>

      {!current ? (
        <p className="empty-note">{t("plannerNoSessions")}</p>
      ) : visible.length === 0 ? (
        <p className="empty-note">{t("plannerNoTopics")}</p>
      ) : (
        <ul className="topic-tree">
          {visible.map((topic, index) => (
            <TopicNode
              key={topic.id}
              topic={topic}
              depth={0}
              locale={locale}
              onAddSubtopic={onAddSubtopic}
              onEditTopic={onEditTopic}
              onDeleteTopic={onDeleteTopic}
              onDuplicateTopic={onDuplicateTopic}
              onMoveTopic={onMoveTopic}
              onOpenObjectives={onOpenObjectives}
              isFirst={index === 0}
              isLast={index === visible.length - 1}
            />
          ))}
        </ul>
      )}
    </section>
  );
}

export function ObjectivesPanel({
  plan,
  locale,
  selectedTopicId,
  onSelectTopic,
  onAddObjective,
  onEditObjective,
  onDeleteObjective,
}: {
  plan: PlanDetail;
  locale: Locale;
  selectedTopicId: string | null;
  onSelectTopic: (topicId: string) => void;
  onAddObjective: (topicId: string) => void;
  onEditObjective: (objective: PlanObjective) => void;
  onDeleteObjective: (objective: PlanObjective) => void;
}) {
  const t = useT(locale);
  const entries = useMemo(
    () =>
      (plan.days ?? []).flatMap((day) =>
        (day.sessions ?? []).flatMap((session) =>
          flattenTopics(session.topics ?? []).map((topic) => ({ day, session, topic })),
        ),
      ),
    [plan.days],
  );
  const selected = entries.find((entry) => entry.topic.id === selectedTopicId) ?? entries[0];

  if (!entries.length) {
    return <p className="empty-note">{t("plannerNoTopics")}</p>;
  }

  const objectives = selected?.topic.objectives ?? [];

  return (
    <section className="planner-objectives">
      <header className="planner-toolbar">
        <label className="inline-field">
          <span>{t("plannerTopicTitle")}</span>
          <select
            value={selected?.topic.id ?? ""}
            onChange={(event) => onSelectTopic(event.target.value)}
          >
            {entries.map((entry) => (
              <option key={entry.topic.id} value={entry.topic.id}>
                {t("plannerDay", { number: entry.day.day_number })} · {entry.session.title} ·{" "}
                {entry.topic.title}
              </option>
            ))}
          </select>
        </label>
        {selected ? (
          <Button variant="primary" onClick={() => onAddObjective(selected.topic.id)}>
            {t("plannerAddObjective")}
          </Button>
        ) : null}
      </header>

      {objectives.length === 0 ? (
        <p className="empty-note">{t("plannerNoObjectives")}</p>
      ) : (
        <ul className="objective-list">
          {objectives.map((objective) => (
            <li key={objective.id} className="objective-card">
              <div>
                <p className="objective-description">{objective.description}</p>
                {objective.measurable_outcome ? (
                  <p className="muted">{objective.measurable_outcome}</p>
                ) : null}
                <div className="objective-meta">
                  <span className="pill pill-muted">
                    {t(
                      `bloom${(objective.bloom_level ?? "understand")
                        .charAt(0)
                        .toUpperCase()}${(objective.bloom_level ?? "understand").slice(1)}`,
                    )}
                  </span>
                  {objective.assessment_method ? (
                    <span className="muted">{objective.assessment_method}</span>
                  ) : null}
                </div>
              </div>
              <div className="objective-actions">
                <Button variant="ghost" onClick={() => onEditObjective(objective)}>
                  {t("plannerEdit")}
                </Button>
                <Button variant="ghost" onClick={() => onDeleteObjective(objective)}>
                  {t("plannerDelete")}
                </Button>
              </div>
            </li>
          ))}
        </ul>
      )}
      <StatusPill locale={locale} status={plan.status} />
    </section>
  );
}
