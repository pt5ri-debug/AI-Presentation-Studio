"""SQLite-backed project persistence."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from app import SCHEMA_VERSION
from app.db.engine import Database
from app.domain.schemas.project import (
    MAX_NAME,
    Project,
    ProjectCreate,
    ProjectSort,
    ProjectUpdate,
)

_COLUMNS = (
    "id, name, description, main_subject, presentation_language, interface_language,"
    " target_audience, training_level, training_days, location, status, schema_version,"
    " created_at, updated_at, last_opened_at"
)

_ORDER_BY: dict[ProjectSort, str] = {
    "updated": "updated_at DESC, id",
    "created": "created_at DESC, id",
    "name": "name COLLATE NOCASE ASC, id",
    "recent": "COALESCE(last_opened_at, updated_at) DESC, id",
}

# Fragments below are module constants; every user value is a bound parameter.
_SEARCH_SQL = (
    " WHERE name LIKE ? ESCAPE '\\'"
    " OR description LIKE ? ESCAPE '\\'"
    " OR main_subject LIKE ? ESCAPE '\\'"
)

_COPY_SUFFIX = " (copy)"


def _now() -> str:
    # Microseconds keep ordering stable when several writes share a second.
    return datetime.now(UTC).isoformat(timespec="microseconds")


def _like(term: str) -> str:
    escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def copy_name(name: str) -> str:
    """Derive a unique-ish copy name that still fits the column constraint."""
    candidate = f"{name}{_COPY_SUFFIX}"
    if len(candidate) <= MAX_NAME:
        return candidate
    return f"{name[: MAX_NAME - len(_COPY_SUFFIX)].rstrip()}{_COPY_SUFFIX}"


class ProjectRepository:
    def __init__(self, db: Database) -> None:
        self._db = db

    def list(
        self,
        *,
        limit: int,
        offset: int,
        search: str | None = None,
        sort: ProjectSort = "updated",
    ) -> tuple[list[Project], int]:
        order = _ORDER_BY[sort]
        term = (search or "").strip()
        params: tuple[object, ...] = ()
        where = ""
        if term:
            where = _SEARCH_SQL
            params = (_like(term),) * 3

        with self._db.connection() as conn:
            total = conn.execute(
                f"SELECT COUNT(*) AS count FROM projects{where}",  # noqa: S608
                params,
            ).fetchone()["count"]
            rows = conn.execute(
                f"SELECT {_COLUMNS} FROM projects{where} ORDER BY {order}"  # noqa: S608
                " LIMIT ? OFFSET ?",
                (*params, limit, offset),
            ).fetchall()
        return [Project.model_validate(dict(row)) for row in rows], int(total)

    def get(self, project_id: str) -> Project | None:
        with self._db.connection() as conn:
            row = conn.execute(
                f"SELECT {_COLUMNS} FROM projects WHERE id = ?",  # noqa: S608
                (project_id,),
            ).fetchone()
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
            last_opened_at=None,
            **payload.model_dump(),
        )
        self._insert(record)
        return record

    def update(self, project_id: str, payload: ProjectUpdate) -> Project | None:
        changes = {
            column: value
            for column, value in payload.model_dump(exclude_unset=True).items()
            if value is not None
        }
        if not changes:
            return self.get(project_id)

        timestamp = _now()
        changes["updated_at"] = timestamp
        # Column names come from the Pydantic model, values stay bound parameters.
        assignments = ", ".join(f"{column} = ?" for column in changes)  # noqa: S608
        with self._db.transaction() as conn:
            cursor = conn.execute(
                f"UPDATE projects SET {assignments} WHERE id = ?",  # noqa: S608
                (*changes.values(), project_id),
            )
        return self.get(project_id) if cursor.rowcount > 0 else None

    def touch(self, project_id: str) -> Project | None:
        timestamp = _now()
        with self._db.transaction() as conn:
            cursor = conn.execute(
                "UPDATE projects SET last_opened_at = ? WHERE id = ?",
                (timestamp, project_id),
            )
        return self.get(project_id) if cursor.rowcount > 0 else None

    def duplicate(self, project_id: str) -> Project | None:
        source = self.get(project_id)
        if source is None:
            return None
        timestamp = _now()
        copy = Project(
            id=uuid.uuid4().hex,
            name=copy_name(source.name),
            description=source.description,
            main_subject=source.main_subject,
            presentation_language=source.presentation_language,
            interface_language=source.interface_language,
            target_audience=source.target_audience,
            training_level=source.training_level,
            training_days=source.training_days,
            location=source.location,
            status="draft",
            schema_version=SCHEMA_VERSION,
            created_at=timestamp,
            updated_at=timestamp,
            last_opened_at=None,
        )
        self._insert(copy)
        return copy

    def delete(self, project_id: str) -> bool:
        with self._db.transaction() as conn:
            cursor = conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
        return cursor.rowcount > 0

    def _insert(self, record: Project) -> None:
        with self._db.transaction() as conn:
            conn.execute(
                "INSERT INTO projects (id, name, description, main_subject,"
                " presentation_language, interface_language, target_audience,"
                " training_level, training_days, location, status, schema_version,"
                " created_at, updated_at, last_opened_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    record.id,
                    record.name,
                    record.description,
                    record.main_subject,
                    record.presentation_language,
                    record.interface_language,
                    record.target_audience,
                    record.training_level,
                    record.training_days,
                    record.location,
                    record.status,
                    record.schema_version,
                    record.created_at.isoformat(timespec="microseconds"),
                    record.updated_at.isoformat(timespec="microseconds"),
                    record.last_opened_at.isoformat(timespec="microseconds")
                    if record.last_opened_at
                    else None,
                ),
            )
