"""FastAPI dependencies."""

from __future__ import annotations

from app.core.config import Settings
from app.core.errors import UnauthorizedError
from app.core.security import TOKEN_HEADER, tokens_match
from app.db.engine import Database
from app.domain.repositories.projects import ProjectRepository
from app.domain.repositories.training_plans import TrainingPlanRepository
from app.services.ai import AIService
from app.services.content.service import ContentService
from app.services.presentations import PresentationService
from app.services.projects import ProjectService
from app.services.quality import QualityService
from app.services.training_plans import TrainingPlanService
from fastapi import Request


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_database(request: Request) -> Database:
    return request.app.state.db


def get_project_service(request: Request) -> ProjectService:
    return ProjectService(ProjectRepository(request.app.state.db))


def get_training_plan_service(request: Request) -> TrainingPlanService:
    return TrainingPlanService(
        TrainingPlanRepository(request.app.state.db),
        ProjectRepository(request.app.state.db),
    )


def get_ai_service(request: Request) -> AIService:
    return request.app.state.ai


def get_content_service(request: Request) -> ContentService:
    return request.app.state.content


def get_presentation_service(request: Request) -> PresentationService:
    return request.app.state.presentations


def get_quality_service(request: Request) -> QualityService:
    return request.app.state.quality


async def require_app_token(request: Request) -> None:
    """Reject requests that do not carry the local application token."""
    if not tokens_match(request.app.state.app_token, request.headers.get(TOKEN_HEADER)):
        raise UnauthorizedError()
