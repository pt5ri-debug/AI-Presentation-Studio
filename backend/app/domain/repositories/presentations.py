"""SQLite persistence for the visual and PowerPoint engine.

Slides and their composed elements are written together inside one transaction so
a crash can never leave a slide without its elements. Versions store a full
snapshot of slides and elements; restoring one replaces the deck atomically.
"""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from typing import Any

from app.core.errors import NotFoundError
from app.db.engine import Database
from app.domain.schemas.presentation import (
    Asset,
    ExportRecord,
    JobRecord,
    Presentation,
    PresentationSettings,
    PresentationSummary,
    Slide,
    SlideBody,
    SlideElement,
    Theme,
    ThemeTokens,
    VersionRecord,
)

PRESENTATION_COLUMNS = (
    "id, project_id, plan_id, package_id, title, description, language, direction, theme_id,"
    " theme_key, status, scope, scope_id, include_notes, target_slide_count, slide_width_in,"
    " slide_height_in, settings, plan, slide_count, current_version, archived_at, created_at,"
    " updated_at"
)

SLIDE_COLUMNS = (
    "id, presentation_id, position, layout, title, subtitle, body, notes, language, direction,"
    " source_kind, source_id, created_at, updated_at"
)

ELEMENT_COLUMNS = "id, slide_id, kind, x, y, w, h, z_index, payload, created_at, updated_at"

THEME_COLUMNS = "id, project_id, key, name, description, tokens, builtin, created_at, updated_at"

ASSET_COLUMNS = (
    "id, presentation_id, project_id, filename, stored_name, mime_type, byte_size, width_px,"
    " height_px, source, attribution, license, verification, topic_id, created_at, updated_at"
)

EXPORT_COLUMNS = (
    "id, presentation_id, kind, filename, stored_name, byte_size, status, error, slide_count,"
    " created_at, completed_at"
)

JOB_COLUMNS = (
    "id, presentation_id, kind, status, progress, message, created_at, updated_at, completed_at"
)


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="microseconds")


def _new_id() -> str:
    return uuid.uuid4().hex


def _dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def _loads(value: Any, fallback: Any) -> Any:
    if isinstance(value, dict | list):
        return value
    if not value:
        return fallback
    try:
        return json.loads(value)
    except (TypeError, json.JSONDecodeError):
        return fallback


class PresentationRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    # ----------------------------------------------------------------- themes
    def list_themes(self, project_id: str | None = None) -> list[Theme]:
        with self.db.connection() as conn:
            rows = conn.execute(
                f"SELECT {THEME_COLUMNS} FROM presentation_themes"  # noqa: S608
                " WHERE project_id IS NULL OR project_id = ? ORDER BY builtin DESC, name",
                (project_id,),
            ).fetchall()
        return [_theme_from_row(row) for row in rows]

    def get_theme(self, theme_id: str) -> Theme:
        with self.db.connection() as conn:
            row = conn.execute(
                f"SELECT {THEME_COLUMNS} FROM presentation_themes WHERE id = ?",  # noqa: S608
                (theme_id,),
            ).fetchone()
        if row is None:
            raise NotFoundError("Presentation theme not found.")
        return _theme_from_row(row)

    def find_theme(self, project_id: str, key: str) -> Theme | None:
        with self.db.connection() as conn:
            row = conn.execute(
                f"SELECT {THEME_COLUMNS} FROM presentation_themes"  # noqa: S608
                " WHERE key = ? AND (project_id = ? OR project_id IS NULL)"
                " ORDER BY project_id IS NULL LIMIT 1",
                (key, project_id),
            ).fetchone()
        return _theme_from_row(row) if row is not None else None

    def create_theme(
        self, *, project_id: str | None, key: str, name: str, description: str, tokens: ThemeTokens
    ) -> Theme:
        theme_id = _new_id()
        timestamp = _now()
        with self.db.transaction() as conn:
            conn.execute(
                f"INSERT INTO presentation_themes ({THEME_COLUMNS})"  # noqa: S608
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    theme_id,
                    project_id,
                    key,
                    name,
                    description,
                    _dumps(tokens.model_dump(mode="json")),
                    0,
                    timestamp,
                    timestamp,
                ),
            )
        return self.get_theme(theme_id)

    def update_theme(self, theme_id: str, fields: dict[str, Any]) -> Theme:
        theme = self.get_theme(theme_id)
        if theme.builtin:
            raise NotFoundError("Built-in themes cannot be edited; duplicate one instead.")
        updates: dict[str, Any] = {}
        for key in ("name", "description"):
            if fields.get(key) is not None:
                updates[key] = fields[key]
        if fields.get("tokens") is not None:
            updates["tokens"] = _dumps(fields["tokens"].model_dump(mode="json"))
        if not updates:
            return theme
        updates["updated_at"] = _now()
        assignments = ", ".join(f"{key} = ?" for key in updates)
        with self.db.transaction() as conn:
            conn.execute(
                f"UPDATE presentation_themes SET {assignments} WHERE id = ?",  # noqa: S608
                (*updates.values(), theme_id),
            )
        return self.get_theme(theme_id)

    def delete_theme(self, theme_id: str) -> None:
        theme = self.get_theme(theme_id)
        if theme.builtin:
            raise NotFoundError("Built-in themes cannot be deleted.")
        with self.db.transaction() as conn:
            conn.execute("DELETE FROM presentation_themes WHERE id = ?", (theme_id,))

    # ----------------------------------------------------------- presentations
    def create_presentation(self, data: dict[str, Any]) -> Presentation:
        presentation_id = _new_id()
        timestamp = _now()
        with self.db.transaction() as conn:
            conn.execute(
                "INSERT INTO presentations (id, project_id, plan_id, package_id, title,"
                " description, language, direction, theme_id, theme_key, status, scope, scope_id,"
                " include_notes, target_slide_count, slide_width_in, slide_height_in, settings,"
                " plan, slide_count, current_version, archived_at, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    presentation_id,
                    data["project_id"],
                    data["plan_id"],
                    data.get("package_id"),
                    data["title"],
                    data.get("description", ""),
                    data["language"],
                    data["direction"],
                    data.get("theme_id"),
                    data["theme_key"],
                    data.get("status", "draft"),
                    data.get("scope", "program"),
                    data.get("scope_id"),
                    1 if data.get("include_notes", True) else 0,
                    data.get("target_slide_count"),
                    data.get("slide_width_in", 13.333),
                    data.get("slide_height_in", 7.5),
                    _dumps(data.get("settings", {})),
                    _dumps(data.get("plan", {})),
                    0,
                    0,
                    None,
                    timestamp,
                    timestamp,
                ),
            )
        return self.get_presentation(presentation_id)

    def get_presentation(self, presentation_id: str) -> Presentation:
        with self.db.connection() as conn:
            row = conn.execute(
                f"SELECT {PRESENTATION_COLUMNS} FROM presentations WHERE id = ?",  # noqa: S608
                (presentation_id,),
            ).fetchone()
        if row is None:
            raise NotFoundError("Presentation not found.")
        return _presentation_from_row(row)

    def list_presentations(
        self, project_id: str, *, include_archived: bool = False
    ) -> list[PresentationSummary]:
        query = f"SELECT {PRESENTATION_COLUMNS} FROM presentations WHERE project_id = ?"  # noqa: S608
        if not include_archived:
            query += " AND archived_at IS NULL"
        query += " ORDER BY updated_at DESC"
        with self.db.connection() as conn:
            rows = conn.execute(query, (project_id,)).fetchall()
        return [_summary_from_row(row) for row in rows]

    def update_presentation(self, presentation_id: str, fields: dict[str, Any]) -> Presentation:
        presentation = self.get_presentation(presentation_id)
        updates: dict[str, Any] = {}
        for key in (
            "title",
            "description",
            "language",
            "direction",
            "theme_id",
            "theme_key",
            "status",
            "scope",
            "scope_id",
            "target_slide_count",
        ):
            if key in fields and fields[key] is not None:
                updates[key] = fields[key]
        if "include_notes" in fields and fields["include_notes"] is not None:
            updates["include_notes"] = 1 if fields["include_notes"] else 0
        if "settings" in fields and fields["settings"] is not None:
            updates["settings"] = _dumps(fields["settings"])
        if "plan" in fields and fields["plan"] is not None:
            updates["plan"] = _dumps(fields["plan"])
        if "slide_count" in fields and fields["slide_count"] is not None:
            updates["slide_count"] = fields["slide_count"]
        if "current_version" in fields and fields["current_version"] is not None:
            updates["current_version"] = fields["current_version"]
        if "archived_at" in fields:
            updates["archived_at"] = fields["archived_at"]
        if not updates:
            return presentation
        updates["updated_at"] = _now()
        assignments = ", ".join(f"{key} = ?" for key in updates)
        with self.db.transaction() as conn:
            conn.execute(
                f"UPDATE presentations SET {assignments} WHERE id = ?",  # noqa: S608
                (*updates.values(), presentation_id),
            )
        return self.get_presentation(presentation_id)

    def delete_presentation(self, presentation_id: str) -> None:
        self.get_presentation(presentation_id)
        with self.db.transaction() as conn:
            conn.execute("DELETE FROM presentations WHERE id = ?", (presentation_id,))

    def plan_json(self, presentation_id: str) -> dict[str, Any]:
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT plan FROM presentations WHERE id = ?", (presentation_id,)
            ).fetchone()
        if row is None:
            raise NotFoundError("Presentation not found.")
        return _loads(row["plan"], {})

    def settings(self, presentation_id: str) -> PresentationSettings:
        return self.get_presentation(presentation_id).settings

    # ------------------------------------------------------------------ slides
    def list_slides(self, presentation_id: str) -> list[Slide]:
        with self.db.connection() as conn:
            rows = conn.execute(
                f"SELECT {SLIDE_COLUMNS} FROM slides WHERE presentation_id = ? ORDER BY position",  # noqa: S608
                (presentation_id,),
            ).fetchall()
            elements = conn.execute(
                f"SELECT {ELEMENT_COLUMNS} FROM slide_elements WHERE slide_id IN"  # noqa: S608
                " (SELECT id FROM slides WHERE presentation_id = ?) ORDER BY z_index",
                (presentation_id,),
            ).fetchall()
        by_slide: dict[str, list[SlideElement]] = {}
        for row in elements:
            by_slide.setdefault(row["slide_id"], []).append(_element_from_row(row))
        return [_slide_from_row(row, by_slide.get(row["id"], [])) for row in rows]

    def get_slide(self, slide_id: str) -> Slide:
        with self.db.connection() as conn:
            row = conn.execute(
                f"SELECT {SLIDE_COLUMNS} FROM slides WHERE id = ?",  # noqa: S608
                (slide_id,),
            ).fetchone()
            if row is None:
                raise NotFoundError("Slide not found.")
            elements = conn.execute(
                f"SELECT {ELEMENT_COLUMNS} FROM slide_elements WHERE slide_id = ? ORDER BY z_index",  # noqa: S608
                (slide_id,),
            ).fetchall()
        return _slide_from_row(row, [_element_from_row(item) for item in elements])

    def replace_slides(
        self,
        presentation_id: str,
        slides: list[dict[str, Any]],
        *,
        sources: list[dict[str, Any]] | None = None,
    ) -> list[Slide]:
        """Replace every slide atomically; ``slides`` includes composed elements."""
        timestamp = _now()
        with self.db.transaction() as conn:
            conn.execute("DELETE FROM slides WHERE presentation_id = ?", (presentation_id,))
            for position, slide in enumerate(slides):
                slide_id = _new_id()
                conn.execute(
                    "INSERT INTO slides (id, presentation_id, position, layout, title, subtitle,"
                    " body, notes, language, direction, source_kind, source_id, created_at,"
                    " updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        slide_id,
                        presentation_id,
                        position,
                        slide["layout"],
                        slide.get("title", ""),
                        slide.get("subtitle", ""),
                        _dumps(slide.get("body", {})),
                        slide.get("notes", ""),
                        slide.get("language", "en"),
                        slide.get("direction", "ltr"),
                        slide.get("source_kind", "manual"),
                        slide.get("source_id"),
                        timestamp,
                        timestamp,
                    ),
                )
                for element in slide.get("elements", []):
                    conn.execute(
                        "INSERT INTO slide_elements (id, slide_id, kind, x, y, w, h,"
                        " z_index, payload, created_at, updated_at)"
                        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (
                            _new_id(),
                            slide_id,
                            element["kind"],
                            element["x"],
                            element["y"],
                            element["w"],
                            element["h"],
                            element.get("z_index", 0),
                            _dumps(element.get("payload", {})),
                            timestamp,
                            timestamp,
                        ),
                    )
                if slide.get("source_id"):
                    conn.execute(
                        "INSERT INTO slide_sources (id, slide_id, source_type, source_id, label,"
                        " created_at) VALUES (?, ?, ?, ?, ?, ?)",
                        (
                            _new_id(),
                            slide_id,
                            slide.get("source_kind", "manual"),
                            slide["source_id"],
                            slide.get("title", "")[:200],
                            timestamp,
                        ),
                    )
            conn.execute(
                "UPDATE presentations SET slide_count = ?, status = ?, updated_at = ? WHERE id = ?",
                (len(slides), "generated", timestamp, presentation_id),
            )
        return self.list_slides(presentation_id)

    def deck_snapshot(self, presentation_id: str) -> dict[str, Any]:
        slides = self.list_slides(presentation_id)
        return {
            "slides": [
                {
                    "id": slide.id,
                    "position": slide.position,
                    "layout": slide.layout,
                    "title": slide.title,
                    "subtitle": slide.subtitle,
                    "body": slide.body.model_dump(mode="json"),
                    "notes": slide.notes,
                    "language": slide.language,
                    "direction": slide.direction,
                    "source_kind": slide.source_kind,
                    "source_id": slide.source_id,
                    "elements": [
                        {
                            "id": element.id,
                            "kind": element.kind,
                            "x": element.x,
                            "y": element.y,
                            "w": element.w,
                            "h": element.h,
                            "z_index": element.z_index,
                            "payload": element.payload,
                        }
                        for element in slide.elements
                    ],
                }
                for slide in slides
            ]
        }

    def restore_deck_snapshot(self, presentation_id: str, snapshot: dict[str, Any]) -> None:
        slides = snapshot.get("slides", [])
        timestamp = _now()
        with self.db.transaction() as conn:
            conn.execute("DELETE FROM slides WHERE presentation_id = ?", (presentation_id,))
            for position, slide in enumerate(slides):
                slide_id = slide.get("id") or _new_id()
                conn.execute(
                    "INSERT INTO slides (id, presentation_id, position, layout, title, subtitle,"
                    " body, notes, language, direction, source_kind, source_id, created_at,"
                    " updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        slide_id,
                        presentation_id,
                        position,
                        slide["layout"],
                        slide.get("title", ""),
                        slide.get("subtitle", ""),
                        _dumps(slide.get("body", {})),
                        slide.get("notes", ""),
                        slide.get("language", "en"),
                        slide.get("direction", "ltr"),
                        slide.get("source_kind", "manual"),
                        slide.get("source_id"),
                        timestamp,
                        timestamp,
                    ),
                )
                for element in slide.get("elements", []):
                    conn.execute(
                        "INSERT INTO slide_elements (id, slide_id, kind, x, y, w, h,"
                        " z_index, payload, created_at, updated_at)"
                        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (
                            element.get("id") or _new_id(),
                            slide_id,
                            element["kind"],
                            element["x"],
                            element["y"],
                            element["w"],
                            element["h"],
                            element.get("z_index", 0),
                            _dumps(element.get("payload", {})),
                            timestamp,
                            timestamp,
                        ),
                    )
            conn.execute(
                "UPDATE presentations SET slide_count = ?, status = 'edited', updated_at = ?"
                " WHERE id = ?",
                (len(slides), timestamp, presentation_id),
            )

    def restore_slide_snapshot(self, slide_id: str, snapshot: dict[str, Any]) -> None:
        timestamp = _now()
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE slides SET layout = ?, title = ?, subtitle = ?, body = ?, notes = ?,"
                " language = ?, direction = ?, source_kind = ?, source_id = ?, updated_at = ?"
                " WHERE id = ?",
                (
                    snapshot["layout"],
                    snapshot.get("title", ""),
                    snapshot.get("subtitle", ""),
                    _dumps(snapshot.get("body", {})),
                    snapshot.get("notes", ""),
                    snapshot.get("language", "en"),
                    snapshot.get("direction", "ltr"),
                    snapshot.get("source_kind", "manual"),
                    snapshot.get("source_id"),
                    timestamp,
                    slide_id,
                ),
            )
            conn.execute("DELETE FROM slide_elements WHERE slide_id = ?", (slide_id,))
            for element in snapshot.get("elements", []):
                conn.execute(
                    "INSERT INTO slide_elements (id, slide_id, kind, x, y, w, h, z_index,"
                    " payload, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        element.get("id") or _new_id(),
                        slide_id,
                        element["kind"],
                        element["x"],
                        element["y"],
                        element["w"],
                        element["h"],
                        element.get("z_index", 0),
                        _dumps(element.get("payload", {})),
                        timestamp,
                        timestamp,
                    ),
                )

    def create_slide(self, presentation_id: str, position: int, data: dict[str, Any]) -> Slide:
        slide_id = _new_id()
        timestamp = _now()
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE slides SET position = position + 1"
                " WHERE presentation_id = ? AND position >= ?",
                (presentation_id, position),
            )
            conn.execute(
                "INSERT INTO slides (id, presentation_id, position, layout, title, subtitle, body,"
                " notes, language, direction, source_kind, source_id, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    slide_id,
                    presentation_id,
                    position,
                    data["layout"],
                    data.get("title", ""),
                    data.get("subtitle", ""),
                    _dumps(data.get("body", {})),
                    data.get("notes", ""),
                    data.get("language", "en"),
                    data.get("direction", "ltr"),
                    "manual",
                    None,
                    timestamp,
                    timestamp,
                ),
            )
            conn.execute(
                "UPDATE presentations SET slide_count = slide_count + 1,"
                " updated_at = ? WHERE id = ?",
                (timestamp, presentation_id),
            )
        return self.get_slide(slide_id)

    def update_slide(self, slide_id: str, fields: dict[str, Any]) -> Slide:
        slide = self.get_slide(slide_id)
        updates: dict[str, Any] = {}
        for key in ("layout", "title", "subtitle", "notes", "language", "direction"):
            if key in fields and fields[key] is not None:
                updates[key] = fields[key]
        if "body" in fields and fields["body"] is not None:
            updates["body"] = _dumps(fields["body"])
        if not updates:
            return slide
        updates["updated_at"] = _now()
        assignments = ", ".join(f"{key} = ?" for key in updates)
        with self.db.transaction() as conn:
            conn.execute(
                f"UPDATE slides SET {assignments} WHERE id = ?",  # noqa: S608
                (*updates.values(), slide_id),
            )
            conn.execute(
                "UPDATE presentations SET status = 'edited', updated_at = ? WHERE id = ?",
                (updates["updated_at"], slide.presentation_id),
            )
        return self.get_slide(slide_id)

    def delete_slide(self, slide_id: str) -> None:
        slide = self.get_slide(slide_id)
        with self.db.transaction() as conn:
            conn.execute("DELETE FROM slides WHERE id = ?", (slide_id,))
            conn.execute(
                "UPDATE slides SET position = position - 1"
                " WHERE presentation_id = ? AND position > ?",
                (slide.presentation_id, slide.position),
            )
            conn.execute(
                "UPDATE presentations SET slide_count = MAX(slide_count - 1, 0), status = 'edited',"
                " updated_at = ? WHERE id = ?",
                (_now(), slide.presentation_id),
            )

    def duplicate_slide(self, slide_id: str) -> Slide:
        slide = self.get_slide(slide_id)
        new_id = _new_id()
        timestamp = _now()
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE slides SET position = position + 1"
                " WHERE presentation_id = ? AND position > ?",
                (slide.presentation_id, slide.position),
            )
            conn.execute(
                "INSERT INTO slides (id, presentation_id, position, layout, title, subtitle, body,"
                " notes, language, direction, source_kind, source_id, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    new_id,
                    slide.presentation_id,
                    slide.position + 1,
                    slide.layout,
                    slide.title,
                    slide.subtitle,
                    _dumps(slide.body.model_dump(mode="json")),
                    slide.notes,
                    slide.language,
                    slide.direction,
                    slide.source_kind,
                    slide.source_id,
                    timestamp,
                    timestamp,
                ),
            )
            for element in slide.elements:
                conn.execute(
                    "INSERT INTO slide_elements (id, slide_id, kind, x, y, w, h, z_index, payload,"
                    " created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        _new_id(),
                        new_id,
                        element.kind,
                        element.x,
                        element.y,
                        element.w,
                        element.h,
                        element.z_index,
                        _dumps(element.payload),
                        timestamp,
                        timestamp,
                    ),
                )
            conn.execute(
                "UPDATE presentations SET slide_count = slide_count + 1, status = 'edited',"
                " updated_at = ? WHERE id = ?",
                (timestamp, slide.presentation_id),
            )
        return self.get_slide(new_id)

    def reorder_slides(self, presentation_id: str, slide_ids: list[str]) -> None:
        existing = {slide.id for slide in self.list_slides(presentation_id)}
        if set(slide_ids) != existing or len(slide_ids) != len(existing):
            raise NotFoundError("The reorder payload must contain every slide exactly once.")
        timestamp = _now()
        with self.db.transaction() as conn:
            for index, slide_id in enumerate(slide_ids):
                conn.execute("UPDATE slides SET position = ? WHERE id = ?", (index, slide_id))
            conn.execute(
                "UPDATE presentations SET status = 'edited', updated_at = ? WHERE id = ?",
                (timestamp, presentation_id),
            )

    def reorder_slide(self, slide_id: str, new_position: int) -> None:
        slide = self.get_slide(slide_id)
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE slides SET position = position + 1"
                " WHERE presentation_id = ? AND position >= ? AND id != ?",
                (slide.presentation_id, new_position, slide_id),
            )
            conn.execute("UPDATE slides SET position = ? WHERE id = ?", (new_position, slide_id))

    # ------------------------------------------------------------------ assets
    def create_asset(self, data: dict[str, Any]) -> Asset:
        asset_id = _new_id()
        timestamp = _now()
        with self.db.transaction() as conn:
            conn.execute(
                f"INSERT INTO presentation_assets ({ASSET_COLUMNS})"  # noqa: S608
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    asset_id,
                    data["presentation_id"],
                    data["project_id"],
                    data["filename"],
                    data["stored_name"],
                    data["mime_type"],
                    data["byte_size"],
                    data.get("width_px"),
                    data.get("height_px"),
                    data.get("source", "user_upload"),
                    data.get("attribution", ""),
                    data.get("license", ""),
                    data.get("verification", "unverified"),
                    data.get("topic_id"),
                    timestamp,
                    timestamp,
                ),
            )
        return self.get_asset(asset_id)

    def get_asset(self, asset_id: str) -> Asset:
        with self.db.connection() as conn:
            row = conn.execute(
                f"SELECT {ASSET_COLUMNS} FROM presentation_assets WHERE id = ?",  # noqa: S608
                (asset_id,),
            ).fetchone()
        if row is None:
            raise NotFoundError("Presentation asset not found.")
        return _asset_from_row(row)

    def list_assets(self, presentation_id: str) -> list[Asset]:
        with self.db.connection() as conn:
            rows = conn.execute(
                f"SELECT {ASSET_COLUMNS} FROM presentation_assets WHERE presentation_id = ?"  # noqa: S608
                " ORDER BY created_at DESC",
                (presentation_id,),
            ).fetchall()
        return [_asset_from_row(row) for row in rows]

    def update_asset(self, asset_id: str, fields: dict[str, Any]) -> Asset:
        self.get_asset(asset_id)
        updates = {key: value for key, value in fields.items() if value is not None}
        if not updates:
            return self.get_asset(asset_id)
        updates["updated_at"] = _now()
        assignments = ", ".join(f"{key} = ?" for key in updates)
        with self.db.transaction() as conn:
            conn.execute(
                f"UPDATE presentation_assets SET {assignments} WHERE id = ?",  # noqa: S608
                (*updates.values(), asset_id),
            )
        return self.get_asset(asset_id)

    def delete_asset(self, asset_id: str) -> None:
        self.get_asset(asset_id)
        with self.db.transaction() as conn:
            conn.execute("DELETE FROM presentation_assets WHERE id = ?", (asset_id,))

    # ---------------------------------------------------------------- versions
    def next_version(self, presentation_id: str) -> int:
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT MAX(version) AS version FROM presentation_versions"
                " WHERE presentation_id = ?",
                (presentation_id,),
            ).fetchone()
        return int(row["version"] or 0) + 1

    def create_version(
        self, presentation_id: str, description: str, snapshot: dict[str, Any]
    ) -> VersionRecord:
        version = self.next_version(presentation_id)
        version_id = _new_id()
        timestamp = _now()
        with self.db.transaction() as conn:
            conn.execute(
                "INSERT INTO presentation_versions (id, presentation_id, version, description,"
                " snapshot, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (version_id, presentation_id, version, description, _dumps(snapshot), timestamp),
            )
            conn.execute(
                "UPDATE presentations SET current_version = ?, updated_at = ? WHERE id = ?",
                (version, timestamp, presentation_id),
            )
        return VersionRecord(
            id=version_id,
            presentation_id=presentation_id,
            version=version,
            description=description,
            slide_count=len(snapshot.get("slides", [])),
            created_at=datetime.fromisoformat(timestamp),
        )

    def list_versions(self, presentation_id: str) -> list[VersionRecord]:
        with self.db.connection() as conn:
            rows = conn.execute(
                "SELECT id, presentation_id, version, description, snapshot, created_at"
                " FROM presentation_versions WHERE presentation_id = ? ORDER BY version DESC",
                (presentation_id,),
            ).fetchall()
        return [
            VersionRecord(
                id=row["id"],
                presentation_id=row["presentation_id"],
                version=row["version"],
                description=row["description"],
                slide_count=len(_loads(row["snapshot"], {}).get("slides", [])),
                created_at=datetime.fromisoformat(row["created_at"]),
            )
            for row in rows
        ]

    def version_snapshot(self, presentation_id: str, version: int) -> dict[str, Any]:
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT snapshot FROM presentation_versions"
                " WHERE presentation_id = ? AND version = ?",
                (presentation_id, version),
            ).fetchone()
        if row is None:
            raise NotFoundError("Presentation version not found.")
        return _loads(row["snapshot"], {})

    # ----------------------------------------------------------------- exports
    def create_export(self, data: dict[str, Any]) -> ExportRecord:
        export_id = _new_id()
        timestamp = _now()
        with self.db.transaction() as conn:
            conn.execute(
                f"INSERT INTO presentation_exports ({EXPORT_COLUMNS})"  # noqa: S608
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    export_id,
                    data["presentation_id"],
                    data["kind"],
                    data["filename"],
                    data["stored_name"],
                    data.get("byte_size", 0),
                    data.get("status", "completed"),
                    data.get("error", ""),
                    data.get("slide_count", 0),
                    timestamp,
                    timestamp if data.get("status", "completed") == "completed" else None,
                ),
            )
        return self.get_export(export_id)

    def get_export(self, export_id: str) -> ExportRecord:
        with self.db.connection() as conn:
            row = conn.execute(
                f"SELECT {EXPORT_COLUMNS} FROM presentation_exports WHERE id = ?",  # noqa: S608
                (export_id,),
            ).fetchone()
        if row is None:
            raise NotFoundError("Presentation export not found.")
        return _export_from_row(row)

    def list_exports(self, presentation_id: str) -> list[ExportRecord]:
        with self.db.connection() as conn:
            rows = conn.execute(
                f"SELECT {EXPORT_COLUMNS} FROM presentation_exports WHERE presentation_id = ?"  # noqa: S608
                " ORDER BY created_at DESC",
                (presentation_id,),
            ).fetchall()
        return [_export_from_row(row) for row in rows]

    # -------------------------------------------------------------------- jobs
    def create_job(self, presentation_id: str, kind: str) -> JobRecord:
        job_id = _new_id()
        timestamp = _now()
        with self.db.transaction() as conn:
            conn.execute(
                f"INSERT INTO presentation_jobs ({JOB_COLUMNS})"  # noqa: S608
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (job_id, presentation_id, kind, "running", 5, "", timestamp, timestamp, None),
            )
        return self.get_job(job_id)

    def update_job(
        self, job_id: str, *, status: str, progress: int, message: str = ""
    ) -> JobRecord:
        timestamp = _now()
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE presentation_jobs SET status = ?, progress = ?, message = ?,"
                " updated_at = ?, completed_at = ? WHERE id = ?",
                (
                    status,
                    progress,
                    message,
                    timestamp,
                    timestamp if status in {"completed", "failed", "cancelled"} else None,
                    job_id,
                ),
            )
        return self.get_job(job_id)

    def get_job(self, job_id: str) -> JobRecord:
        with self.db.connection() as conn:
            row = conn.execute(
                f"SELECT {JOB_COLUMNS} FROM presentation_jobs WHERE id = ?",  # noqa: S608
                (job_id,),
            ).fetchone()
        if row is None:
            raise NotFoundError("Presentation job not found.")
        return _job_from_row(row)

    def list_jobs(self, presentation_id: str) -> list[JobRecord]:
        with self.db.connection() as conn:
            rows = conn.execute(
                f"SELECT {JOB_COLUMNS} FROM presentation_jobs WHERE presentation_id = ?"  # noqa: S608
                " ORDER BY created_at DESC LIMIT 20",
                (presentation_id,),
            ).fetchall()
        return [_job_from_row(row) for row in rows]

    # ------------------------------------------------------------- file names
    def asset_path(self, presentation_id: str, asset_id: str) -> str:
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT stored_name FROM presentation_assets WHERE id = ? AND presentation_id = ?",
                (asset_id, presentation_id),
            ).fetchone()
        if row is None:
            raise NotFoundError("Presentation asset not found.")
        return row["stored_name"]


