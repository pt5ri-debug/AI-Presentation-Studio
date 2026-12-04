"""Local application-token authentication.

The desktop shell reads the token file and forwards it to the renderer, so only
the bundled UI can call the local API. The token never leaves the machine.
"""

from __future__ import annotations

import hmac
import os
import secrets
from pathlib import Path

TOKEN_HEADER = "x-app-token"  # noqa: S105 - header name, not a secret
TOKEN_BYTES = 32
REDACTED_ALL = "***"


def ensure_app_token(path: Path) -> str:
    """Read the existing token or create one with owner-only permissions."""
    if path.exists():
        existing = path.read_text(encoding="utf-8").strip()
        if existing:
            return existing

    path.parent.mkdir(parents=True, exist_ok=True)
    token = secrets.token_urlsafe(TOKEN_BYTES)
    path.write_text(token, encoding="utf-8")
    if os.name != "nt":
        path.chmod(0o600)
    return token


def tokens_match(expected: str, provided: str | None) -> bool:
    """Constant-time token comparison that never accepts empty values."""
    if not expected or not provided:
        return False
    return hmac.compare_digest(expected, provided)


def mask_token(token: str) -> str:
    """Return a log-safe representation of a token."""
    if len(token) <= 4:
        return REDACTED_ALL
    return f"{REDACTED_ALL}{token[-4:]}"
