"""SQLite persistence for training plans, days, sessions, topics and objectives.

Every structural change runs in one transaction and records a plan revision, so
a partially applied reorder or move can never be observed.
"""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from typing import Any

from app.core.errors import ConflictError, NotFoundError, ValidationFailed
from app.db.engine import Database
from app.domain.schemas.training_plan import (
    MAX_DEPTH,
    LearningObjective,
    LearningObjectiveCreate,
    LearningObjectiveUpdate,
    PlanRevision,
    SessionActivity,
    SessionActivityCreate,
    SessionActivityUpdate,
    Topic,
    TopicCreate,
    TopicUpdate,
    TrainingDay,
    TrainingDayCreate,
    TrainingDayUpdate,
    TrainingPlan,
    TrainingPlanCreate,
    TrainingPlanSummary,
    TrainingPlanUpdate,
    TrainingSession,
    TrainingSessionCreate,
    TrainingSessionUpdate,
)

PLAN_COLUMNS = (
    "id, project_id, title, main_subject, description, target_audience, training_level,"
    " training_language, total_training_days, daily_training_hours, planned_total_minutes,"
    " prerequisites, expected_outcomes, status, revision, archived_at, created_at, updated_at"
)
DAY_COLUMNS = (
    "id, plan_id, day_number, scheduled_date, start_time, end_time, objectives, summary,"
    " position, created_at, updated_at"
)
SESSION_COLUMNS = (
    "id, day_id, title, description, start_time, end_time, session_type, trainer_notes,"
    " position, created_at, updated_at"
)
TOPIC_COLUMNS = (
    "id, session_id, parent_id, title, description, position, estimated_minutes,"
    " is_flexible, difficulty, priority, prerequisites, trainer_notes, completion_status,"
    " created_at, updated_at"
)
OBJECTIVE_COLUMNS = (
    "id, topic_id, description, measurable_outcome, bloom_level, assessment_method,"
    " priority, position, created_at, updated_at"
)
# `parent=None` means "no parent filter"; topics at the root need an explicit
# marker because their parent_id is NULL.
ROOT = "__root__"

ACTIVITY_COLUMNS = (
    "id, session_id, title, kind, duration_minutes, description, position, created_at, updated_at"
)


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="microseconds")


def _new_id() -> str:
    return uuid.uuid4().hex


def _plan_from_row(row: Any) -> TrainingPlan:
    return TrainingPlan.model_validate(dict(row))


def _day_from_row(row: Any) -> TrainingDay:
    return TrainingDay.model_validate(dict(row))


def _session_from_row(row: Any) -> TrainingSession:
    return TrainingSession.model_validate(dict(row))


def _topic_from_row(row: Any) -> Topic:
    data = dict(row)
    data["is_flexible"] = bool(data["is_flexible"])
    return Topic.model_validate(data)


def _objective_from_row(row: Any) -> LearningObjective:
    return LearningObjective.model_validate(dict(row))


def _activity_from_row(row: Any) -> SessionActivity:
    return SessionActivity.model_validate(dict(row))