def _presentation_from_row(row: Any) -> Presentation:
    data = dict(row)
    data["include_notes"] = bool(data["include_notes"])
    data["settings"] = PresentationSettings.model_validate(_loads(data.get("settings"), {}))
    data.pop("plan", None)
    data.pop("theme_id", None)
    return Presentation.model_validate(data)


def _summary_from_row(row: Any) -> PresentationSummary:
    data = dict(row)
    return PresentationSummary(
        id=data["id"],
        project_id=data["project_id"],
        plan_id=data["plan_id"],
        package_id=data["package_id"],
        title=data["title"],
        language=data["language"],
        direction=data["direction"],
        theme_key=data["theme_key"],
        status=data["status"],
        scope=data["scope"],
        slide_count=data["slide_count"],
        target_slide_count=data["target_slide_count"],
        current_version=data["current_version"],
        updated_at=datetime.fromisoformat(data["updated_at"]),
    )


def _slide_from_row(row: Any, elements: list[SlideElement]) -> Slide:
    data = dict(row)
    data["body"] = SlideBody.model_validate(_loads(data.get("body"), {}))
    data["elements"] = elements
    return Slide.model_validate(data)


def _element_from_row(row: Any) -> SlideElement:
    data = dict(row)
    data["payload"] = _loads(data.get("payload"), {})
    return SlideElement(
        id=data["id"],
        kind=data["kind"],
        x=data["x"],
        y=data["y"],
        w=data["w"],
        h=data["h"],
        z_index=data["z_index"],
        payload=data["payload"],
    )


def _theme_from_row(row: Any) -> Theme:
    data = dict(row)
    data["tokens"] = ThemeTokens.model_validate(_loads(data.get("tokens"), {}))
    data["builtin"] = bool(data["builtin"])
    return Theme.model_validate(data)


def _asset_from_row(row: Any) -> Asset:
    data = dict(row)
    data.pop("stored_name", None)
    data.pop("updated_at", None)
    data["url"] = f"/api/v1/presentations/assets/{data['id']}/content"
    return Asset.model_validate(data)


def _export_from_row(row: Any) -> ExportRecord:
    data = dict(row)
    data.pop("stored_name", None)
    data["url"] = f"/api/v1/presentations/exports/{data['id']}/download"
    return ExportRecord.model_validate(data)


def _job_from_row(row: Any) -> JobRecord:
    return JobRecord.model_validate(dict(row))
