from __future__ import annotations

import os
from pathlib import Path

import pytest
from app.core.paths import APP_DIR_NAME, default_data_dir, ensure_private_dir


def test_windows_data_dir_uses_appdata(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APPDATA", r"C:\Users\trainer\AppData\Roaming")
    result = default_data_dir("win32")
    assert result == Path(r"C:\Users\trainer\AppData\Roaming") / APP_DIR_NAME


def test_windows_data_dir_falls_back_to_home(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("APPDATA", raising=False)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: Path("/home/trainer")))
    assert default_data_dir("win32") == Path("/home/trainer/AppData/Roaming") / APP_DIR_NAME


def test_macos_data_dir(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: Path("/Users/trainer")))
    assert (
        default_data_dir("darwin")
        == Path("/Users/trainer/Library/Application Support") / APP_DIR_NAME
    )


def test_linux_data_dir_honours_xdg(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("XDG_DATA_HOME", "/srv/data")
    assert default_data_dir("linux") == Path("/srv/data") / APP_DIR_NAME


def test_ensure_private_dir_restricts_permissions(tmp_path) -> None:
    target = ensure_private_dir(tmp_path / "nested" / "dir")
    assert target.is_dir()
    if os.name != "nt":
        assert target.stat().st_mode & 0o777 == 0o700
