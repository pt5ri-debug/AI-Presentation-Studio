"""Authenticated v1 API surface."""

from __future__ import annotations

from app.api.deps import require_app_token
from app.api.v1.routes import ai, content, meta, presentations, projects, quality, training_plans
from fastapi import APIRouter, Depends

api_router = APIRouter(dependencies=[Depends(require_app_token)])
api_router.include_router(meta.router)
api_router.include_router(projects.router)
api_router.include_router(training_plans.router)
api_router.include_router(ai.router)
api_router.include_router(content.router)
api_router.include_router(presentations.router)
api_router.include_router(quality.router)
