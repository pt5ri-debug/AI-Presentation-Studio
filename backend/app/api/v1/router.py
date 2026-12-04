"""Authenticated v1 API surface."""

from __future__ import annotations

from app.api.deps import require_app_token
from app.api.v1.routes import meta, projects
from fastapi import APIRouter, Depends

api_router = APIRouter(dependencies=[Depends(require_app_token)])
api_router.include_router(meta.router)
api_router.include_router(projects.router)
