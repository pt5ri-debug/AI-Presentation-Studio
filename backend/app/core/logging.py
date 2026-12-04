"""Structured logging with secret redaction."""

from __future__ import annotations

import json
import logging
import logging.handlers
import sys
from datetime import UTC, datetime
from typing import Any

from app.core.config import Settings
from app.core.paths import ensure_private_dir

REDACTED = "[redacted]"

SENSITIVE_KEYS = frozenset(
    {
        "token",
        "app_token",
        "api_key",
        "apikey",
        "secret",
        "password",
        "authorization",
        "access_token",
        "refresh_token",
        "cookie",
    }
)

STRUCTURED_FIELDS = (
    "event",
    "request_id",
    "method",
    "path",
    "status_code",
    "duration_ms",
    "provider",
    "project_id",
)


def redact(value: Any, *, key: str | None = None) -> Any:
    """Return a copy of ``value`` with credentials masked at any depth."""
    if key is not None and key.lower() in SENSITIVE_KEYS:
        return REDACTED
    if isinstance(value, dict):
        return {k: redact(v, key=str(k)) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [redact(item) for item in value]
    return value


class JsonFormatter(logging.Formatter):
    """Emit one JSON object per log record."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for field in STRUCTURED_FIELDS:
            value = getattr(record, field, None)
            if value is not None:
                payload[field] = value
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(redact(payload), ensure_ascii=False, default=str)


def configure_logging(settings: Settings, *, to_file: bool | None = None) -> logging.Logger:
    """Configure root logging. Safe to call repeatedly (handlers are replaced)."""
    root = logging.getLogger()
    for handler in list(root.handlers):
        root.removeHandler(handler)
        handler.close()

    root.setLevel(settings.log_level)
    formatter = JsonFormatter()

    console = logging.StreamHandler(sys.stderr)
    console.setFormatter(formatter)
    root.addHandler(console)

    use_file = settings.log_to_file if to_file is None else to_file
    if use_file:
        ensure_private_dir(settings.log_dir)
        file_handler = logging.handlers.RotatingFileHandler(
            settings.log_dir / "backend.log",
            maxBytes=settings.log_max_bytes,
            backupCount=settings.log_backup_count,
            encoding="utf-8",
        )
        file_handler.setFormatter(formatter)
        root.addHandler(file_handler)

    # The request middleware emits access logs; uvicorn's duplicate is noise.
    logging.getLogger("uvicorn.access").disabled = True
    return logging.getLogger("aps")
