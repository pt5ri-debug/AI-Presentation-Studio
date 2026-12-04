from __future__ import annotations

from pathlib import Path

import pytest
from app.core.config import Settings
from pydantic import ValidationError


def test_defaults_are_local_and_safe() -> None:
    settings = Settings()
    assert settings.environment == "development"
    assert settings.host == "127.0.0.1"
    assert settings.cors_origins == []
    assert settings.database_path.name == "studio.db"


def test_environment_overrides(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("APS_ENVIRONMENT", "test")
    monkeypatch.setenv("APS_PORT", "9001")
    monkeypatch.setenv("APS_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("APS_CORS_ORIGINS", '["http://localhost:5173"]')

    settings = Settings()
    assert settings.environment == "test"
    assert settings.port == 9001
    assert settings.resolved_data_dir == tmp_path
    assert settings.cors_origins == ["http://localhost:5173"]


def test_derived_paths_follow_data_dir(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path)
    assert settings.database_path == tmp_path / "studio.db"
    assert settings.token_path == tmp_path / "app_token"
    assert settings.log_dir == tmp_path / "logs"


def test_invalid_port_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(port=80)


def test_production_flag(tmp_path: Path) -> None:
    assert Settings(environment="production", data_dir=tmp_path).is_production
    assert not Settings(environment="test", data_dir=tmp_path).is_production
