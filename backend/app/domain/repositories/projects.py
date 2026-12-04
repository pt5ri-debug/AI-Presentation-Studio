"""SQLite-backed project persistence."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from app import SCHEMA_VERSION
from app.db.engine import Database
from app.domain.schemas.project import Project, ProjectCreate

_LIST_SQL = (
    "SELECT id, title, description, language, target_audience, duration_days,"
    " status, schema_version, created_at, updated_at"
    " FROM projects ORDER BY updated_at DESC, id LIMIT ? OFFSET ?"
)
_GET_SQL = (
    "SELECT id, title, description, language, target_audience, duration_days,"
    " status, schema_version, created_at, updated_at FROM projects WHERE id = ?"
)
_INSERT_SQL = (
    "INSERT INTO projects (id, title, description, language, target_audience,"
    " duration_days, status, schema_version, created_at, updated_at)"
    " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
)


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


class ProjectRepository:
    def __init__(self, db: Database) -> None:
        self._db = db

    def list(self, *, limit: int, offset: int) -> tuple[list[Project], int]:
        with self._db.connection() as conn:
            total = conn.execute("SELECT COUNT(*) AS count FROM projects").fetchone()["count"]
            rows = conn.execute(_LIST_SQL, (limit, offset)).fetchall()
        return [Project.model_validate(dict(row)) for row in rows], int(total)

    def get(self, project_id: str) -> Project | None:
        with self._db.connection() as conn:
            row = conn.execute(_GET_SQL, (project_id,)).fetchone()
        return Project.model_validate(dict(row)) if row else None

    def create(self, payload: ProjectCreate) -> Project:
        project_id = uuid.uuid4().hex
        timestamp = _now()
        record = Project(
            id=project_id,
            status="draft",
            schema_version=SCHEMA_VERSION,
            created_at=timestamp,
            updated_at=timestamp,
            **payload.model_dump(),
        )
        with self._db.transaction() as conn:
            conn.execute(
                _INSERT_SQL,
                (
                    record.id,
                    record.title,
                    record.description,
                    record.language,
                    record.target_audience,
                    record.duration_days,
                    record.status,
                    record.schema_version,
                    timestamp,
                    timestamp,
                ),
            )
        return record

    def delete(self, project_id: str) -> bool:
        with self._db.transaction() as conn:
            cursor = conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
        return cursor.rowcount > 0
