"""Typed runtime configuration for the local backend."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from app.core.paths import default_data_dir
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

Environment = Literal["development", "test", "production"]
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR"]


class Settings(BaseSettings):
    """Environment driven settings, all prefixed with ``APS_``."""

    model_config = SettingsConfigDict(
        env_prefix="APS_", env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    environment: Environment = "development"
    host: str = "127.0.0.1"
    port: int = Field(default=8756, ge=1024, le=65535)
    data_dir: Path | None = None
    log_level: LogLevel = "INFO"
    log_to_file: bool = True
    log_max_bytes: int = Field(default=5_000_000, ge=1024)
    log_backup_count: int = Field(default=3, ge=1)
    cors_origins: list[str] = Field(default_factory=list)
    request_timeout_seconds: float = Field(default=120.0, gt=0)
    # Set by the desktop shell so the backend can exit if the shell dies.
    parent_pid: int | None = Field(default=None, ge=1)
    # "keyring" uses the OS credential store; "memory" exists for tests only.
    ai_secret_backend: Literal["keyring", "memory"] = "keyring"  # noqa: S105 - backend name
    ai_retry_base_delay: float = Field(default=0.5, ge=0)
    ai_max_concurrency: int = Field(default=1, ge=1, le=4)

    @property
    def resolved_data_dir(self) -> Path:
        return Path(self.data_dir).expanduser() if self.data_dir else default_data_dir()

    @property
    def database_path(self) -> Path:
        return self.resolved_data_dir / "studio.db"

    @property
    def token_path(self) -> Path:
        return self.resolved_data_dir / "app_token"

    @property
    def log_dir(self) -> Path:
        return self.resolved_data_dir / "logs"

    @property
    def is_production(self) -> bool:
        return self.environment == "production"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
