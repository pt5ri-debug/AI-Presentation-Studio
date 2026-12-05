"""Content and trainer engine (Phase 4)."""

from __future__ import annotations

from app.db.engine import Database
from app.domain.repositories.content import ContentRepository
from app.domain.repositories.projects import ProjectRepository
from app.domain.repositories.training_plans import TrainingPlanRepository
from app.services.ai import AIService
from app.services.content.generation import ContentGenerationService
from app.services.content.quality import ContentQualityEngine
from app.services.content.service import ContentService
from app.services.content.versions import ContentVersionManager
from app.services.training_plans import TrainingPlanService


def build_content_service(
    db: Database, plans: TrainingPlanService, ai: AIService
) -> ContentService:
    repo = ContentRepository(db)
    quality = ContentQualityEngine(repo)
    versions = ContentVersionManager(repo)
    generation = ContentGenerationService(repo, plans, ai, versions, quality)
    return ContentService(repo, plans, generation, quality, versions)


def build_plan_service(db: Database) -> TrainingPlanService:
    return TrainingPlanService(TrainingPlanRepository(db), ProjectRepository(db))


__all__ = [
    "ContentGenerationService",
    "ContentQualityEngine",
    "ContentRepository",
    "ContentService",
    "ContentVersionManager",
    "build_content_service",
    "build_plan_service",
]
