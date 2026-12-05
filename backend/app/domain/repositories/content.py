"""SQLite persistence for the content and trainer engine.

All content hangs off one package per plan. Every write runs inside a
transaction, and ``build_snapshot``/``restore_snapshot`` let the version manager
capture and re-apply a package without touching the Phase 2 plan tables.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import UTC, datetime
from typing import Any

from app.core.errors import NotFoundError
from app.db.engine import Database
from app.domain.schemas.content import (
    AssessmentOption,
    AssessmentQuestion,
    ContentActivity,
    ContentApproval,
    ContentExample,
    ContentObjective,
    ContentPackage,
    ContentReference,
    ContentSection,
    ContentVersion,
    GenerationJob,
    LearnerMaterial,
    QualityFinding,
    ReviewComment,
    TopicContent,
    TrainerGuide,
)

PACKAGE_COLUMNS = (
    "id, project_id, plan_id, title, description, language, training_level, target_audience,"
    " content_depth, status, approval_status, current_version, last_generated_at, archived_at,"
    " created_at, updated_at"
)

TOPIC_CONTENT_COLUMNS = (
    "id, package_id, topic_id, title, introduction, prerequisites, key_concepts,"
    " detailed_explanation, procedures, common_mistakes, best_practices, discussion_questions,"
    " key_takeaways, summary, depth, status, origin, manually_edited, version, ai_task_id,"
    " created_at, updated_at"
)

TOPIC_JSON_FIELDS = (
    "key_concepts",
    "procedures",
    "common_mistakes",
    "best_practices",
    "discussion_questions",
    "key_takeaways",
)

EXAMPLE_JSON_FIELDS = ("tasks", "reference_ids")
ACTIVITY_JSON_FIELDS = ("materials", "objective_ids")
GUIDE_JSON_FIELDS = (
    "materials",
    "sequence",
    "key_points",
    "suggested_explanations",
    "questions",
    "expected_responses",
    "misconceptions",
    "transitions",
    "knowledge_checks",
)
MATERIAL_JSON_FIELDS = (
    "summaries",
    "definitions",
    "examples",
    "exercises",
    "reference_list",
    "practice_questions",
)

GUIDE_COLUMNS = (
    "id, package_id, session_id, preparation, materials, opening, sequence, key_points,"
    " suggested_explanations, questions, expected_responses, misconceptions, demonstration,"
    " facilitation, time_management, transitions, knowledge_checks, closing, planned_minutes,"
    " status, origin, manually_edited, created_at, updated_at"
)

MATERIAL_COLUMNS = (
    "id, package_id, session_id, notes, summaries, definitions, examples, exercises,"
    " reference_list, practice_questions, note_areas, visibility, include_answers, status,"
    " origin, manually_edited, created_at, updated_at"
)

CHILD_TABLES = (
    "assessment_options",
    "assessment_questions",
    "content_sections",
    "content_examples",
    "content_activities",
    "content_objectives",
    "trainer_guides",
    "learner_materials",
    "content_references",
    "topic_contents",
)


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="microseconds")


def _new_id() -> str:
    return uuid.uuid4().hex


def _loads(value: Any, fallback: list[Any]) -> list[Any]:
    if isinstance(value, list):
        return value
    if not value:
        return list(fallback)
    try:
        decoded = json.loads(value)
    except (TypeError, json.JSONDecodeError):
        return list(fallback)
    return decoded if isinstance(decoded, list) else list(fallback)


def _dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def _row(row: sqlite3.Row) -> dict[str, Any]:
    return dict(row)


def _package_from_row(row: Any) -> ContentPackage:
    return ContentPackage.model_validate(_row(row))


def _topic_content_from_row(row: Any) -> TopicContent:
    data = _row(row)
    for field in TOPIC_JSON_FIELDS:
        data[field] = _loads(data.get(field), [])
    data["manually_edited"] = bool(data["manually_edited"])
    return TopicContent.model_validate(data)


def _section_from_row(row: Any) -> ContentSection:
    data = _row(row)
    data["manually_edited"] = bool(data["manually_edited"])
    return ContentSection.model_validate(data)


def _objective_from_row(row: Any) -> ContentObjective:
    return ContentObjective.model_validate(_row(row))


def _example_from_row(row: Any) -> ContentExample:
    data = _row(row)
    for field in EXAMPLE_JSON_FIELDS:
        data[field] = _loads(data.get(field), [])
    return ContentExample.model_validate(data)


def _activity_from_row(row: Any) -> ContentActivity:
    data = _row(row)
    for field in ACTIVITY_JSON_FIELDS:
        data[field] = _loads(data.get(field), [])
    return ContentActivity.model_validate(data)


def _option_from_row(row: Any) -> AssessmentOption:
    data = _row(row)
    data["is_correct"] = bool(data["is_correct"])
    return AssessmentOption.model_validate(data)


def _question_from_row(row: Any, options: list[AssessmentOption]) -> AssessmentQuestion:
    data = _row(row)
    data["rubric"] = _loads(data.get("rubric"), [])
    data["learner_visible"] = bool(data["learner_visible"])
    data["options"] = options
    return AssessmentQuestion.model_validate(data)


def _guide_from_row(row: Any) -> TrainerGuide:
    data = _row(row)
    for field in GUIDE_JSON_FIELDS:
        data[field] = _loads(data.get(field), [])
    data["manually_edited"] = bool(data["manually_edited"])
    sequence = data.get("sequence") or []
    data["sequence_minutes"] = sum(int(item.get("minutes", 0)) for item in sequence)
    data["fits_session"] = data["sequence_minutes"] <= data["planned_minutes"]
    return TrainerGuide.model_validate(data)


def _material_from_row(row: Any) -> LearnerMaterial:
    data = _row(row)
    for field in MATERIAL_JSON_FIELDS:
        data[field] = _loads(data.get(field), [])
    data["include_answers"] = bool(data["include_answers"])
    data["manually_edited"] = bool(data["manually_edited"])
    return LearnerMaterial.model_validate(data)


def _reference_from_row(row: Any) -> ContentReference:
    return ContentReference.model_validate(_row(row))


def _quality_from_row(row: Any) -> QualityFinding:
    data = _row(row)
    data["resolved"] = bool(data["resolved"])
    return QualityFinding.model_validate(data)


def _version_from_row(row: Any) -> ContentVersion:
    return ContentVersion.model_validate(_row(row))


def _approval_from_row(row: Any) -> ContentApproval:
    return ContentApproval.model_validate(_row(row))


def _comment_from_row(row: Any) -> ReviewComment:
    data = _row(row)
    data["resolved"] = bool(data["resolved"])
    return ReviewComment.model_validate(data)


def _job_from_row(row: Any) -> GenerationJob:
    data = _row(row)
    try:
        data["options"] = json.loads(data.get("options") or "{}")
    except json.JSONDecodeError:
        data["options"] = {}
    return GenerationJob.model_validate(data)


class ContentRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    # ------------------------------------------------------------------ packages
    def create_package(
        self, *, project_id: str, plan_id: str, fields: dict[str, Any]
    ) -> ContentPackage:
        package_id = _new_id()
        now = _now()
        with self.db.transaction() as conn:
            conn.execute(
                "INSERT INTO content_packages (id, project_id, plan_id, title, description,"
                " language, training_level, target_audience, content_depth, status,"
                " approval_status, current_version, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'draft', 'pending', 1, ?, ?)",
                (
                    package_id,
                    project_id,
                    plan_id,
                    fields["title"],
                    fields.get("description", ""),
                    fields.get("language", "en"),
                    fields.get("training_level", "intermediate"),
                    fields.get("target_audience", ""),
                    fields.get("content_depth", "comprehensive"),
                    now,
                    now,
                ),
            )
        return self.require_package(package_id)

    def find_package(self, package_id: str) -> ContentPackage | None:
        with self.db.connection() as conn:
            row = conn.execute(
                f"SELECT {PACKAGE_COLUMNS} FROM content_packages WHERE id = ?",  # noqa: S608
                (package_id,),
            ).fetchone()
        return None if row is None else _package_from_row(row)

    def require_package(self, package_id: str) -> ContentPackage:
        package = self.find_package(package_id)
        if package is None:
            raise NotFoundError("Content package not found.", details={"package_id": package_id})
        return package

    def find_package_by_plan(self, plan_id: str) -> ContentPackage | None:
        with self.db.connection() as conn:
            row = conn.execute(
                f"SELECT {PACKAGE_COLUMNS} FROM content_packages WHERE plan_id = ?",  # noqa: S608
                (plan_id,),
            ).fetchone()
        return None if row is None else _package_from_row(row)

    def list_packages(
        self, *, project_id: str | None = None, include_archived: bool = False
    ) -> list[ContentPackage]:
        query = f"SELECT {PACKAGE_COLUMNS} FROM content_packages WHERE 1 = 1"  # noqa: S608
        params: list[Any] = []
        if project_id:
            query += " AND project_id = ?"
            params.append(project_id)
        if not include_archived:
            query += " AND archived_at IS NULL"
        query += " ORDER BY updated_at DESC"
        with self.db.connection() as conn:
            rows = conn.execute(query, params).fetchall()
        return [_package_from_row(row) for row in rows]

    def update_package(self, package_id: str, fields: dict[str, Any]) -> ContentPackage:
        allowed = {
            "title",
            "description",
            "language",
            "training_level",
            "target_audience",
            "content_depth",
            "status",
            "approval_status",
            "current_version",
            "last_generated_at",
            "archived_at",
        }
        self._update("content_packages", "id", package_id, fields, allowed)
        return self.require_package(package_id)

    def set_status(
        self,
        package_id: str,
        status: str,
        *,
        approval_status: str | None = None,
        generated: bool = False,
    ) -> ContentPackage:
        fields: dict[str, Any] = {"status": status}
        if approval_status is not None:
            fields["approval_status"] = approval_status
        if generated:
            fields["last_generated_at"] = _now()
        return self.update_package(package_id, fields)

    def next_version(self, package_id: str) -> int:
        """Reserve the next package version inside a transaction."""
        with self.db.transaction() as conn:
            row = conn.execute(
                "SELECT current_version FROM content_packages WHERE id = ?", (package_id,)
            ).fetchone()
            if row is None:
                raise NotFoundError(
                    "Content package not found.", details={"package_id": package_id}
                )
            version = int(row["current_version"]) + 1
            conn.execute(
                "UPDATE content_packages SET current_version = ?, updated_at = ? WHERE id = ?",
                (version, _now(), package_id),
            )
        return version

    def counts(self, package_id: str) -> dict[str, int]:
        with self.db.connection() as conn:

            def scalar(sql: str) -> int:
                return int(conn.execute(sql, (package_id,)).fetchone()[0])

            return {
                "topics_total": scalar(
                    "SELECT COUNT(*) FROM topics t"
                    " JOIN training_sessions s ON s.id = t.session_id"
                    " JOIN training_days d ON d.id = s.day_id"
                    " JOIN training_plans p ON p.id = d.plan_id"
                    " JOIN content_packages c ON c.plan_id = p.id"
                    " WHERE c.id = ?"
                ),
                "topics_with_content": scalar(
                    "SELECT COUNT(*) FROM topic_contents WHERE package_id = ?"
                ),
                "examples": scalar("SELECT COUNT(*) FROM content_examples WHERE package_id = ?"),
                "activities": scalar(
                    "SELECT COUNT(*) FROM content_activities WHERE package_id = ?"
                ),
                "questions": scalar(
                    "SELECT COUNT(*) FROM assessment_questions WHERE package_id = ?"
                ),
                "references": scalar(
                    "SELECT COUNT(*) FROM content_references WHERE package_id = ?"
                ),
                "trainer_guides": scalar(
                    "SELECT COUNT(*) FROM trainer_guides WHERE package_id = ?"
                ),
                "learner_materials": scalar(
                    "SELECT COUNT(*) FROM learner_materials WHERE package_id = ?"
                ),
                "errors": scalar(
                    "SELECT COUNT(*) FROM content_quality_results"
                    " WHERE package_id = ? AND level = 'error' AND resolved = 0"
                ),
                "warnings": scalar(
                    "SELECT COUNT(*) FROM content_quality_results"
                    " WHERE package_id = ? AND level = 'warning' AND resolved = 0"
                ),
            }

    # ------------------------------------------------------------ topic contents
    def upsert_topic_content(
        self, package_id: str, topic_id: str, fields: dict[str, Any]
    ) -> TopicContent:
        now = _now()
        with self.db.transaction() as conn:
            existing = conn.execute(
                "SELECT id, version, manually_edited FROM topic_contents"
                " WHERE package_id = ? AND topic_id = ?",
                (package_id, topic_id),
            ).fetchone()
            values = {
                key: (_dumps(value) if key in TOPIC_JSON_FIELDS else value)
                for key, value in fields.items()
            }
            if existing is None:
                content_id = _new_id()
                values.update(
                    {
                        "id": content_id,
                        "package_id": package_id,
                        "topic_id": topic_id,
                        "version": 1,
                        "created_at": now,
                        "updated_at": now,
                    }
                )
                values.setdefault("title", "Topic")
                columns = ", ".join(values)
                placeholders = ", ".join("?" for _ in values)
                conn.execute(
                    f"INSERT INTO topic_contents ({columns}) VALUES ({placeholders})",  # noqa: S608
                    tuple(values.values()),
                )
                return self._topic_content(conn, content_id)
            values["version"] = int(existing["version"]) + 1
            values["updated_at"] = now
            assignments = ", ".join(f"{key} = ?" for key in values)
            conn.execute(
                f"UPDATE topic_contents SET {assignments} WHERE id = ?",  # noqa: S608
                (*values.values(), existing["id"]),
            )
            return self._topic_content(conn, existing["id"])

    def _topic_content(self, conn: Any, content_id: str) -> TopicContent:
        row = conn.execute(
            f"SELECT {TOPIC_CONTENT_COLUMNS} FROM topic_contents WHERE id = ?",  # noqa: S608
            (content_id,),
        ).fetchone()
        if row is None:
            raise NotFoundError("Topic content not found.", details={"content_id": content_id})
        content = _topic_content_from_row(row)
        sections = conn.execute(
            "SELECT * FROM content_sections WHERE topic_content_id = ?"
            " ORDER BY position, created_at",
            (content_id,),
        ).fetchall()
        content.sections = [_section_from_row(section) for section in sections]
        return content

    def get_topic_content(self, content_id: str) -> TopicContent:
        with self.db.connection() as conn:
            return self._topic_content(conn, content_id)

    def find_topic_content(self, package_id: str, topic_id: str) -> TopicContent | None:
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT id FROM topic_contents WHERE package_id = ? AND topic_id = ?",
                (package_id, topic_id),
            ).fetchone()
            return None if row is None else self._topic_content(conn, row["id"])

    def list_topic_contents(self, package_id: str) -> list[TopicContent]:
        with self.db.connection() as conn:
            rows = conn.execute(
                "SELECT id FROM topic_contents WHERE package_id = ? ORDER BY created_at",
                (package_id,),
            ).fetchall()
            return [self._topic_content(conn, row["id"]) for row in rows]

    def update_topic_content(
        self, content_id: str, fields: dict[str, Any], *, manual: bool = True
    ) -> TopicContent:
        allowed = {
            "title",
            "introduction",
            "prerequisites",
            "key_concepts",
            "detailed_explanation",
            "procedures",
            "common_mistakes",
            "best_practices",
            "discussion_questions",
            "key_takeaways",
            "summary",
            "depth",
            "status",
            "origin",
            "ai_task_id",
        }
        updates = {key: value for key, value in fields.items() if key in allowed}
        if manual:
            updates["manually_edited"] = 1
            updates["status"] = "edited"
        with self.db.transaction() as conn:
            current = conn.execute(
                "SELECT version FROM topic_contents WHERE id = ?", (content_id,)
            ).fetchone()
            if current is None:
                raise NotFoundError("Topic content not found.", details={"content_id": content_id})
            updates["version"] = int(current["version"]) + 1
            updates["updated_at"] = _now()
            assignments = ", ".join(f"{key} = ?" for key in updates if key not in TOPIC_JSON_FIELDS)
            params: list[Any] = [
                value for key, value in updates.items() if key not in TOPIC_JSON_FIELDS
            ]
            for field in TOPIC_JSON_FIELDS:
                if field in updates:
                    assignments += f", {field} = ?"
                    params.append(_dumps(updates[field]))
            conn.execute(
                f"UPDATE topic_contents SET {assignments} WHERE id = ?",  # noqa: S608
                (*params, content_id),
            )
            return self._topic_content(conn, content_id)

    def delete_topic_content(self, content_id: str) -> bool:
        with self.db.transaction() as conn:
            cursor = conn.execute("DELETE FROM topic_contents WHERE id = ?", (content_id,))
            return cursor.rowcount > 0

    # ---------------------------------------------------------------- sections
    def create_section(self, topic_content_id: str, fields: dict[str, Any]) -> ContentSection:
        section_id = _new_id()
        now = _now()
        with self.db.transaction() as conn:
            position = fields.get("position")
            if position is None:
                position = int(
                    conn.execute(
                        "SELECT COALESCE(MAX(position), -1) + 1 FROM content_sections"
                        " WHERE topic_content_id = ?",
                        (topic_content_id,),
                    ).fetchone()[0]
                )
            conn.execute(
                "INSERT INTO content_sections (id, topic_content_id, section_type, heading, body,"
                " position, origin, manually_edited, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?, ?, 'manual', 1, ?, ?)",
                (
                    section_id,
                    topic_content_id,
                    fields.get("section_type", "custom"),
                    fields["heading"],
                    fields.get("body", ""),
                    position,
                    now,
                    now,
                ),
            )
            row = conn.execute(
                "SELECT * FROM content_sections WHERE id = ?", (section_id,)
            ).fetchone()
        return _section_from_row(row)

    def update_section(self, section_id: str, fields: dict[str, Any]) -> ContentSection:
        allowed = {"heading", "body", "section_type", "position"}
        updates = {key: value for key, value in fields.items() if key in allowed}
        updates["manually_edited"] = 1
        updates["updated_at"] = _now()
        self._update("content_sections", "id", section_id, updates, set(updates))
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM content_sections WHERE id = ?", (section_id,)
            ).fetchone()
        if row is None:
            raise NotFoundError("Content section not found.", details={"section_id": section_id})
        return _section_from_row(row)

    def delete_section(self, section_id: str) -> bool:
        with self.db.transaction() as conn:
            cursor = conn.execute("DELETE FROM content_sections WHERE id = ?", (section_id,))
            return cursor.rowcount > 0

    def reorder_sections(self, topic_content_id: str, ids: list[str]) -> None:
        with self.db.transaction() as conn:
            for position, section_id in enumerate(ids):
                conn.execute(
                    "UPDATE content_sections SET position = ?, updated_at = ?"
                    " WHERE id = ? AND topic_content_id = ?",
                    (position, _now(), section_id, topic_content_id),
                )

    # -------------------------------------------------------------- objectives
    def list_objectives(
        self, package_id: str, topic_id: str | None = None
    ) -> list[ContentObjective]:
        query = "SELECT * FROM content_objectives WHERE package_id = ?"
        params: list[Any] = [package_id]
        if topic_id:
            query += " AND topic_id = ?"
            params.append(topic_id)
        query += " ORDER BY topic_id, position"
        with self.db.connection() as conn:
            rows = conn.execute(query, params).fetchall()
        return [_objective_from_row(row) for row in rows]

    def create_objective(self, package_id: str, fields: dict[str, Any]) -> ContentObjective:
        objective_id = _new_id()
        now = _now()
        with self.db.transaction() as conn:
            position = fields.get("position")
            if position is None:
                position = int(
                    conn.execute(
                        "SELECT COALESCE(MAX(position), -1) + 1 FROM content_objectives"
                        " WHERE topic_id = ?",
                        (fields["topic_id"],),
                    ).fetchone()[0]
                )
            conn.execute(
                "INSERT INTO content_objectives (id, package_id, topic_id, source_objective_id,"
                " description, measurable_action, bloom_level, assessment_method, priority,"
                " position, status, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    objective_id,
                    package_id,
                    fields["topic_id"],
                    fields.get("source_objective_id"),
                    fields["description"],
                    fields.get("measurable_action", ""),
                    fields.get("bloom_level", "understand"),
                    fields.get("assessment_method", ""),
                    fields.get("priority", "normal"),
                    position,
                    fields.get("status", "proposed"),
                    now,
                    now,
                ),
            )
            row = conn.execute(
                "SELECT * FROM content_objectives WHERE id = ?", (objective_id,)
            ).fetchone()
        return _objective_from_row(row)

    def update_objective(self, objective_id: str, fields: dict[str, Any]) -> ContentObjective:
        allowed = {
            "description",
            "measurable_action",
            "bloom_level",
            "assessment_method",
            "priority",
            "status",
            "position",
        }
        updates = {key: value for key, value in fields.items() if key in allowed}
        updates["updated_at"] = _now()
        self._update("content_objectives", "id", objective_id, updates, set(updates))
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM content_objectives WHERE id = ?", (objective_id,)
            ).fetchone()
        if row is None:
            raise NotFoundError("Objective not found.", details={"objective_id": objective_id})
        return _objective_from_row(row)

    def delete_objective(self, objective_id: str) -> bool:
        with self.db.transaction() as conn:
            cursor = conn.execute("DELETE FROM content_objectives WHERE id = ?", (objective_id,))
            return cursor.rowcount > 0

    def replace_proposed_objectives(
        self, package_id: str, topic_id: str, objectives: list[dict[str, Any]]
    ) -> None:
        with self.db.transaction() as conn:
            conn.execute(
                "DELETE FROM content_objectives WHERE package_id = ? AND topic_id = ?"
                " AND status = 'proposed'",
                (package_id, topic_id),
            )
            for position, objective in enumerate(objectives):
                conn.execute(
                    "INSERT INTO content_objectives (id, package_id, topic_id, source_objective_id,"
                    " description, measurable_action, bloom_level, assessment_method, priority,"
                    " position, status, created_at, updated_at)"
                    " VALUES (?, ?, ?, NULL, ?, ?, ?, ?, ?, ?, 'proposed', ?, ?)",
                    (
                        _new_id(),
                        package_id,
                        topic_id,
                        objective["description"],
                        objective.get("measurable_action", ""),
                        objective.get("bloom_level", "understand"),
                        objective.get("assessment_method", ""),
                        objective.get("priority", "normal"),
                        position,
                        _now(),
                        _now(),
                    ),
                )

    # ---------------------------------------------------------------- examples
    def list_examples(self, package_id: str, topic_id: str | None = None) -> list[ContentExample]:
        query = "SELECT * FROM content_examples WHERE package_id = ?"
        params: list[Any] = [package_id]
        if topic_id:
            query += " AND topic_id = ?"
            params.append(topic_id)
        query += " ORDER BY topic_id, position"
        with self.db.connection() as conn:
            rows = conn.execute(query, params).fetchall()
        return [_example_from_row(row) for row in rows]

    def get_example(self, example_id: str) -> ContentExample:
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM content_examples WHERE id = ?", (example_id,)
            ).fetchone()
        if row is None:
            raise NotFoundError("Example not found.", details={"example_id": example_id})
        return _example_from_row(row)

    def create_example(self, package_id: str, fields: dict[str, Any]) -> ContentExample:
        example_id = _new_id()
        now = _now()
        values = {
            key: (_dumps(value) if key in EXAMPLE_JSON_FIELDS else value)
            for key, value in fields.items()
        }
        with self.db.transaction() as conn:
            if "position" not in values or values["position"] is None:
                values["position"] = int(
                    conn.execute(
                        "SELECT COALESCE(MAX(position), -1) + 1 FROM content_examples"
                        " WHERE topic_id = ?",
                        (fields["topic_id"],),
                    ).fetchone()[0]
                )
            values.update(
                {"id": example_id, "package_id": package_id, "created_at": now, "updated_at": now}
            )
            columns = ", ".join(values)
            placeholders = ", ".join("?" for _ in values)
            conn.execute(
                f"INSERT INTO content_examples ({columns}) VALUES ({placeholders})",  # noqa: S608
                tuple(values.values()),
            )
        return self.get_example(example_id)

    def update_example(self, example_id: str, fields: dict[str, Any]) -> ContentExample:
        allowed = {
            "title",
            "description",
            "classification",
            "difficulty",
            "objective_id",
            "scenario",
            "required_information",
            "tasks",
            "expected_answer",
            "explanation",
            "reference_ids",
            "position",
        }
        updates = {key: value for key, value in fields.items() if key in allowed}
        updates["updated_at"] = _now()
        self._update("content_examples", "id", example_id, updates, set(updates))
        return self.get_example(example_id)

    def delete_example(self, example_id: str) -> bool:
        with self.db.transaction() as conn:
            cursor = conn.execute("DELETE FROM content_examples WHERE id = ?", (example_id,))
            return cursor.rowcount > 0

    # -------------------------------------------------------------- activities
    def list_activities(
        self, package_id: str, session_id: str | None = None
    ) -> list[ContentActivity]:
        query = "SELECT * FROM content_activities WHERE package_id = ?"
        params: list[Any] = [package_id]
        if session_id:
            query += " AND session_id = ?"
            params.append(session_id)
        query += " ORDER BY session_id, position"
        with self.db.connection() as conn:
            rows = conn.execute(query, params).fetchall()
        return [_activity_from_row(row) for row in rows]

    def get_activity(self, activity_id: str) -> ContentActivity:
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM content_activities WHERE id = ?", (activity_id,)
            ).fetchone()
        if row is None:
            raise NotFoundError("Activity not found.", details={"activity_id": activity_id})
        return _activity_from_row(row)

    def create_activity(self, package_id: str, fields: dict[str, Any]) -> ContentActivity:
        activity_id = _new_id()
        now = _now()
        values = {
            key: (_dumps(value) if key in ACTIVITY_JSON_FIELDS else value)
            for key, value in fields.items()
        }
        with self.db.transaction() as conn:
            if values.get("position") is None:
                values["position"] = int(
                    conn.execute(
                        "SELECT COALESCE(MAX(position), -1) + 1 FROM content_activities"
                        " WHERE session_id = ?",
                        (fields["session_id"],),
                    ).fetchone()[0]
                )
            values.update(
                {"id": activity_id, "package_id": package_id, "created_at": now, "updated_at": now}
            )
            columns = ", ".join(values)
            placeholders = ", ".join("?" for _ in values)
            conn.execute(
                f"INSERT INTO content_activities ({columns}) VALUES ({placeholders})",  # noqa: S608
                tuple(values.values()),
            )
        return self.get_activity(activity_id)

    def update_activity(self, activity_id: str, fields: dict[str, Any]) -> ContentActivity:
        allowed = {
            "kind",
            "title",
            "purpose",
            "instructions",
            "materials",
            "duration_minutes",
            "format",
            "group_size",
            "expected_output",
            "evaluation_criteria",
            "objective_ids",
            "trainer_instructions",
            "position",
            "topic_id",
        }
        updates = {key: value for key, value in fields.items() if key in allowed}
        updates["updated_at"] = _now()
        self._update("content_activities", "id", activity_id, updates, set(updates))
        return self.get_activity(activity_id)

    def delete_activity(self, activity_id: str) -> bool:
        with self.db.transaction() as conn:
            cursor = conn.execute("DELETE FROM content_activities WHERE id = ?", (activity_id,))
            return cursor.rowcount > 0

    def activity_minutes_for_session(self, package_id: str, session_id: str) -> int:
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT COALESCE(SUM(duration_minutes), 0) FROM content_activities"
                " WHERE package_id = ? AND session_id = ?",
                (package_id, session_id),
            ).fetchone()
        return int(row[0])

    # -------------------------------------------------------------- questions
    def list_questions(
        self, package_id: str, *, session_id: str | None = None, learner_only: bool = False
    ) -> list[AssessmentQuestion]:
        query = "SELECT * FROM assessment_questions WHERE package_id = ?"
        params: list[Any] = [package_id]
        if session_id:
            query += " AND session_id = ?"
            params.append(session_id)
        if learner_only:
            query += " AND learner_visible = 1"
        query += " ORDER BY position, created_at"
        with self.db.connection() as conn:
            rows = conn.execute(query, params).fetchall()
            options = conn.execute(
                "SELECT * FROM assessment_options WHERE question_id IN"
                " (SELECT id FROM assessment_questions WHERE package_id = ?)"
                " ORDER BY position",
                (package_id,),
            ).fetchall()
        by_question: dict[str, list[AssessmentOption]] = {}
        for option in options:
            by_question.setdefault(option["question_id"], []).append(_option_from_row(option))
        return [_question_from_row(row, by_question.get(row["id"], [])) for row in rows]

    def get_question(self, question_id: str) -> AssessmentQuestion:
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM assessment_questions WHERE id = ?", (question_id,)
            ).fetchone()
            if row is None:
                raise NotFoundError("Question not found.", details={"question_id": question_id})
            options = conn.execute(
                "SELECT * FROM assessment_options WHERE question_id = ? ORDER BY position",
                (question_id,),
            ).fetchall()
        return _question_from_row(row, [_option_from_row(option) for option in options])

    def create_question(self, package_id: str, fields: dict[str, Any]) -> AssessmentQuestion:
        question_id = _new_id()
        now = _now()
        options = fields.pop("options", []) or []
        with self.db.transaction() as conn:
            position = fields.get("position")
            if position is None:
                position = int(
                    conn.execute(
                        "SELECT COALESCE(MAX(position), -1) + 1 FROM assessment_questions"
                        " WHERE package_id = ?",
                        (package_id,),
                    ).fetchone()[0]
                )
            conn.execute(
                "INSERT INTO assessment_questions (id, package_id, session_id, topic_id,"
                " objective_id, kind, text, correct_answer, explanation, difficulty, points,"
                " position, rubric, learner_visible, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    question_id,
                    package_id,
                    fields.get("session_id"),
                    fields.get("topic_id"),
                    fields.get("objective_id"),
                    fields.get("kind", "knowledge_check"),
                    fields["text"],
                    fields.get("correct_answer", ""),
                    fields.get("explanation", ""),
                    fields.get("difficulty", "intermediate"),
                    float(fields.get("points", 1)),
                    position,
                    _dumps(fields.get("rubric", [])),
                    1 if fields.get("learner_visible") else 0,
                    now,
                    now,
                ),
            )
            self._insert_options(conn, question_id, options)
        return self.get_question(question_id)

    def update_question(self, question_id: str, fields: dict[str, Any]) -> AssessmentQuestion:
        options = fields.pop("options", None)
        allowed = {
            "kind",
            "text",
            "correct_answer",
            "explanation",
            "difficulty",
            "points",
            "rubric",
            "learner_visible",
            "objective_id",
            "session_id",
            "topic_id",
            "position",
        }
        updates = {key: value for key, value in fields.items() if key in allowed}
        if "rubric" in updates:
            updates["rubric"] = _dumps(updates["rubric"])
        if "learner_visible" in updates:
            updates["learner_visible"] = 1 if updates["learner_visible"] else 0
        updates["updated_at"] = _now()
        with self.db.transaction() as conn:
            if options is not None:
                conn.execute("DELETE FROM assessment_options WHERE question_id = ?", (question_id,))
                self._insert_options(conn, question_id, options)
            assignments = ", ".join(f"{key} = ?" for key in updates)
            conn.execute(
                f"UPDATE assessment_questions SET {assignments} WHERE id = ?",  # noqa: S608
                (*updates.values(), question_id),
            )
        return self.get_question(question_id)

    def _insert_options(self, conn: Any, question_id: str, options: list[dict[str, Any]]) -> None:
        for index, option in enumerate(options):
            position = option.get("position")
            if position is None:
                position = index
            conn.execute(
                "INSERT INTO assessment_options (id, question_id, text, is_correct, position)"
                " VALUES (?, ?, ?, ?, ?)",
                (
                    _new_id(),
                    question_id,
                    option["text"],
                    1 if option.get("is_correct") else 0,
                    position,
                ),
            )

    def delete_question(self, question_id: str) -> bool:
        with self.db.transaction() as conn:
            cursor = conn.execute("DELETE FROM assessment_questions WHERE id = ?", (question_id,))
            return cursor.rowcount > 0

    # ------------------------------------------------------------------ guides
    def list_guides(self, package_id: str) -> list[TrainerGuide]:
        with self.db.connection() as conn:
            rows = conn.execute(
                f"SELECT {GUIDE_COLUMNS} FROM trainer_guides WHERE package_id = ?",  # noqa: S608
                (package_id,),
            ).fetchall()
        return [_guide_from_row(row) for row in rows]

    def find_guide(self, package_id: str, session_id: str) -> TrainerGuide | None:
        with self.db.connection() as conn:
            row = conn.execute(
                f"SELECT {GUIDE_COLUMNS} FROM trainer_guides"  # noqa: S608
                " WHERE package_id = ? AND session_id = ?",
                (package_id, session_id),
            ).fetchone()
        return None if row is None else _guide_from_row(row)

    def get_guide(self, guide_id: str) -> TrainerGuide:
        with self.db.connection() as conn:
            row = conn.execute(
                f"SELECT {GUIDE_COLUMNS} FROM trainer_guides WHERE id = ?",  # noqa: S608
                (guide_id,),
            ).fetchone()
        if row is None:
            raise NotFoundError("Trainer guide not found.", details={"guide_id": guide_id})
        return _guide_from_row(row)

    def upsert_guide(
        self, package_id: str, session_id: str, fields: dict[str, Any], *, manual: bool
    ) -> TrainerGuide:
        values = {
            key: (_dumps(value) if key in GUIDE_JSON_FIELDS else value)
            for key, value in fields.items()
        }
        now = _now()
        with self.db.transaction() as conn:
            existing = conn.execute(
                "SELECT id FROM trainer_guides WHERE package_id = ? AND session_id = ?",
                (package_id, session_id),
            ).fetchone()
            if existing is None:
                guide_id = _new_id()
                values.update(
                    {
                        "id": guide_id,
                        "package_id": package_id,
                        "session_id": session_id,
                        "created_at": now,
                        "updated_at": now,
                        "manually_edited": 1 if manual else 0,
                        "origin": "manual" if manual else "ai",
                    }
                )
                columns = ", ".join(values)
                placeholders = ", ".join("?" for _ in values)
                conn.execute(
                    f"INSERT INTO trainer_guides ({columns}) VALUES ({placeholders})",  # noqa: S608
                    tuple(values.values()),
                )
            else:
                values["updated_at"] = now
                if manual:
                    values["manually_edited"] = 1
                    values["status"] = "edited"
                assignments = ", ".join(f"{key} = ?" for key in values)
                conn.execute(
                    f"UPDATE trainer_guides SET {assignments} WHERE id = ?",  # noqa: S608
                    (*values.values(), existing["id"]),
                )
        guide = self.find_guide(package_id, session_id)
        assert guide is not None
        return guide

    def update_guide(self, guide_id: str, fields: dict[str, Any]) -> TrainerGuide:
        allowed = set(GUIDE_JSON_FIELDS) | {
            "preparation",
            "opening",
            "demonstration",
            "facilitation",
            "time_management",
            "closing",
            "planned_minutes",
            "status",
        }
        updates = {
            key: (_dumps(value) if key in GUIDE_JSON_FIELDS else value)
            for key, value in fields.items()
            if key in allowed
        }
        updates["manually_edited"] = 1
        updates["updated_at"] = _now()
        self._update("trainer_guides", "id", guide_id, updates, set(updates))
        return self.get_guide(guide_id)

    # --------------------------------------------------------------- materials
    def list_materials(self, package_id: str) -> list[LearnerMaterial]:
        with self.db.connection() as conn:
            rows = conn.execute(
                f"SELECT {MATERIAL_COLUMNS} FROM learner_materials WHERE package_id = ?",  # noqa: S608
                (package_id,),
            ).fetchall()
        return [_material_from_row(row) for row in rows]

    def find_material(self, package_id: str, session_id: str) -> LearnerMaterial | None:
        with self.db.connection() as conn:
            row = conn.execute(
                f"SELECT {MATERIAL_COLUMNS} FROM learner_materials"  # noqa: S608
                " WHERE package_id = ? AND session_id = ?",
                (package_id, session_id),
            ).fetchone()
        return None if row is None else _material_from_row(row)

    def get_material(self, material_id: str) -> LearnerMaterial:
        with self.db.connection() as conn:
            row = conn.execute(
                f"SELECT {MATERIAL_COLUMNS} FROM learner_materials WHERE id = ?",  # noqa: S608
                (material_id,),
            ).fetchone()
        if row is None:
            raise NotFoundError("Learner material not found.", details={"material_id": material_id})
        return _material_from_row(row)

    def upsert_material(
        self, package_id: str, session_id: str, fields: dict[str, Any], *, manual: bool
    ) -> LearnerMaterial:
        values = {
            key: (_dumps(value) if key in MATERIAL_JSON_FIELDS else value)
            for key, value in fields.items()
        }
        now = _now()
        with self.db.transaction() as conn:
            existing = conn.execute(
                "SELECT id FROM learner_materials WHERE package_id = ? AND session_id = ?",
                (package_id, session_id),
            ).fetchone()
            if existing is None:
                material_id = _new_id()
                values.update(
                    {
                        "id": material_id,
                        "package_id": package_id,
                        "session_id": session_id,
                        "created_at": now,
                        "updated_at": now,
                        "manually_edited": 1 if manual else 0,
                        "origin": "manual" if manual else "ai",
                    }
                )
                columns = ", ".join(values)
                placeholders = ", ".join("?" for _ in values)
                conn.execute(
                    f"INSERT INTO learner_materials ({columns}) VALUES ({placeholders})",  # noqa: S608
                    tuple(values.values()),
                )
            else:
                values["updated_at"] = now
                if manual:
                    values["manually_edited"] = 1
                    values["status"] = "edited"
                assignments = ", ".join(f"{key} = ?" for key in values)
                conn.execute(
                    f"UPDATE learner_materials SET {assignments} WHERE id = ?",  # noqa: S608
                    (*values.values(), existing["id"]),
                )
        material = self.find_material(package_id, session_id)
        assert material is not None
        return material

    def update_material(self, material_id: str, fields: dict[str, Any]) -> LearnerMaterial:
        allowed = set(MATERIAL_JSON_FIELDS) | {
            "notes",
            "note_areas",
            "visibility",
            "include_answers",
            "status",
        }
        updates = {
            key: (_dumps(value) if key in MATERIAL_JSON_FIELDS else value)
            for key, value in fields.items()
            if key in allowed
        }
        if "include_answers" in updates:
            updates["include_answers"] = 1 if updates["include_answers"] else 0
        updates["manually_edited"] = 1
        updates["updated_at"] = _now()
        self._update("learner_materials", "id", material_id, updates, set(updates))
        return self.get_material(material_id)

    # -------------------------------------------------------------- references
    def list_references(
        self, package_id: str, topic_id: str | None = None
    ) -> list[ContentReference]:
        query = "SELECT * FROM content_references WHERE package_id = ?"
        params: list[Any] = [package_id]
        if topic_id:
            query += " AND topic_id = ?"
            params.append(topic_id)
        query += " ORDER BY position, created_at"
        with self.db.connection() as conn:
            rows = conn.execute(query, params).fetchall()
        return [_reference_from_row(row) for row in rows]

    def get_reference(self, reference_id: str) -> ContentReference:
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM content_references WHERE id = ?", (reference_id,)
            ).fetchone()
        if row is None:
            raise NotFoundError("Reference not found.", details={"reference_id": reference_id})
        return _reference_from_row(row)

    def create_reference(self, package_id: str, fields: dict[str, Any]) -> ContentReference:
        reference_id = _new_id()
        now = _now()
        with self.db.transaction() as conn:
            position = fields.get("position")
            if position is None:
                position = int(
                    conn.execute(
                        "SELECT COALESCE(MAX(position), -1) + 1 FROM content_references"
                        " WHERE package_id = ?",
                        (package_id,),
                    ).fetchone()[0]
                )
            conn.execute(
                "INSERT INTO content_references (id, package_id, topic_id, title, author,"
                " publisher, publication_date, url, access_date, source_type, related_section,"
                " notes, verification_status, position, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    reference_id,
                    package_id,
                    fields.get("topic_id"),
                    fields["title"],
                    fields.get("author", ""),
                    fields.get("publisher", ""),
                    fields.get("publication_date", ""),
                    fields.get("url", ""),
                    fields.get("access_date", ""),
                    fields.get("source_type", "other"),
                    fields.get("related_section", ""),
                    fields.get("notes", ""),
                    fields.get("verification_status", "unverified"),
                    position,
                    now,
                    now,
                ),
            )
        return self.get_reference(reference_id)

    def update_reference(self, reference_id: str, fields: dict[str, Any]) -> ContentReference:
        allowed = {
            "title",
            "author",
            "publisher",
            "publication_date",
            "url",
            "access_date",
            "source_type",
            "related_section",
            "notes",
            "verification_status",
            "topic_id",
            "position",
        }
        updates = {key: value for key, value in fields.items() if key in allowed}
        updates["updated_at"] = _now()
        self._update("content_references", "id", reference_id, updates, set(updates))
        return self.get_reference(reference_id)

    def delete_reference(self, reference_id: str) -> bool:
        with self.db.transaction() as conn:
            cursor = conn.execute("DELETE FROM content_references WHERE id = ?", (reference_id,))
            return cursor.rowcount > 0

    # ----------------------------------------------------------------- quality
    def replace_quality(self, package_id: str, run_id: str, findings: list[dict[str, Any]]) -> None:
        with self.db.transaction() as conn:
            conn.execute(
                "DELETE FROM content_quality_results WHERE package_id = ? AND resolved = 0",
                (package_id,),
            )
            for finding in findings:
                conn.execute(
                    "INSERT INTO content_quality_results (id, package_id, run_id, level, code,"
                    " message, target_type, target_id, reason, suggestion, resolved, created_at)"
                    " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)",
                    (
                        _new_id(),
                        package_id,
                        run_id,
                        finding["level"],
                        finding["code"],
                        finding["message"],
                        finding.get("target_type", "package"),
                        finding.get("target_id"),
                        finding.get("reason", ""),
                        finding.get("suggestion", ""),
                        _now(),
                    ),
                )

    def list_quality(
        self, package_id: str, *, level: str | None = None, include_resolved: bool = True
    ) -> list[QualityFinding]:
        query = "SELECT * FROM content_quality_results WHERE package_id = ?"
        params: list[Any] = [package_id]
        if level:
            query += " AND level = ?"
            params.append(level)
        if not include_resolved:
            query += " AND resolved = 0"
        query += " ORDER BY CASE level WHEN 'error' THEN 0 WHEN 'warning' THEN 1"
        query += " WHEN 'suggestion' THEN 2 ELSE 3 END, created_at"
        with self.db.connection() as conn:
            rows = conn.execute(query, params).fetchall()
        return [_quality_from_row(row) for row in rows]

    def resolve_quality(self, finding_id: str, resolved: bool) -> QualityFinding:
        with self.db.transaction() as conn:
            cursor = conn.execute(
                "UPDATE content_quality_results SET resolved = ?, resolved_at = ? WHERE id = ?",
                (1 if resolved else 0, _now() if resolved else None, finding_id),
            )
            if cursor.rowcount == 0:
                raise NotFoundError(
                    "Quality finding not found.", details={"finding_id": finding_id}
                )
            row = conn.execute(
                "SELECT * FROM content_quality_results WHERE id = ?", (finding_id,)
            ).fetchone()
        return _quality_from_row(row)

    # ---------------------------------------------------------------- versions
    def create_version(
        self,
        package_id: str,
        *,
        version: int,
        scope: str,
        scope_id: str | None,
        change_summary: str,
        snapshot: dict[str, Any],
        created_by: str = "system",
    ) -> ContentVersion:
        version_id = _new_id()
        with self.db.transaction() as conn:
            conn.execute(
                "INSERT INTO content_versions (id, package_id, version, scope, scope_id,"
                " change_summary, snapshot, created_by, created_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    version_id,
                    package_id,
                    version,
                    scope,
                    scope_id,
                    change_summary,
                    _dumps(snapshot),
                    created_by,
                    _now(),
                ),
            )
            row = conn.execute(
                "SELECT id, package_id, version, scope, scope_id, change_summary, created_by,"
                " created_at FROM content_versions WHERE id = ?",
                (version_id,),
            ).fetchone()
        return _version_from_row(row)

    def list_versions(self, package_id: str) -> list[ContentVersion]:
        with self.db.connection() as conn:
            rows = conn.execute(
                "SELECT id, package_id, version, scope, scope_id, change_summary, created_by,"
                " created_at FROM content_versions WHERE package_id = ? ORDER BY version DESC",
                (package_id,),
            ).fetchall()
        return [_version_from_row(row) for row in rows]

    def get_version(self, package_id: str, version: int) -> dict[str, Any]:
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT snapshot FROM content_versions WHERE package_id = ? AND version = ?",
                (package_id, version),
            ).fetchone()
        if row is None:
            raise NotFoundError(
                "Content version not found.", details={"version": version, "package_id": package_id}
            )
        return json.loads(row["snapshot"])

    # --------------------------------------------------------------- approvals
    def create_approval(
        self, package_id: str, *, version: int, decision: str, actor: str, notes: str
    ) -> ContentApproval:
        approval_id = _new_id()
        with self.db.transaction() as conn:
            conn.execute(
                "INSERT INTO content_approvals (id, package_id, version, decision, actor, notes,"
                " created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (approval_id, package_id, version, decision, actor, notes, _now()),
            )
            row = conn.execute(
                "SELECT * FROM content_approvals WHERE id = ?", (approval_id,)
            ).fetchone()
        return _approval_from_row(row)

    def list_approvals(self, package_id: str) -> list[ContentApproval]:
        with self.db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM content_approvals WHERE package_id = ? ORDER BY created_at DESC",
                (package_id,),
            ).fetchall()
        return [_approval_from_row(row) for row in rows]

    # ---------------------------------------------------------------- comments
    def list_comments(self, package_id: str) -> list[ReviewComment]:
        with self.db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM content_review_comments WHERE package_id = ? ORDER BY created_at",
                (package_id,),
            ).fetchall()
        return [_comment_from_row(row) for row in rows]

    def create_comment(
        self,
        package_id: str,
        *,
        body: str,
        target_type: str,
        target_id: str | None,
        author: str,
    ) -> ReviewComment:
        comment_id = _new_id()
        with self.db.transaction() as conn:
            conn.execute(
                "INSERT INTO content_review_comments (id, package_id, target_type, target_id,"
                " body, author, resolved, created_at) VALUES (?, ?, ?, ?, ?, ?, 0, ?)",
                (comment_id, package_id, target_type, target_id, body, author, _now()),
            )
            row = conn.execute(
                "SELECT * FROM content_review_comments WHERE id = ?", (comment_id,)
            ).fetchone()
        return _comment_from_row(row)

    def resolve_comment(self, comment_id: str, resolved: bool) -> ReviewComment:
        with self.db.transaction() as conn:
            cursor = conn.execute(
                "UPDATE content_review_comments SET resolved = ?, resolved_at = ? WHERE id = ?",
                (1 if resolved else 0, _now() if resolved else None, comment_id),
            )
            if cursor.rowcount == 0:
                raise NotFoundError("Review comment not found.", details={"comment_id": comment_id})
            row = conn.execute(
                "SELECT * FROM content_review_comments WHERE id = ?", (comment_id,)
            ).fetchone()
        return _comment_from_row(row)

    # -------------------------------------------------------------------- jobs
    def create_job(self, package_id: str, fields: dict[str, Any]) -> GenerationJob:
        job_id = _new_id()
        now = _now()
        with self.db.transaction() as conn:
            conn.execute(
                "INSERT INTO content_generation_jobs (id, package_id, scope, scope_id, depth,"
                " status, progress, message, options, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?, 'queued', 0, '', ?, ?, ?)",
                (
                    job_id,
                    package_id,
                    fields["scope"],
                    fields.get("scope_id"),
                    fields.get("depth", "comprehensive"),
                    _dumps(fields.get("options", {})),
                    now,
                    now,
                ),
            )
        return self.get_job(job_id)

    def get_job(self, job_id: str) -> GenerationJob:
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM content_generation_jobs WHERE id = ?", (job_id,)
            ).fetchone()
        if row is None:
            raise NotFoundError("Generation job not found.", details={"job_id": job_id})
        return _job_from_row(row)

    def update_job(self, job_id: str, fields: dict[str, Any]) -> GenerationJob:
        allowed = {
            "status",
            "progress",
            "message",
            "ai_task_id",
            "result_summary",
            "error_code",
            "error_message",
            "started_at",
            "finished_at",
        }
        updates = {key: value for key, value in fields.items() if key in allowed}
        updates["updated_at"] = _now()
        self._update("content_generation_jobs", "id", job_id, updates, set(updates))
        return self.get_job(job_id)

    def list_jobs(self, package_id: str, *, limit: int = 20) -> list[GenerationJob]:
        with self.db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM content_generation_jobs WHERE package_id = ?"
                " ORDER BY created_at DESC LIMIT ?",
                (package_id, limit),
            ).fetchall()
        return [_job_from_row(row) for row in rows]

    def active_jobs(self) -> list[GenerationJob]:
        with self.db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM content_generation_jobs WHERE status IN ('queued', 'running')"
                " ORDER BY created_at"
            ).fetchall()
        return [_job_from_row(row) for row in rows]

    def fail_interrupted_jobs(self) -> int:
        with self.db.transaction() as conn:
            cursor = conn.execute(
                "UPDATE content_generation_jobs SET status = 'failed',"
                " error_code = 'interrupted',"
                " error_message = 'The application stopped before generation finished.',"
                " finished_at = ?, updated_at = ?"
                " WHERE status IN ('queued', 'running')",
                (_now(), _now()),
            )
            return cursor.rowcount

    # --------------------------------------------------------------- snapshots
    def build_snapshot(self, package_id: str) -> dict[str, Any]:
        with self.db.connection() as conn:
            package = conn.execute(
                f"SELECT {PACKAGE_COLUMNS} FROM content_packages WHERE id = ?",  # noqa: S608
                (package_id,),
            ).fetchone()
            if package is None:
                raise NotFoundError(
                    "Content package not found.", details={"package_id": package_id}
                )
            snapshot: dict[str, Any] = {"package": dict(package)}
            for table in CHILD_TABLES:
                if table == "assessment_options":
                    rows = conn.execute(
                        "SELECT o.* FROM assessment_options o"
                        " JOIN assessment_questions q ON q.id = o.question_id"
                        " WHERE q.package_id = ?",
                        (package_id,),
                    ).fetchall()
                elif table == "content_sections":
                    rows = conn.execute(
                        "SELECT s.* FROM content_sections s"
                        " JOIN topic_contents t ON t.id = s.topic_content_id"
                        " WHERE t.package_id = ?",
                        (package_id,),
                    ).fetchall()
                else:
                    rows = conn.execute(
                        f"SELECT * FROM {table} WHERE package_id = ?",  # noqa: S608
                        (package_id,),
                    ).fetchall()
                snapshot[table] = [dict(row) for row in rows]
        return snapshot

    def restore_snapshot(self, package_id: str, snapshot: dict[str, Any]) -> None:
        with self.db.transaction() as conn:
            conn.execute(
                "DELETE FROM assessment_options WHERE question_id IN"
                " (SELECT id FROM assessment_questions WHERE package_id = ?)",
                (package_id,),
            )
            conn.execute(
                "DELETE FROM content_sections WHERE topic_content_id IN"
                " (SELECT id FROM topic_contents WHERE package_id = ?)",
                (package_id,),
            )
            for table in (
                "assessment_questions",
                "content_examples",
                "content_activities",
                "content_objectives",
                "trainer_guides",
                "learner_materials",
                "content_references",
                "topic_contents",
            ):
                conn.execute(f"DELETE FROM {table} WHERE package_id = ?", (package_id,))  # noqa: S608

            package = snapshot.get("package", {})
            allowed = {
                "title",
                "description",
                "language",
                "training_level",
                "target_audience",
                "content_depth",
                "status",
                "approval_status",
                "last_generated_at",
                "archived_at",
            }
            updates = {key: package[key] for key in allowed if key in package}
            updates["updated_at"] = _now()
            assignments = ", ".join(f"{key} = ?" for key in updates)
            conn.execute(
                f"UPDATE content_packages SET {assignments} WHERE id = ?",  # noqa: S608
                (*updates.values(), package_id),
            )

            for table in (
                "topic_contents",
                "content_objectives",
                "content_examples",
                "content_activities",
                "trainer_guides",
                "learner_materials",
                "content_references",
                "content_sections",
                "assessment_questions",
                "assessment_options",
            ):
                for row in snapshot.get(table, []):
                    columns = ", ".join(row)
                    placeholders = ", ".join("?" for _ in row)
                    conn.execute(
                        f"INSERT INTO {table} ({columns}) VALUES ({placeholders})",  # noqa: S608
                        tuple(row.values()),
                    )

    # ----------------------------------------------------------------- helpers
    def _update(
        self,
        table: str,
        id_column: str,
        id_value: str,
        fields: dict[str, Any],
        allowed: set[str],
    ) -> None:
        updates = {key: value for key, value in fields.items() if key in allowed}
        if not updates:
            return
        assignments = ", ".join(f"{key} = ?" for key in updates)
        with self.db.transaction() as conn:
            cursor = conn.execute(
                f"UPDATE {table} SET {assignments} WHERE {id_column} = ?",  # noqa: S608
                (*updates.values(), id_value),
            )
            if cursor.rowcount == 0:
                raise NotFoundError(f"{table} record not found.", details={"id": id_value})
