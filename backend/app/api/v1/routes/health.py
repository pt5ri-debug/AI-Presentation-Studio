"""Liveness, readiness and aggregate health endpoints (unauthenticated)."""

from __future__ import annotations

import time
from typing import Annotated, Literal

from app import __version__
from app.api.deps import get_database, get_settings
from app.core.config import Settings
from app.core.errors import AppError
from app.db.engine import Database
from fastapi import APIRouter, Depends
from pydantic import BaseModel

router = APIRouter(tags=["health"])

_started_at = time.monotonic()

DatabaseDep = Annotated[Database, Depends(get_database)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


class LivenessStatus(BaseModel):
    status: Literal["ok"] = "ok"


class ReadinessStatus(BaseModel):
    status: Literal["ready", "degraded"]
    database: bool
    migrations: list[str]


class HealthStatus(ReadinessStatus):
    version: str
    environment: str
    uptime_seconds: float


@router.get("/live", response_model=LivenessStatus)
def live() -> LivenessStatus:
    return LivenessStatus()


@router.get("/ready", response_model=ReadinessStatus)
def ready(db: DatabaseDep) -> ReadinessStatus:
    if not db.health():
        raise AppError("Local database is not ready.", code="not_ready", status_code=503)
    return ReadinessStatus(status="ready", database=True, migrations=db.schema_versions())


@router.get("", response_model=HealthStatus)
def health(request_settings: SettingsDep, db: DatabaseDep) -> HealthStatus:
    healthy = db.health()
    return HealthStatus(
        status="ready" if healthy else "degraded",
        database=healthy,
        migrations=db.schema_versions() if healthy else [],
        version=__version__,
        environment=request_settings.environment,
        uptime_seconds=round(time.monotonic() - _started_at, 3),
    )
