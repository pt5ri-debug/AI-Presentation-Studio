"""Platform-aware application data directory resolution."""

from __future__ import annotations

import os
import sys
from pathlib import Path

APP_DIR_NAME = "AI Presentation Studio"


def default_data_dir(platform: str | None = None) -> Path:
    """Return the per-user writable data directory for the application."""
    system = platform or sys.platform
    if system.startswith("win"):
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
    elif system == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return Path(base) / APP_DIR_NAME


def ensure_private_dir(path: Path) -> Path:
    """Create a directory restricted to the current user (best effort on Windows)."""
    path.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        path.chmod(0o700)
    return path
