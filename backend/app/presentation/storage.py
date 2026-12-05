"""Managed file storage for presentations.

Every generated file and uploaded image lives under the application data
directory, never at a caller-supplied path. The renderer only ever sees an asset
or export id and fetches it through the authenticated API.
"""

from __future__ import annotations

import re
from pathlib import Path

from app.core.paths import ensure_private_dir

SAFE_NAME = re.compile(r"[^A-Za-z0-9._-]+")


def safe_filename(name: str, fallback: str = "file") -> str:
    cleaned = SAFE_NAME.sub("_", Path(name).name).strip("._")
    return cleaned[:120] or fallback


class PresentationStorage:
    def __init__(self, data_dir: Path) -> None:
        self.root = Path(data_dir) / "projects"

    def presentation_dir(self, project_id: str, presentation_id: str) -> Path:
        path = self.root / project_id / "presentations" / presentation_id
        return ensure_private_dir(path)

    def assets_dir(self, project_id: str, presentation_id: str) -> Path:
        return ensure_private_dir(self.presentation_dir(project_id, presentation_id) / "assets")

    def exports_dir(self, project_id: str, presentation_id: str) -> Path:
        return ensure_private_dir(self.presentation_dir(project_id, presentation_id) / "exports")

    def asset_file(self, project_id: str, presentation_id: str, stored_name: str) -> Path:
        return self.assets_dir(project_id, presentation_id) / safe_filename(stored_name)

    def export_file(self, project_id: str, presentation_id: str, stored_name: str) -> Path:
        return self.exports_dir(project_id, presentation_id) / safe_filename(stored_name)

    def quality_file(self, project_id: str, presentation_id: str, stored_name: str) -> Path:
        return self.exports_dir(project_id, presentation_id) / safe_filename(stored_name)

    def write_export(
        self, project_id: str, presentation_id: str, stored_name: str, payload: bytes
    ) -> Path:
        path = self.export_file(project_id, presentation_id, stored_name)
        path.write_bytes(payload)
        return path