class TrainingPlanRepository:
    def __init__(self, db: Database) -> None:
        self._db = db

    # ---------------------------------------------------------------- plans
    def list_for_project(
        self, project_id: str, *, include_archived: bool = False
    ) -> list[TrainingPlanSummary]:
        with self._db.connection() as conn:
            rows = conn.execute(
                "SELECT p.*,"
                " (SELECT COUNT(*) FROM training_days d WHERE d.plan_id = p.id) AS day_count,"
                " (SELECT COUNT(*) FROM training_sessions s JOIN training_days d2"
                "    ON d2.id = s.day_id WHERE d2.plan_id = p.id) AS session_count"
                " FROM training_plans p"
                " WHERE p.project_id = ? AND (? = 1 OR p.archived_at IS NULL)"
                " ORDER BY p.updated_at DESC, p.id",
                (project_id, int(include_archived)),
            ).fetchall()
        summaries: list[TrainingPlanSummary] = []
        for row in rows:
            raw = dict(row)
            summaries.append(
                TrainingPlanSummary.model_validate(
                    {
                        **{
                            key: value
                            for key, value in raw.items()
                            if key in TrainingPlanSummary.model_fields
                        },
                        "day_count": raw["day_count"],
                        "session_count": raw["session_count"],
                    }
                )
            )
        return summaries

    def get(self, plan_id: str) -> TrainingPlan | None:
        with self._db.connection() as conn:
            row = conn.execute(
                f"SELECT {PLAN_COLUMNS} FROM training_plans WHERE id = ?",  # noqa: S608
                (plan_id,),
            ).fetchone()
        return _plan_from_row(row) if row else None

    def create(self, project_id: str, payload: TrainingPlanCreate) -> TrainingPlan:
        plan_id = _new_id()
        timestamp = _now()
        plan = TrainingPlan(
            id=plan_id,
            project_id=project_id,
            planned_total_minutes=0,
            status="draft",
            revision=1,
            archived_at=None,
            created_at=timestamp,
            updated_at=timestamp,
            **payload.model_dump(),
        )
        values = plan.model_dump()
        with self._db.transaction() as conn:
            conn.execute(
                f"INSERT INTO training_plans ({PLAN_COLUMNS})"  # noqa: S608
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                tuple(values[column.strip()] for column in PLAN_COLUMNS.split(",")),
            )
            self._record_revision(conn, plan, "Plan created")
        return plan

    def update(self, plan_id: str, payload: TrainingPlanUpdate) -> TrainingPlan:
        changes = {
            key: value
            for key, value in payload.model_dump(exclude_unset=True).items()
            if value is not None and key != "expected_revision"
        }
        with self._db.transaction() as conn:
            current = self._require_plan(conn, plan_id)
            if (
                payload.expected_revision is not None
                and payload.expected_revision != current.revision
            ):
                raise ConflictError(
                    "The plan changed since it was loaded. Reload and try again.",
                    details={
                        "expected_revision": payload.expected_revision,
                        "current_revision": current.revision,
                    },
                )
            if changes:
                assignments = ", ".join(f"{column} = ?" for column in changes)  # noqa: S608
                conn.execute(
                    f"UPDATE training_plans SET {assignments} WHERE id = ?",  # noqa: S608
                    (*changes.values(), plan_id),
                )
            updated = self._touch_plan(conn, plan_id, "Plan details updated")
        return updated

    def set_status(self, plan_id: str, status: str) -> TrainingPlan:
        with self._db.transaction() as conn:
            self._require_plan(conn, plan_id)
            conn.execute("UPDATE training_plans SET status = ? WHERE id = ?", (status, plan_id))
            updated = self._touch_plan(conn, plan_id, f"Status changed to {status}")
        return updated

    def archive(self, plan_id: str, archived: bool = True) -> TrainingPlan:
        timestamp = _now() if archived else None
        with self._db.transaction() as conn:
            self._require_plan(conn, plan_id)
            conn.execute(
                "UPDATE training_plans SET archived_at = ? WHERE id = ?", (timestamp, plan_id)
            )
            updated = self._touch_plan(
                conn, plan_id, "Plan archived" if archived else "Plan restored"
            )
        return updated

    def delete(self, plan_id: str) -> bool:
        with self._db.transaction() as conn:
            cursor = conn.execute("DELETE FROM training_plans WHERE id = ?", (plan_id,))
        return cursor.rowcount > 0

    def duplicate(self, plan_id: str) -> TrainingPlan:
        with self._db.transaction() as conn:
            source = self._require_plan(conn, plan_id)
            tree = self._load_tree(conn, plan_id)
            timestamp = _now()
            copy_id = _new_id()
            conn.execute(
                "INSERT INTO training_plans"  # noqa: S608
                f" ({PLAN_COLUMNS})"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    copy_id,
                    source.project_id,
                    _copy_title(source.title),
                    source.main_subject,
                    source.description,
                    source.target_audience,
                    source.training_level,
                    source.training_language,
                    source.total_training_days,
                    source.daily_training_hours,
                    0,
                    source.prerequisites,
                    source.expected_outcomes,
                    "draft",
                    1,
                    None,
                    timestamp,
                    timestamp,
                ),
            )
            for day in tree:
                day_id = self._clone_day(conn, copy_id, day)
                for session in day.sessions:
                    session_id = self._clone_session(conn, day_id, session)
                    self._clone_topics(conn, session_id, None, session.topics)
            copy = self._require_plan(conn, copy_id)
            self._record_revision(conn, copy, "Plan duplicated")
        return copy

    def replace_validation(self, plan_id: str, issues: list[Any]) -> None:
        with self._db.transaction() as conn:
            conn.execute("DELETE FROM plan_validation_results WHERE plan_id = ?", (plan_id,))
            timestamp = _now()
            for issue in issues:
                conn.execute(
                    "INSERT INTO plan_validation_results (id, plan_id, level, code, message,"
                    " path, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        _new_id(),
                        plan_id,
                        issue.level,
                        issue.code,
                        issue.message,
                        issue.path,
                        timestamp,
                    ),
                )

    def revisions(self, plan_id: str) -> list[PlanRevision]:
        with self._db.connection() as conn:
            rows = conn.execute(
                "SELECT id, plan_id, revision, change_summary, created_at"
                " FROM plan_revisions WHERE plan_id = ? ORDER BY revision DESC",
                (plan_id,),
            ).fetchall()
        return [PlanRevision.model_validate(dict(row)) for row in rows]

    # ---------------------------------------------------------------- days
    def add_day(self, plan_id: str, payload: TrainingDayCreate) -> TrainingDay:
        day_id = _new_id()
        timestamp = _now()
        with self._db.transaction() as conn:
            self._require_plan(conn, plan_id)
            position = self._next_position(
                conn, "training_days", "plan_id", plan_id, payload.position
            )
            conn.execute(
                "INSERT INTO training_days (id, plan_id, day_number, scheduled_date, start_time,"
                " end_time, objectives, summary, position, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    day_id,
                    plan_id,
                    payload.day_number,
                    payload.scheduled_date.isoformat() if payload.scheduled_date else None,
                    payload.start_time,
                    payload.end_time,
                    payload.objectives,
                    payload.summary,
                    position,
                    timestamp,
                    timestamp,
                ),
            )
            self._renumber_days(conn, plan_id)
            self._touch_plan(conn, plan_id, "Training day added")
        return self._require_day(day_id)

    def update_day(self, day_id: str, payload: TrainingDayUpdate) -> TrainingDay:
        changes = {
            key: (value.isoformat() if key == "scheduled_date" and value else value)
            for key, value in payload.model_dump(exclude_unset=True).items()
        }
        with self._db.transaction() as conn:
            day = self._require_day_in(conn, day_id)
            start = changes.get("start_time", day.start_time)
            end = changes.get("end_time", day.end_time)
            if end <= start:
                raise ValidationFailed("end_time must be later than start_time.")
            if changes:
                assignments = ", ".join(f"{column} = ?" for column in changes)  # noqa: S608
                conn.execute(
                    f"UPDATE training_days SET {assignments}, updated_at = ? WHERE id = ?",  # noqa: S608
                    (*changes.values(), _now(), day_id),
                )
            self._touch_plan(conn, day.plan_id, "Training day updated")
        return self._require_day(day_id)

    def delete_day(self, day_id: str, *, force: bool = False) -> None:
        with self._db.transaction() as conn:
            day = self._require_day_in(conn, day_id)
            sessions = conn.execute(
                "SELECT COUNT(*) AS count FROM training_sessions WHERE day_id = ?", (day_id,)
            ).fetchone()["count"]
            if sessions and not force:
                raise ConflictError(
                    "This training day still contains sessions.",
                    details={"session_count": sessions, "requires_confirmation": True},
                )
            conn.execute("DELETE FROM training_days WHERE id = ?", (day_id,))
            self._renumber_days(conn, day.plan_id)
            self._touch_plan(conn, day.plan_id, "Training day deleted")

    def duplicate_day(self, day_id: str) -> TrainingDay:
        with self._db.transaction() as conn:
            source = self._require_day_in(conn, day_id)
            tree = self._load_tree(conn, source.plan_id)
            original = next(day for day in tree if day.id == day_id)
            position = self._next_position(conn, "training_days", "plan_id", source.plan_id, None)
            new_day_id = self._clone_day(conn, source.plan_id, original, position=position)
            for session in original.sessions:
                session_id = self._clone_session(conn, new_day_id, session)
                self._clone_topics(conn, session_id, None, session.topics)
            self._renumber_days(conn, source.plan_id)
            self._touch_plan(conn, source.plan_id, "Training day duplicated")
        return self._require_day(new_day_id)

    def reorder_days(self, plan_id: str, ids: list[str]) -> None:
        with self._db.transaction() as conn:
            self._require_plan(conn, plan_id)
            self._apply_order(conn, "training_days", "plan_id", plan_id, ids)
            self._renumber_days(conn, plan_id)
            self._touch_plan(conn, plan_id, "Training days reordered")

    # ------------------------------------------------------------ sessions
    def add_session(self, day_id: str, payload: TrainingSessionCreate) -> TrainingSession:
        session_id = _new_id()
        timestamp = _now()
        with self._db.transaction() as conn:
            day = self._require_day_in(conn, day_id)
            self._check_session_window(conn, day, payload.start_time, payload.end_time, None)
            position = self._next_position(
                conn, "training_sessions", "day_id", day_id, payload.position
            )
            conn.execute(
                "INSERT INTO training_sessions (id, day_id, title, description, start_time,"
                " end_time, session_type, trainer_notes, position, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    session_id,
                    day_id,
                    payload.title,
                    payload.description,
                    payload.start_time,
                    payload.end_time,
                    payload.session_type,
                    payload.trainer_notes,
                    position,
                    timestamp,
                    timestamp,
                ),
            )
            self._touch_plan(conn, day.plan_id, "Session added")
        return self._require_session(session_id)

    def update_session(self, session_id: str, payload: TrainingSessionUpdate) -> TrainingSession:
        changes = payload.model_dump(exclude_unset=True)
        with self._db.transaction() as conn:
            session = self._require_session_in(conn, session_id)
            day = self._require_day_in(conn, session.day_id)
            start = changes.get("start_time", session.start_time)
            end = changes.get("end_time", session.end_time)
            if end <= start:
                raise ValidationFailed("end_time must be later than start_time.")
            self._check_session_window(conn, day, start, end, session_id)
            if changes:
                assignments = ", ".join(f"{column} = ?" for column in changes)  # noqa: S608
                conn.execute(
                    f"UPDATE training_sessions SET {assignments}, updated_at = ? WHERE id = ?",  # noqa: S608
                    (*changes.values(), _now(), session_id),
                )
            self._touch_plan(conn, day.plan_id, "Session updated")
        return self._require_session(session_id)

    def delete_session(self, session_id: str, *, force: bool = False) -> None:
        with self._db.transaction() as conn:
            session = self._require_session_in(conn, session_id)
            day = self._require_day_in(conn, session.day_id)
            topics = conn.execute(
                "SELECT COUNT(*) AS count FROM topics WHERE session_id = ?", (session_id,)
            ).fetchone()["count"]
            if topics and not force:
                raise ConflictError(
                    "This session still contains topics.",
                    details={"topic_count": topics, "requires_confirmation": True},
                )
            conn.execute("DELETE FROM training_sessions WHERE id = ?", (session_id,))
            self._renumber(conn, "training_sessions", "day_id", day.id)
            self._touch_plan(conn, day.plan_id, "Session deleted")

    def duplicate_session(self, session_id: str) -> TrainingSession:
        with self._db.transaction() as conn:
            session = self._require_session_in(conn, session_id)
            day = self._require_day_in(conn, session.day_id)
            tree = self._load_tree(conn, day.plan_id)
            original = next(
                item
                for item in next(d for d in tree if d.id == day.id).sessions
                if item.id == session_id
            )
            new_id = self._clone_session(conn, day.id, original)
            self._clone_topics(conn, new_id, None, original.topics)
            self._renumber(conn, "training_sessions", "day_id", day.id)
            self._touch_plan(conn, day.plan_id, "Session duplicated")
        return self._require_session(new_id)

    def reorder_sessions(self, day_id: str, ids: list[str]) -> None:
        with self._db.transaction() as conn:
            day = self._require_day_in(conn, day_id)
            self._apply_order(conn, "training_sessions", "day_id", day_id, ids)
            self._touch_plan(conn, day.plan_id, "Sessions reordered")

    def move_session(self, session_id: str, target_day_id: str, position: int) -> TrainingSession:
        with self._db.transaction() as conn:
            session = self._require_session_in(conn, session_id)
            source_day = self._require_day_in(conn, session.day_id)
            target_day = self._require_day_in(conn, target_day_id)
            if source_day.plan_id != target_day.plan_id:
                raise ValidationFailed("Sessions can only move between days of the same plan.")
            self._check_session_window(
                conn, target_day, session.start_time, session.end_time, session_id
            )
            conn.execute(
                "UPDATE training_sessions SET day_id = ?, position = ? WHERE id = ?",
                (target_day_id, position, session_id),
            )
            self._renumber(conn, "training_sessions", "day_id", source_day.id)
            self._renumber(conn, "training_sessions", "day_id", target_day_id)
            self._touch_plan(conn, target_day.plan_id, "Session moved")
        return self._require_session(session_id)

    # -------------------------------------------------------------- topics
    def add_topic(self, session_id: str, payload: TopicCreate) -> Topic:
        topic_id = _new_id()
        timestamp = _now()
        with self._db.transaction() as conn:
            session = self._require_session_in(conn, session_id)
            day = self._require_day_in(conn, session.day_id)
            if payload.parent_id:
                self._assert_parent_ok(conn, session_id, payload.parent_id, None)
            position = self._next_position(
                conn,
                "topics",
                "session_id",
                session_id,
                payload.position,
                parent=payload.parent_id or ROOT,
            )
            conn.execute(
                "INSERT INTO topics (id, session_id, parent_id, title, description, position,"
                " estimated_minutes, is_flexible, difficulty, priority, prerequisites,"
                " trainer_notes, completion_status, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    topic_id,
                    session_id,
                    payload.parent_id,
                    payload.title,
                    payload.description,
                    position,
                    payload.estimated_minutes,
                    int(payload.is_flexible),
                    payload.difficulty,
                    payload.priority,
                    payload.prerequisites,
                    payload.trainer_notes,
                    payload.completion_status,
                    timestamp,
                    timestamp,
                ),
            )
            self._touch_plan(conn, day.plan_id, "Topic added")
        return self._require_topic(topic_id)

    def update_topic(self, topic_id: str, payload: TopicUpdate) -> Topic:
        changes = payload.model_dump(exclude_unset=True)
        with self._db.transaction() as conn:
            topic = self._require_topic_in(conn, topic_id)
            session = self._require_session_in(conn, topic.session_id)
            day = self._require_day_in(conn, session.day_id)
            if "parent_id" in changes and changes["parent_id"] != topic.parent_id:
                new_parent = changes["parent_id"]
                if new_parent:
                    self._assert_parent_ok(conn, topic.session_id, new_parent, topic_id)
                changes["position"] = self._next_position(
                    conn,
                    "topics",
                    "session_id",
                    topic.session_id,
                    None,
                    parent=new_parent or ROOT,
                )
            if isinstance(changes.get("is_flexible"), bool):
                changes["is_flexible"] = int(changes["is_flexible"])
            if changes:
                assignments = ", ".join(f"{column} = ?" for column in changes)  # noqa: S608
                conn.execute(
                    f"UPDATE topics SET {assignments}, updated_at = ? WHERE id = ?",  # noqa: S608
                    (*changes.values(), _now(), topic_id),
                )
            self._touch_plan(conn, day.plan_id, "Topic updated")
        return self._require_topic(topic_id)

    def delete_topic(self, topic_id: str, *, force: bool = False) -> None:
        with self._db.transaction() as conn:
            topic = self._require_topic_in(conn, topic_id)
            session = self._require_session_in(conn, topic.session_id)
            day = self._require_day_in(conn, session.day_id)
            children = conn.execute(
                "SELECT COUNT(*) AS count FROM topics WHERE parent_id = ?", (topic_id,)
            ).fetchone()["count"]
            objectives = conn.execute(
                "SELECT COUNT(*) AS count FROM learning_objectives WHERE topic_id = ?",
                (topic_id,),
            ).fetchone()["count"]
            if (children or objectives) and not force:
                raise ConflictError(
                    "This topic still has subtopics or objectives.",
                    details={
                        "child_topic_count": children,
                        "objective_count": objectives,
                        "requires_confirmation": True,
                    },
                )
            conn.execute("DELETE FROM topics WHERE id = ?", (topic_id,))
            self._renumber(
                conn, "topics", "session_id", topic.session_id, parent=topic.parent_id or ROOT
            )
            self._touch_plan(conn, day.plan_id, "Topic deleted")

    def duplicate_topic(self, topic_id: str) -> Topic:
        with self._db.transaction() as conn:
            topic = self._require_topic_in(conn, topic_id)
            session = self._require_session_in(conn, topic.session_id)
            day = self._require_day_in(conn, session.day_id)
            tree = self._load_tree(conn, day.plan_id)
            original = next(
                item
                for item in self._flatten_topics(
                    next(
                        s for d in tree if d.id == day.id for s in d.sessions if s.id == session.id
                    ).topics
                )
                if item.id == topic_id
            )
            position = self._next_position(
                conn,
                "topics",
                "session_id",
                topic.session_id,
                None,
                parent=topic.parent_id or ROOT,
            )
            new_id = self._clone_topic(conn, topic.session_id, topic.parent_id, original, position)
            self._clone_topics(conn, topic.session_id, new_id, original.children)
            self._touch_plan(conn, day.plan_id, "Topic duplicated")
        return self._require_topic(new_id)

    def reorder_topics(self, session_id: str, parent_id: str | None, ids: list[str]) -> None:
        with self._db.transaction() as conn:
            session = self._require_session_in(conn, session_id)
            day = self._require_day_in(conn, session.day_id)
            self._apply_order(
                conn, "topics", "session_id", session_id, ids, parent=parent_id or ROOT
            )
            self._touch_plan(conn, day.plan_id, "Topics reordered")

    def move_topic(
        self, topic_id: str, *, session_id: str | None, parent_id: str | None, position: int
    ) -> Topic:
        with self._db.transaction() as conn:
            topic = self._require_topic_in(conn, topic_id)
            source_session = self._require_session_in(conn, topic.session_id)
            target_session_id = session_id or topic.session_id
            target_session = self._require_session_in(conn, target_session_id)
            source_day = self._require_day_in(conn, source_session.day_id)
            target_day = self._require_day_in(conn, target_session.day_id)
            if source_day.plan_id != target_day.plan_id:
                raise ValidationFailed("Topics can only move within the same plan.")
            if parent_id:
                self._assert_parent_ok(conn, target_session_id, parent_id, topic_id)
            subtree = self._subtree_ids(conn, topic_id)
            conn.execute(
                "UPDATE topics SET session_id = ?, parent_id = ?, position = ? WHERE id = ?",
                (target_session_id, parent_id, position, topic_id),
            )
            if target_session_id != topic.session_id and len(subtree) > 1:
                placeholders = ", ".join("?" for _ in subtree[1:])
                conn.execute(
                    f"UPDATE topics SET session_id = ? WHERE id IN ({placeholders})",  # noqa: S608
                    (target_session_id, *subtree[1:]),
                )
            self._renumber(
                conn, "topics", "session_id", source_session.id, parent=topic.parent_id or ROOT
            )
            self._renumber(
                conn, "topics", "session_id", target_session_id, parent=parent_id or ROOT
            )
            self._touch_plan(conn, target_day.plan_id, "Topic moved")
        return self._require_topic(topic_id)

    # ---------------------------------------------------------- objectives
    def add_objective(self, topic_id: str, payload: LearningObjectiveCreate) -> LearningObjective:
        objective_id = _new_id()
        timestamp = _now()
        with self._db.transaction() as conn:
            topic = self._require_topic_in(conn, topic_id)
            session = self._require_session_in(conn, topic.session_id)
            day = self._require_day_in(conn, session.day_id)
            position = self._next_position(
                conn, "learning_objectives", "topic_id", topic_id, payload.position
            )
            conn.execute(
                "INSERT INTO learning_objectives (id, topic_id, description, measurable_outcome,"
                " bloom_level, assessment_method, priority, position, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    objective_id,
                    topic_id,
                    payload.description,
                    payload.measurable_outcome,
                    payload.bloom_level,
                    payload.assessment_method,
                    payload.priority,
                    position,
                    timestamp,
                    timestamp,
                ),
            )
            self._touch_plan(conn, day.plan_id, "Learning objective added")
        return self._require_objective(objective_id)

    def update_objective(
        self, objective_id: str, payload: LearningObjectiveUpdate
    ) -> LearningObjective:
        changes = payload.model_dump(exclude_unset=True)
        with self._db.transaction() as conn:
            objective = self._require_objective_in(conn, objective_id)
            topic = self._require_topic_in(conn, objective.topic_id)
            session = self._require_session_in(conn, topic.session_id)
            day = self._require_day_in(conn, session.day_id)
            if changes:
                assignments = ", ".join(f"{column} = ?" for column in changes)  # noqa: S608
                conn.execute(
                    f"UPDATE learning_objectives SET {assignments}, updated_at = ?"  # noqa: S608
                    " WHERE id = ?",
                    (*changes.values(), _now(), objective_id),
                )
            self._touch_plan(conn, day.plan_id, "Learning objective updated")
        return self._require_objective(objective_id)

    def delete_objective(self, objective_id: str) -> None:
        with self._db.transaction() as conn:
            objective = self._require_objective_in(conn, objective_id)
            topic = self._require_topic_in(conn, objective.topic_id)
            session = self._require_session_in(conn, topic.session_id)
            day = self._require_day_in(conn, session.day_id)
            conn.execute("DELETE FROM learning_objectives WHERE id = ?", (objective_id,))
            self._renumber(conn, "learning_objectives", "topic_id", objective.topic_id)
            self._touch_plan(conn, day.plan_id, "Learning objective deleted")

    # ---------------------------------------------------------- activities
    def add_activity(self, session_id: str, payload: SessionActivityCreate) -> SessionActivity:
        activity_id = _new_id()
        timestamp = _now()
        with self._db.transaction() as conn:
            session = self._require_session_in(conn, session_id)
            day = self._require_day_in(conn, session.day_id)
            position = self._next_position(
                conn, "session_activities", "session_id", session_id, payload.position
            )
            conn.execute(
                "INSERT INTO session_activities (id, session_id, title, kind, duration_minutes,"
                " description, position, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    activity_id,
                    session_id,
                    payload.title,
                    payload.kind,
                    payload.duration_minutes,
                    payload.description,
                    position,
                    timestamp,
                    timestamp,
                ),
            )
            self._touch_plan(conn, day.plan_id, "Session activity added")
        return self._require_activity(activity_id)

    def update_activity(self, activity_id: str, payload: SessionActivityUpdate) -> SessionActivity:
        changes = payload.model_dump(exclude_unset=True)
        with self._db.transaction() as conn:
            activity = self._require_activity_in(conn, activity_id)
            session = self._require_session_in(conn, activity.session_id)
            day = self._require_day_in(conn, session.day_id)
            if changes:
                assignments = ", ".join(f"{column} = ?" for column in changes)  # noqa: S608
                conn.execute(
                    f"UPDATE session_activities SET {assignments}, updated_at = ?"  # noqa: S608
                    " WHERE id = ?",
                    (*changes.values(), _now(), activity_id),
                )
            self._touch_plan(conn, day.plan_id, "Session activity updated")
        return self._require_activity(activity_id)

    def delete_activity(self, activity_id: str) -> None:
        with self._db.transaction() as conn:
            activity = self._require_activity_in(conn, activity_id)
            session = self._require_session_in(conn, activity.session_id)
            day = self._require_day_in(conn, session.day_id)
            conn.execute("DELETE FROM session_activities WHERE id = ?", (activity_id,))
            self._renumber(conn, "session_activities", "session_id", activity.session_id)
            self._touch_plan(conn, day.plan_id, "Session activity deleted")

    # ------------------------------------------------------ plan lookups
    def plan_id_for_day(self, day_id: str) -> str:
        return self._require_day(day_id).plan_id

    def plan_id_for_session(self, session_id: str) -> str:
        session = self._require_session(session_id)
        return self._require_day(session.day_id).plan_id

    def plan_id_for_topic(self, topic_id: str) -> str:
        topic = self._require_topic(topic_id)
        return self.plan_id_for_session(topic.session_id)

    def plan_id_for_objective(self, objective_id: str) -> str:
        objective = self._require_objective(objective_id)
        return self.plan_id_for_topic(objective.topic_id)

    def plan_id_for_activity(self, activity_id: str) -> str:
        activity = self._require_activity(activity_id)
        return self.plan_id_for_session(activity.session_id)

    # ------------------------------------------------------------- helpers
    def load_tree(self, plan_id: str) -> list[TrainingDay]:
        with self._db.connection() as conn:
            return self._load_tree(conn, plan_id)

    def _load_tree(self, conn: Any, plan_id: str) -> list[TrainingDay]:
        days = [
            _day_from_row(row)
            for row in conn.execute(
                f"SELECT {DAY_COLUMNS} FROM training_days WHERE plan_id = ?"  # noqa: S608
                " ORDER BY position, day_number",
                (plan_id,),
            ).fetchall()
        ]
        sessions = [
            _session_from_row(row)
            for row in conn.execute(
                "SELECT s.* FROM training_sessions s"  # noqa: S608
                " JOIN training_days d ON d.id = s.day_id"
                " WHERE d.plan_id = ? ORDER BY s.position",
                (plan_id,),
            ).fetchall()
        ]
        topics = [
            _topic_from_row(row)
            for row in conn.execute(
                "SELECT t.* FROM topics t"  # noqa: S608
                " JOIN training_sessions s ON s.id = t.session_id"
                " JOIN training_days d ON d.id = s.day_id"
                " WHERE d.plan_id = ? ORDER BY t.position",
                (plan_id,),
            ).fetchall()
        ]
        objectives = [
            _objective_from_row(row)
            for row in conn.execute(
                "SELECT o.* FROM learning_objectives o"  # noqa: S608
                " JOIN topics t ON t.id = o.topic_id"
                " JOIN training_sessions s ON s.id = t.session_id"
                " JOIN training_days d ON d.id = s.day_id"
                " WHERE d.plan_id = ? ORDER BY o.position",
                (plan_id,),
            ).fetchall()
        ]
        activities = [
            _activity_from_row(row)
            for row in conn.execute(
                "SELECT a.* FROM session_activities a"  # noqa: S608
                " JOIN training_sessions s ON s.id = a.session_id"
                " JOIN training_days d ON d.id = s.day_id"
                " WHERE d.plan_id = ? ORDER BY a.position",
                (plan_id,),
            ).fetchall()
        ]

        objectives_by_topic: dict[str, list[LearningObjective]] = {}
        for objective in objectives:
            objectives_by_topic.setdefault(objective.topic_id, []).append(objective)
        activities_by_session: dict[str, list[SessionActivity]] = {}
        for activity in activities:
            activities_by_session.setdefault(activity.session_id, []).append(activity)

        children_by_parent: dict[str | None, list[Topic]] = {}
        for topic in topics:
            topic.objectives = objectives_by_topic.get(topic.id, [])
            children_by_parent.setdefault(topic.parent_id, []).append(topic)

        def attach(topic: Topic) -> Topic:
            topic.children = [attach(child) for child in children_by_parent.get(topic.id, [])]
            return topic

        roots = [attach(topic) for topic in children_by_parent.get(None, [])]

        topics_by_session: dict[str, list[Topic]] = {}
        for topic in roots:
            topics_by_session.setdefault(topic.session_id, []).append(topic)

        sessions_by_day: dict[str, list[TrainingSession]] = {}
        for session in sessions:
            session.topics = topics_by_session.get(session.id, [])
            session.activities = activities_by_session.get(session.id, [])
            sessions_by_day.setdefault(session.day_id, []).append(session)

        for day in days:
            day.sessions = sessions_by_day.get(day.id, [])
        return days

    def _flatten_topics(self, topics: list[Topic]) -> list[Topic]:
        flattened: list[Topic] = []
        for topic in topics:
            flattened.append(topic)
            flattened.extend(self._flatten_topics(topic.children))
        return flattened

    def _require_plan(self, conn: Any, plan_id: str) -> TrainingPlan:
        row = conn.execute(
            f"SELECT {PLAN_COLUMNS} FROM training_plans WHERE id = ?",  # noqa: S608
            (plan_id,),
        ).fetchone()
        if row is None:
            raise NotFoundError("Training plan not found.", details={"plan_id": plan_id})
        return _plan_from_row(row)

    def _require_day(self, day_id: str) -> TrainingDay:
        with self._db.connection() as conn:
            return self._require_day_in(conn, day_id)

    def _require_day_in(self, conn: Any, day_id: str) -> TrainingDay:
        row = conn.execute(
            f"SELECT {DAY_COLUMNS} FROM training_days WHERE id = ?",  # noqa: S608
            (day_id,),
        ).fetchone()
        if row is None:
            raise NotFoundError("Training day not found.", details={"day_id": day_id})
        return _day_from_row(row)

    def _require_session(self, session_id: str) -> TrainingSession:
        with self._db.connection() as conn:
            return self._require_session_in(conn, session_id)

    def _require_session_in(self, conn: Any, session_id: str) -> TrainingSession:
        row = conn.execute(
            f"SELECT {SESSION_COLUMNS} FROM training_sessions WHERE id = ?",  # noqa: S608
            (session_id,),
        ).fetchone()
        if row is None:
            raise NotFoundError("Training session not found.", details={"session_id": session_id})
        return _session_from_row(row)

    def _require_topic(self, topic_id: str) -> Topic:
        with self._db.connection() as conn:
            return self._require_topic_in(conn, topic_id)

    def _require_topic_in(self, conn: Any, topic_id: str) -> Topic:
        row = conn.execute(
            f"SELECT {TOPIC_COLUMNS} FROM topics WHERE id = ?",  # noqa: S608
            (topic_id,),
        ).fetchone()
        if row is None:
            raise NotFoundError("Topic not found.", details={"topic_id": topic_id})
        return _topic_from_row(row)

    def _require_objective(self, objective_id: str) -> LearningObjective:
        with self._db.connection() as conn:
            return self._require_objective_in(conn, objective_id)

    def _require_objective_in(self, conn: Any, objective_id: str) -> LearningObjective:
        row = conn.execute(
            f"SELECT {OBJECTIVE_COLUMNS} FROM learning_objectives WHERE id = ?",  # noqa: S608
            (objective_id,),
        ).fetchone()
        if row is None:
            raise NotFoundError(
                "Learning objective not found.", details={"objective_id": objective_id}
            )
        return _objective_from_row(row)

    def _require_activity(self, activity_id: str) -> SessionActivity:
        with self._db.connection() as conn:
            return self._require_activity_in(conn, activity_id)

    def _require_activity_in(self, conn: Any, activity_id: str) -> SessionActivity:
        row = conn.execute(
            f"SELECT {ACTIVITY_COLUMNS} FROM session_activities WHERE id = ?",  # noqa: S608
            (activity_id,),
        ).fetchone()
        if row is None:
            raise NotFoundError("Session activity not found.", details={"activity_id": activity_id})
        return _activity_from_row(row)

    def _parent_clause(self, parent: str | None) -> tuple[str, tuple[object, ...]]:
        if parent == ROOT:
            return " AND parent_id IS NULL", ()
        if parent is None:
            return "", ()
        return " AND parent_id = ?", (parent,)

    def _next_position(
        self,
        conn: Any,
        table: str,
        parent_column: str,
        parent_id: str,
        requested: int | None,
        *,
        parent: str | None = None,
    ) -> int:
        clause, extra = self._parent_clause(parent)
        count = conn.execute(
            f"SELECT COUNT(*) AS count FROM {table} WHERE {parent_column} = ?{clause}",  # noqa: S608
            (parent_id, *extra),
        ).fetchone()["count"]
        return count if requested is None else min(requested, count)

    def _apply_order(
        self,
        conn: Any,
        table: str,
        parent_column: str,
        parent_id: str,
        ids: list[str],
        *,
        parent: str | None = None,
    ) -> None:
        clause, extra = self._parent_clause(parent)
        rows = conn.execute(
            f"SELECT id FROM {table} WHERE {parent_column} = ?{clause}",  # noqa: S608
            (parent_id, *extra),
        ).fetchall()
        existing = {row["id"] for row in rows}
        if set(ids) != existing or len(ids) != len(existing):
            raise ValidationFailed(
                "The reorder payload must list every sibling exactly once.",
                details={"expected": sorted(existing), "received": ids},
            )
        for position, item_id in enumerate(ids):
            conn.execute(
                f"UPDATE {table} SET position = ? WHERE id = ?",  # noqa: S608
                (position, item_id),
            )

    def _renumber(
        self,
        conn: Any,
        table: str,
        parent_column: str,
        parent_id: str,
        *,
        parent: str | None = None,
    ) -> None:
        clause, extra = self._parent_clause(parent)
        rows = conn.execute(
            f"SELECT id FROM {table} WHERE {parent_column} = ?{clause}"  # noqa: S608
            " ORDER BY position, id",
            (parent_id, *extra),
        ).fetchall()
        for position, row in enumerate(rows):
            conn.execute(
                f"UPDATE {table} SET position = ? WHERE id = ?",  # noqa: S608
                (position, row["id"]),
            )

    def _renumber_days(self, conn: Any, plan_id: str) -> None:
        rows = conn.execute(
            "SELECT id FROM training_days WHERE plan_id = ? ORDER BY position, id", (plan_id,)
        ).fetchall()
        for index, row in enumerate(rows):
            conn.execute(
                "UPDATE training_days SET position = ?, day_number = ? WHERE id = ?",
                (index, index + 1, row["id"]),
            )

    def _check_session_window(
        self,
        conn: Any,
        day: TrainingDay,
        start: str,
        end: str,
        ignore_session_id: str | None,
    ) -> None:
        if start < day.start_time or end > day.end_time:
            raise ValidationFailed(
                "Sessions must fit inside the working hours of their training day.",
                details={"day_start": day.start_time, "day_end": day.end_time},
            )
        rows = conn.execute(
            "SELECT id, title, start_time, end_time FROM training_sessions"
            " WHERE day_id = ? AND id IS NOT ?",
            (day.id, ignore_session_id),
        ).fetchall()
        for row in rows:
            if start < row["end_time"] and row["start_time"] < end:
                raise ConflictError(
                    f"“{row['title']}” already occupies that time slot.",
                    details={
                        "conflicting_session_id": row["id"],
                        "conflicting_start": row["start_time"],
                        "conflicting_end": row["end_time"],
                    },
                )

    def _assert_parent_ok(
        self, conn: Any, session_id: str, parent_id: str, topic_id: str | None
    ) -> None:
        parent = self._require_topic_in(conn, parent_id)
        if parent.session_id != session_id:
            raise ValidationFailed("A subtopic must live in the same session as its parent.")
        depth = 1
        cursor = parent
        seen = {parent.id}
        while cursor.parent_id:
            if cursor.parent_id in seen:
                raise ValidationFailed("The topic hierarchy contains a cycle.")
            seen.add(cursor.parent_id)
            cursor = self._require_topic_in(conn, cursor.parent_id)
            depth += 1
            if depth >= MAX_DEPTH:
                raise ValidationFailed(f"Topics cannot nest more than {MAX_DEPTH} levels deep.")
        if topic_id and topic_id in seen:
            raise ValidationFailed("A topic cannot become a child of its own subtree.")

    def _subtree_ids(self, conn: Any, topic_id: str) -> list[str]:
        collected = [topic_id]
        frontier = [topic_id]
        while frontier:
            current = frontier.pop()
            for row in conn.execute(
                "SELECT id FROM topics WHERE parent_id = ?", (current,)
            ).fetchall():
                collected.append(row["id"])
                frontier.append(row["id"])
        return collected

    def _touch_plan(self, conn: Any, plan_id: str, summary: str) -> TrainingPlan:
        tree = self._load_tree(conn, plan_id)
        instructional = 0
        for day in tree:
            for session in day.sessions:
                if session.session_type == "break":
                    continue
                start = session.start_time.split(":")
                end = session.end_time.split(":")
                minutes = (int(end[0]) * 60 + int(end[1])) - (int(start[0]) * 60 + int(start[1]))
                instructional += max(minutes, 0)
        conn.execute(
            "UPDATE training_plans SET planned_total_minutes = ?, revision = revision + 1,"
            " updated_at = ? WHERE id = ?",
            (instructional, _now(), plan_id),
        )
        plan = self._require_plan(conn, plan_id)
        self._record_revision(conn, plan, summary, tree=tree)
        return plan

    def _record_revision(
        self,
        conn: Any,
        plan: TrainingPlan,
        summary: str,
        *,
        tree: list[TrainingDay] | None = None,
    ) -> None:
        days = tree if tree is not None else self._load_tree(conn, plan.id)
        snapshot = {
            "plan": plan.model_dump(mode="json"),
            "days": [day.model_dump(mode="json") for day in days],
        }
        conn.execute(
            "INSERT INTO plan_revisions (id, plan_id, revision, change_summary, snapshot,"
            " created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (
                _new_id(),
                plan.id,
                plan.revision,
                summary,
                json.dumps(snapshot, ensure_ascii=False),
                _now(),
            ),
        )

    def _clone_day(
        self, conn: Any, plan_id: str, source: TrainingDay, *, position: int | None = None
    ) -> str:
        day_id = _new_id()
        timestamp = _now()
        conn.execute(
            "INSERT INTO training_days (id, plan_id, day_number, scheduled_date, start_time,"
            " end_time, objectives, summary, position, created_at, updated_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                day_id,
                plan_id,
                source.day_number,
                source.scheduled_date.isoformat() if source.scheduled_date else None,
                source.start_time,
                source.end_time,
                source.objectives,
                source.summary,
                position if position is not None else source.position,
                timestamp,
                timestamp,
            ),
        )
        return day_id

    def _clone_session(self, conn: Any, day_id: str, source: TrainingSession) -> str:
        session_id = _new_id()
        timestamp = _now()
        conn.execute(
            "INSERT INTO training_sessions (id, day_id, title, description, start_time, end_time,"
            " session_type, trainer_notes, position, created_at, updated_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                session_id,
                day_id,
                source.title,
                source.description,
                source.start_time,
                source.end_time,
                source.session_type,
                source.trainer_notes,
                source.position,
                timestamp,
                timestamp,
            ),
        )
        for activity in source.activities:
            conn.execute(
                "INSERT INTO session_activities (id, session_id, title, kind, duration_minutes,"
                " description, position, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    _new_id(),
                    session_id,
                    activity.title,
                    activity.kind,
                    activity.duration_minutes,
                    activity.description,
                    activity.position,
                    timestamp,
                    timestamp,
                ),
            )
        return session_id

    def _clone_topics(
        self, conn: Any, session_id: str, parent_id: str | None, topics: list[Topic]
    ) -> None:
        for topic in topics:
            new_id = self._clone_topic(conn, session_id, parent_id, topic, topic.position)
            self._clone_topics(conn, session_id, new_id, topic.children)

    def _clone_topic(
        self,
        conn: Any,
        session_id: str,
        parent_id: str | None,
        source: Topic,
        position: int,
    ) -> str:
        topic_id = _new_id()
        timestamp = _now()
        conn.execute(
            "INSERT INTO topics (id, session_id, parent_id, title, description, position,"
            " estimated_minutes, is_flexible, difficulty, priority, prerequisites,"
            " trainer_notes, completion_status, created_at, updated_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                topic_id,
                session_id,
                parent_id,
                source.title,
                source.description,
                position,
                source.estimated_minutes,
                int(source.is_flexible),
                source.difficulty,
                source.priority,
                source.prerequisites,
                source.trainer_notes,
                source.completion_status,
                timestamp,
                timestamp,
            ),
        )
        for objective in source.objectives:
            conn.execute(
                "INSERT INTO learning_objectives (id, topic_id, description, measurable_outcome,"
                " bloom_level, assessment_method, priority, position, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    _new_id(),
                    topic_id,
                    objective.description,
                    objective.measurable_outcome,
                    objective.bloom_level,
                    objective.assessment_method,
                    objective.priority,
                    objective.position,
                    timestamp,
                    timestamp,
                ),
            )
        return topic_id


def _copy_title(title: str) -> str:
    suffix = " (copy)"
    if len(title) + len(suffix) <= 200:
        return f"{title}{suffix}"
    return f"{title[: 200 - len(suffix)].rstrip()}{suffix}"
