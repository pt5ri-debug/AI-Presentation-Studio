from __future__ import annotations

import os
from pathlib import Path

from app.core.security import ensure_app_token, mask_token, tokens_match


def test_creates_token_file_with_owner_only_permissions(tmp_path: Path) -> None:
    token_path = tmp_path / "nested" / "app_token"
    token = ensure_app_token(token_path)

    assert token_path.exists()
    assert token_path.read_text(encoding="utf-8") == token
    assert len(token) >= 32
    if os.name != "nt":
        assert token_path.stat().st_mode & 0o777 == 0o600


def test_reuses_existing_token(tmp_path: Path) -> None:
    token_path = tmp_path / "app_token"
    token_path.write_text("existing-token", encoding="utf-8")
    assert ensure_app_token(token_path) == "existing-token"


def test_regenerates_empty_token_file(tmp_path: Path) -> None:
    token_path = tmp_path / "app_token"
    token_path.write_text("   \n", encoding="utf-8")
    token = ensure_app_token(token_path)
    assert token.strip()
    assert token_path.read_text(encoding="utf-8") == token


def test_tokens_are_unique_per_installation(tmp_path: Path) -> None:
    first = ensure_app_token(tmp_path / "a" / "app_token")
    second = ensure_app_token(tmp_path / "b" / "app_token")
    assert first != second


def test_tokens_match_rejects_empty_values() -> None:
    assert tokens_match("abc", "abc")
    assert not tokens_match("abc", "abd")
    assert not tokens_match("abc", "")
    assert not tokens_match("abc", None)
    assert not tokens_match("", "")


def test_mask_token_keeps_last_four_characters() -> None:
    assert mask_token("0123456789abcdef") == "***cdef"
    assert mask_token("abc") == "***"
