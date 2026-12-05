"""Presentation use cases.

Routes stay thin. This service owns the deck lifecycle: validate the Phase 2 plan
and Phase 4 package, plan slides, compose them into an editable model, render
PPTX/PDF, and keep versions and exports. Rendering libraries are only reached
through ``pptx_renderer`` and ``pdf_export``.
"""

from __future__ import annotations

import json
import re
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.core.errors import ConflictError, NotFoundError, ValidationFailed
from app.domain.repositories.content import ContentRepository
from app.domain.repositories.presentations import PresentationRepository
from app.domain.repositories.projects import ProjectRepository
from app.domain.repositories.quality import QualityRepository
from app.domain.schemas.content import (
    ContentPackage,
    ContentSection,
    TopicContent,
    TrainerGuide,
)
from app.domain.schemas.presentation import (
    Asset,
    AssetList,
    AssetUpdate,
    ExportList,
    ExportRecord,
    ExportRequest,
    GenerateRequest,
    JobRecord,
    PlanRequest,
    Presentation,
    PresentationCreate,
    PresentationDetail,
    PresentationList,
    PresentationSettings,
    PresentationUpdate,
    RestoreRequest,
    Slide,
    SlideBody,
    SlideCreate,
    SlidePlan,
    SlidePlanItem,
    SlideReorder,
    SlideUpdate,
    Theme,
    ThemeCreate,
    ThemeList,
    ThemeTokens,
    ThemeUpdate,
    VersionList,
    VersionRecord,
)
from app.domain.schemas.quality import (
    PresentationEditEventList,
    QualitySlideChange,
    QualityVersionComparison,
)
from app.domain.schemas.training_plan import TrainingPlanDetail
from app.presentation import media
from app.presentation.composition import ComposedSlide, compose_slide
from app.presentation.pdf_export import export_pdf
from app.presentation.planning import PlanInputs, build_plan
from app.presentation.pptx_renderer import render_pptx
from app.presentation.storage import PresentationStorage, safe_filename
from app.presentation.themes import (
    DEFAULT_THEME_KEY,
    builtin_theme,
    builtin_theme_list,
)
from app.presentation.typography import detect_direction
from app.services.content.service import ContentService
from app.services.training_plans import TrainingPlanService

SLIDE_SIZES = {"16:9": (13.333, 7.5), "4:3": (10.0, 7.5)}


def _now() -> datetime:
    return datetime.now(UTC)


class PresentationService:
    def __init__(
        self,
        repo: PresentationRepository,
        content_repo: ContentRepository,
        content: ContentService,
        plans: TrainingPlanService,
        projects: ProjectRepository,
        storage: PresentationStorage,
        quality: QualityRepository | None = None,
    ) -> None:
        self.repo = repo
        self.content_repo = content_repo
        self.content = content
        self.plans = plans
        self.projects = projects
        self.storage = storage
        self.quality = quality

    # ----------------------------------------------------------------- themes
    def list_themes(self, project_id: str | None = None) -> ThemeList:
        items = builtin_theme_list()
        if project_id:
            items.extend(self.repo.list_themes(project_id))
        else:
            items.extend(theme for theme in self.repo.list_themes(None) if theme.project_id is None)
        return ThemeList(items=items, total=len(items))

    def create_theme(self, payload: ThemeCreate) -> Theme:
        project_id = payload.project_id
        if project_id:
            self._require_project(project_id)
        key = payload.key or self._unique_theme_key(project_id, payload.name)
        if builtin_theme(key) is not None:
            raise ConflictError("That theme key belongs to a built-in theme.")
        if self.repo.find_theme(project_id or "", key) is not None:
            raise ConflictError("A theme with that key already exists.")
        return self.repo.create_theme(
            project_id=project_id,
            key=key,
            name=payload.name,
            description=payload.description,
            tokens=payload.tokens,
        )

    def update_theme(self, theme_id: str, payload: ThemeUpdate) -> Theme:
        return self.repo.update_theme(
            theme_id,
            {"name": payload.name, "description": payload.description, "tokens": payload.tokens},
        )

    def delete_theme(self, theme_id: str) -> None:
        self.repo.delete_theme(theme_id)

    def resolve_theme(self, project_id: str, key: str) -> tuple[Theme, ThemeTokens]:
        builtin = builtin_theme(key)
        if builtin is not None:
            return (
                Theme(
                    id=f"builtin:{key}",
                    key=key,
                    name=builtin.name,
                    description=builtin.description,
                    tokens=builtin.tokens,
                    builtin=True,
                ),
                builtin.tokens,
            )
        theme = self.repo.find_theme(project_id, key)
        if theme is None:
            raise ValidationFailed(f"Unknown presentation theme: {key}")
        return theme, theme.tokens

    # ----------------------------------------------------------- presentations
    def create(self, payload: PresentationCreate) -> PresentationDetail:
        project = self._require_project(payload.project_id)
        plan = self.plans.get(payload.plan_id)
        if plan.project_id != project.id:
            raise ValidationFailed("The training plan does not belong to this project.")
        package = self._resolve_package(payload, plan)
        theme_key = payload.theme_key or DEFAULT_THEME_KEY
        self.resolve_theme(project.id, theme_key)
        settings = payload.settings or PresentationSettings(
            training_level=plan.training_level,
            target_audience=plan.target_audience or project.target_audience,
            content_depth="standard",
        )
        width, height = SLIDE_SIZES[settings.slide_size]
        language = payload.language or plan.training_language
        direction = payload.direction or (
            "rtl"
            if language == "ar"
            else "ltr"
            if language == "en"
            else detect_direction(plan.title, language)
        )
        self._validate_scope(plan, payload.scope, payload.scope_id)
        presentation = self.repo.create_presentation(
            {
                "project_id": project.id,
                "plan_id": plan.id,
                "package_id": package.id if package else None,
                "title": payload.title or plan.title,
                "description": payload.description or plan.description,
                "language": language,
                "direction": direction,
                "theme_key": theme_key,
                "status": "draft",
                "scope": payload.scope,
                "scope_id": payload.scope_id,
                "include_notes": payload.include_notes
                if payload.include_notes is not None
                else settings.include_notes,
                "target_slide_count": payload.target_slide_count,
                "slide_width_in": width,
                "slide_height_in": height,
                "settings": settings.model_dump(mode="json"),
            }
        )
        return self.detail(presentation.id)

    def list(self, project_id: str, *, include_archived: bool = False) -> PresentationList:
        items = self.repo.list_presentations(project_id, include_archived=include_archived)
        return PresentationList(items=items, total=len(items))

    def get(self, presentation_id: str) -> Presentation:
        return self.repo.get_presentation(presentation_id)

    def detail(self, presentation_id: str) -> PresentationDetail:
        presentation = self.repo.get_presentation(presentation_id)
        slides = self.repo.list_slides(presentation_id)
        theme, _ = self.resolve_theme(presentation.project_id, presentation.theme_key)
        exports = self.repo.list_exports(presentation_id)
        return PresentationDetail(
            **presentation.model_dump(),
            slides=slides,
            theme=theme,
            exports=exports,
        )

    def update(self, presentation_id: str, payload: PresentationUpdate) -> PresentationDetail:
        presentation = self.repo.get_presentation(presentation_id)
        fields: dict[str, Any] = payload.model_dump(exclude_none=True)
        if payload.theme_key:
            self.resolve_theme(presentation.project_id, payload.theme_key)
        if payload.settings:
            width, height = SLIDE_SIZES[payload.settings.slide_size]
            fields["slide_width_in"] = width
            fields["slide_height_in"] = height
        updated = self.repo.update_presentation(presentation_id, fields)
        if payload.theme_key or payload.settings:
            self._recompose(updated)
            self._invalidate_quality(presentation_id)
        return self.detail(presentation_id)

    def delete(self, presentation_id: str) -> None:
        self.repo.delete_presentation(presentation_id)

    def archive(self, presentation_id: str, archived: bool = True) -> PresentationDetail:
        self.repo.update_presentation(
            presentation_id,
            {
                "archived_at": _now().isoformat() if archived else None,
                "status": "archived" if archived else "edited",
            },
        )
        return self.detail(presentation_id)

    # ------------------------------------------------------------------- plan
    def plan(self, presentation_id: str, payload: PlanRequest | None = None) -> SlidePlan:
        presentation = self.repo.get_presentation(presentation_id)
        plan = self.plans.get(presentation.plan_id)
        request = payload or PlanRequest()
        scope = request.scope or presentation.scope
        scope_id = request.scope_id if request.scope_id is not None else presentation.scope_id
        language = request.language or presentation.language
        include_notes = (
            request.include_notes
            if request.include_notes is not None
            else presentation.include_notes
        )
        target = (
            request.target_slide_count
            if request.target_slide_count is not None
            else presentation.target_slide_count
        )
        theme_key = request.theme_key or presentation.theme_key
        self.resolve_theme(presentation.project_id, theme_key)
        self._validate_scope(plan, scope, scope_id)
        job = self.repo.create_job(presentation_id, "plan")
        try:
            plan_model = self._build_plan(
                presentation, plan, scope, scope_id, language, target, include_notes
            )
            plan_model.presentation_id = presentation_id
            if theme_key != presentation.theme_key:
                self.repo.update_presentation(presentation_id, {"theme_key": theme_key})
            if language != presentation.language:
                self.repo.update_presentation(
                    presentation_id,
                    {
                        "language": language,
                        "direction": plan_model.direction,
                    },
                )
            self.repo.update_presentation(
                presentation_id,
                {
                    "plan": plan_model.model_dump(mode="json"),
                    "scope": scope,
                    "scope_id": scope_id,
                    "target_slide_count": target,
                    "include_notes": include_notes,
                    "status": "planned",
                },
            )
            self.repo.update_job(
                job.id,
                status="completed",
                progress=100,
                message=f"Planned {len(plan_model.slides)} slides.",
            )
            return plan_model
        except Exception as exc:  # noqa: BLE001 - recorded and re-raised
            self.repo.update_job(job.id, status="failed", progress=100, message=str(exc))
            raise

    def stored_plan(self, presentation_id: str) -> SlidePlan | None:
        data = self.repo.plan_json(presentation_id)
        if not data:
            return None
        try:
            return SlidePlan.model_validate(data)
        except Exception:  # noqa: BLE001 - a corrupt draft is simply re-planned
            return None

    def _build_plan(
        self,
        presentation: Presentation,
        plan: TrainingPlanDetail,
        scope: str,
        scope_id: str | None,
        language: str,
        target: int | None,
        include_notes: bool,
    ) -> SlidePlan:
        package = self._package(presentation)
        contents: dict[str, TopicContent] = {}
        sections: dict[str, list[ContentSection]] = {}
        objectives = []
        examples = []
        activities = []
        questions = []
        guides: dict[str, TrainerGuide] = {}
        references = []
        if package is not None:
            for content in self.content.list_topic_contents(package.id):
                contents[content.topic_id] = content
                sections[content.topic_id] = content.sections
            objectives = self.content.list_objectives(package.id)
            examples = self.content.list_examples(package.id)
            activities = self.content.list_activities(package.id)
            questions = self.content.list_questions(package.id).items
            guides = {guide.session_id: guide for guide in self.content.list_guides(package.id)}
            references = self.content.list_references(package.id).items
        inputs = PlanInputs(
            plan=plan,
            package=package,
            contents=contents,
            sections=sections,
            objectives=objectives,
            examples=examples,
            activities=activities,
            questions=questions,
            guides=guides,
            references=references,
            scope=scope,  # type: ignore[arg-type]
            scope_id=scope_id,
            language=language,
            target_slide_count=target,
            include_notes=include_notes,
            depth=presentation.settings.content_depth,
            audience=presentation.settings.target_audience,
            visual_style=presentation.settings.visual_style,
        )
        plan_model = build_plan(inputs)
        if package is not None and package.approval_status != "approved":
            plan_model.warnings.append(
                "The content package is not approved yet; the deck is built from the current draft."
            )
        plan_model = self._attach_topic_images(presentation, plan_model)
        return plan_model

    def _attach_topic_images(self, presentation: Presentation, plan_model: SlidePlan) -> SlidePlan:
        assets = [asset for asset in self.repo.list_assets(presentation.id) if asset.topic_id]
        if not assets:
            return plan_model
        by_topic: dict[str, Asset] = {}
        for asset in assets:
            by_topic.setdefault(asset.topic_id or "", asset)
        for slide in plan_model.slides:
            if slide.source_kind != "topic" or not slide.source_id:
                continue
            asset = by_topic.get(slide.source_id)
            if asset is None:
                continue
            if slide.body.image is None and slide.layout in {
                "topic_intro",
                "concept",
                "text_image",
            }:
                slide.body = SlideBody.model_validate(
                    {
                        **slide.body.model_dump(mode="json"),
                        "image": {"asset_id": asset.id, "caption": asset.filename},
                    }
                )
                if slide.layout == "concept":
                    slide.layout = "text_image"
        return plan_model

    # --------------------------------------------------------------- generate
    def generate(
        self, presentation_id: str, payload: GenerateRequest | None = None
    ) -> PresentationDetail:
        presentation = self.repo.get_presentation(presentation_id)
        request = payload or GenerateRequest()
        plan = self.plans.get(presentation.plan_id)
        job = self.repo.create_job(presentation_id, "generate")
        try:
            if request.plan:
                items = list(request.plan)
            else:
                stored = self.stored_plan(presentation_id)
                if stored is None:
                    stored = self._build_plan(
                        presentation,
                        plan,
                        presentation.scope,
                        presentation.scope_id,
                        presentation.language,
                        presentation.target_slide_count,
                        presentation.include_notes,
                    )
                items = stored.slides
            if not items:
                raise ValidationFailed("There are no slides to generate; plan the deck first.")
            self.repo.replace_slides(
                presentation_id,
                [self._slide_record(presentation, item) for item in items],
            )
            self._recompose(self.repo.get_presentation(presentation_id))
            version = self.repo.create_version(
                presentation_id,
                request.description,
                self._snapshot(presentation_id),
            )
            self.repo.update_presentation(presentation_id, {"status": "generated"})
            self.repo.update_job(
                job.id,
                status="completed",
                progress=100,
                message=f"Generated {len(items)} slides (version {version.version}).",
            )
            return self.detail(presentation_id)
        except Exception as exc:  # noqa: BLE001 - recorded and re-raised
            self.repo.update_job(job.id, status="failed", progress=100, message=str(exc))
            raise

    def preview(self, presentation_id: str) -> PresentationDetail:
        self.repo.get_presentation(presentation_id)
        self._recompose(self.repo.get_presentation(presentation_id))
        return self.detail(presentation_id)

    # ----------------------------------------------------------------- slides
    def list_slides(self, presentation_id: str) -> list[Slide]:
        self.repo.get_presentation(presentation_id)
        return self.repo.list_slides(presentation_id)

    def get_slide(self, slide_id: str) -> Slide:
        return self.repo.get_slide(slide_id)

    def add_slide(
        self, presentation_id: str, payload: SlideCreate, *, actor: str = "user"
    ) -> Slide:
        presentation = self.repo.get_presentation(presentation_id)
        before = self.repo.deck_snapshot(presentation_id)
        slides = self.repo.list_slides(presentation_id)
        position = (
            len(slides)
            if payload.after_position is None
            else min(payload.after_position + 1, len(slides))
        )
        slide = self.repo.create_slide(
            presentation_id,
            position,
            {
                "layout": payload.layout,
                "title": payload.title,
                "subtitle": payload.subtitle,
                "body": (payload.body or SlideBody()).model_dump(mode="json"),
                "notes": payload.notes,
                "language": presentation.language,
                "direction": presentation.direction,
            },
        )
        self._recompose_slide(presentation, slide.id)
        self._capture_version(presentation_id, "Slide added")
        self._record_edit(
            presentation_id,
            slide.id,
            "slide_added",
            actor,
            "Slide added",
            before,
            self.repo.deck_snapshot(presentation_id),
        )
        self._invalidate_quality(presentation_id)
        return self.repo.get_slide(slide.id)

    def update_slide(
        self,
        slide_id: str,
        payload: SlideUpdate,
        *,
        actor: str = "user",
        autosave: bool = False,
    ) -> Slide:
        before = self._slide_snapshot(self.repo.get_slide(slide_id))
        fields = payload.model_dump(exclude_none=True)
        slide = self.repo.update_slide(slide_id, fields)
        presentation = self.repo.get_presentation(slide.presentation_id)
        self._recompose_slide(presentation, slide_id)
        self._capture_version(presentation.id, "Slide edited")
        after = self._slide_snapshot(self.repo.get_slide(slide_id))
        if before != after:
            self._record_edit(
                presentation.id,
                slide_id,
                "autosave" if autosave else "slide_edited",
                actor,
                "Slide autosaved" if autosave else "Slide edited",
                before,
                after,
            )
            self._invalidate_quality_for_slide(presentation.id, slide_id)
        return self.repo.get_slide(slide_id)

    def delete_slide(self, slide_id: str, *, actor: str = "user") -> None:
        slide = self.repo.get_slide(slide_id)
        before = self.repo.deck_snapshot(slide.presentation_id)
        self.repo.delete_slide(slide_id)
        self._capture_version(slide.presentation_id, "Slide deleted")
        self._record_edit(
            slide.presentation_id,
            slide_id,
            "slide_deleted",
            actor,
            "Slide deleted",
            before,
            self.repo.deck_snapshot(slide.presentation_id),
        )
        self._invalidate_quality(slide.presentation_id)

    def duplicate_slide(self, slide_id: str, *, actor: str = "user") -> Slide:
        original = self.repo.get_slide(slide_id)
        before = self.repo.deck_snapshot(original.presentation_id)
        duplicate = self.repo.duplicate_slide(slide_id)
        presentation = self.repo.get_presentation(duplicate.presentation_id)
        self._recompose_slide(presentation, duplicate.id)
        self._capture_version(presentation.id, "Slide duplicated")
        self._record_edit(
            presentation.id,
            duplicate.id,
            "slide_duplicated",
            actor,
            "Slide duplicated",
            before,
            self.repo.deck_snapshot(presentation.id),
        )
        self._invalidate_quality(presentation.id)
        return self.repo.get_slide(duplicate.id)

    def reorder_slides(
        self, presentation_id: str, payload: SlideReorder, *, actor: str = "user"
    ) -> list[Slide]:
        before = self.repo.deck_snapshot(presentation_id)
        self.repo.reorder_slides(presentation_id, payload.slide_ids)
        presentation = self.repo.get_presentation(presentation_id)
        self._recompose(presentation)
        self._capture_version(presentation_id, "Slides reordered")
        self._record_edit(
            presentation_id,
            None,
            "slides_reordered",
            actor,
            "Slides reordered",
            before,
            self.repo.deck_snapshot(presentation_id),
        )
        self._invalidate_quality(presentation_id)
        return self.repo.list_slides(presentation_id)

    # ----------------------------------------------------------------- assets
    def upload_asset(
        self, presentation_id: str, filename: str, data: bytes, *, topic_id: str | None = None
    ) -> Asset:
        presentation = self.repo.get_presentation(presentation_id)
        info = media.validate_image(data, filename)
        asset_id = self._new_asset_id()
        stored_name = f"{asset_id}.{info.extension}"
        path = self.storage.asset_file(presentation.project_id, presentation_id, stored_name)
        path.write_bytes(info.payload)
        return self.repo.create_asset(
            {
                "presentation_id": presentation_id,
                "project_id": presentation.project_id,
                "filename": safe_filename(filename),
                "stored_name": stored_name,
                "mime_type": info.mime_type,
                "byte_size": len(info.payload),
                "width_px": info.width_px,
                "height_px": info.height_px,
                "source": "user_upload",
                "verification": "user_provided",
                "topic_id": topic_id,
            }
        )

    def list_assets(self, presentation_id: str) -> AssetList:
        self.repo.get_presentation(presentation_id)
        items = self.repo.list_assets(presentation_id)
        return AssetList(items=items, total=len(items))

    def update_asset(self, asset_id: str, payload: AssetUpdate) -> Asset:
        return self.repo.update_asset(asset_id, payload.model_dump(exclude_none=True))

    def delete_asset(self, asset_id: str) -> None:
        asset = self.repo.get_asset(asset_id)
        presentation = self.repo.get_presentation(asset.presentation_id)
        stored = self.repo.asset_path(asset.presentation_id, asset_id)
        self.repo.delete_asset(asset_id)
        path = self.storage.asset_file(presentation.project_id, asset.presentation_id, stored)
        if path.exists():
            path.unlink()

    def asset_file(self, asset_id: str) -> tuple[Path, str, str]:
        asset = self.repo.get_asset(asset_id)
        presentation = self.repo.get_presentation(asset.presentation_id)
        stored = self.repo.asset_path(asset.presentation_id, asset_id)
        path = self.storage.asset_file(presentation.project_id, asset.presentation_id, stored)
        if not path.exists():
            raise NotFoundError("The image file is missing from the project folder.")
        return path, asset.filename, asset.mime_type

    # ---------------------------------------------------------------- exports
    def export_pptx(
        self, presentation_id: str, payload: ExportRequest | None = None
    ) -> ExportRecord:
        presentation = self.repo.get_presentation(presentation_id)
        slides = self._export_slides(presentation_id, payload)
        _, tokens = self.resolve_theme(presentation.project_id, presentation.theme_key)
        filename = f"{self._slug(presentation.title)}.pptx"
        stored = f"{_now().strftime('%Y%m%d-%H%M%S')}-{self._slug(presentation.title)}.pptx"
        path = self.storage.export_file(presentation.project_id, presentation_id, stored)
        job = self.repo.create_job(presentation_id, "export")
        try:
            result = render_pptx(
                slides=slides,
                title=presentation.title,
                author="AI Presentation Studio",
                language=presentation.language,
                theme=tokens,
                slide_width=presentation.slide_width_in,
                slide_height=presentation.slide_height_in,
                output_path=path,
                footer_text=presentation.settings.branding_text,
                include_notes=presentation.include_notes,
            )
            self._validate_pptx(path, len(slides))
            export = self.repo.create_export(
                {
                    "presentation_id": presentation_id,
                    "kind": "pptx",
                    "filename": filename,
                    "stored_name": stored,
                    "byte_size": path.stat().st_size,
                    "slide_count": result.slide_count,
                    "status": "completed",
                }
            )
            self.repo.update_presentation(presentation_id, {"status": "exported"})
            self.repo.update_job(
                job.id, status="completed", progress=100, message=f"Exported {filename}."
            )
            return export
        except Exception as exc:  # noqa: BLE001 - recorded and re-raised
            self.repo.create_export(
                {
                    "presentation_id": presentation_id,
                    "kind": "pptx",
                    "filename": filename,
                    "stored_name": stored,
                    "status": "failed",
                    "error": str(exc),
                }
            )
            self.repo.update_job(job.id, status="failed", progress=100, message=str(exc))
            raise

    def export_pdf(
        self, presentation_id: str, payload: ExportRequest | None = None
    ) -> ExportRecord:
        presentation = self.repo.get_presentation(presentation_id)
        slides = self._export_slides(presentation_id, payload)
        _, tokens = self.resolve_theme(presentation.project_id, presentation.theme_key)
        filename = f"{self._slug(presentation.title)}.pdf"
        stored = f"{_now().strftime('%Y%m%d-%H%M%S')}-{self._slug(presentation.title)}.pdf"
        path = self.storage.export_file(presentation.project_id, presentation_id, stored)
        pptx_stored = (
            f"{_now().strftime('%Y%m%d-%H%M%S')}-{self._slug(presentation.title)}-pdf.pptx"
        )
        pptx_path = self.storage.export_file(presentation.project_id, presentation_id, pptx_stored)
        job = self.repo.create_job(presentation_id, "export")
        try:
            render_pptx(
                slides=slides,
                title=presentation.title,
                author="AI Presentation Studio",
                language=presentation.language,
                theme=tokens,
                slide_width=presentation.slide_width_in,
                slide_height=presentation.slide_height_in,
                output_path=pptx_path,
                footer_text=presentation.settings.branding_text,
                include_notes=False,
            )
            result = export_pdf(
                slides=slides,
                theme=tokens,
                slide_width=presentation.slide_width_in,
                slide_height=presentation.slide_height_in,
                output_path=path,
                pptx_path=pptx_path,
                title=presentation.title,
            )
            export = self.repo.create_export(
                {
                    "presentation_id": presentation_id,
                    "kind": "pdf",
                    "filename": filename,
                    "stored_name": stored,
                    "byte_size": path.stat().st_size,
                    "slide_count": result.page_count,
                    "status": "completed",
                }
            )
            self.repo.update_presentation(presentation_id, {"status": "exported"})
            self.repo.update_job(
                job.id,
                status="completed",
                progress=100,
                message=f"Exported {filename} with {result.engine}.",
            )
            return export
        except Exception as exc:  # noqa: BLE001 - recorded and re-raised
            self.repo.create_export(
                {
                    "presentation_id": presentation_id,
                    "kind": "pdf",
                    "filename": filename,
                    "stored_name": stored,
                    "status": "failed",
                    "error": str(exc),
                }
            )
            self.repo.update_job(job.id, status="failed", progress=100, message=str(exc))
            raise
        finally:
            if pptx_path.exists():
                pptx_path.unlink()

    def list_exports(self, presentation_id: str) -> ExportList:
        self.repo.get_presentation(presentation_id)
        items = self.repo.list_exports(presentation_id)
        return ExportList(items=items, total=len(items))

    def export_file(self, export_id: str) -> tuple[Path, str, str]:
        export = self.repo.get_export(export_id)
        presentation = self.repo.get_presentation(export.presentation_id)
        path = self.storage.export_file(
            presentation.project_id, export.presentation_id, self._export_stored_name(export_id)
        )
        if not path.exists():
            raise NotFoundError("The exported file is missing from the project folder.")
        mime = (
            "application/vnd.openxmlformats-officedocument.presentationml.presentation"
            if export.kind == "pptx"
            else "application/pdf"
        )
        return path, export.filename, mime

    def _export_stored_name(self, export_id: str) -> str:
        with self.repo.db.connection() as conn:
            row = conn.execute(
                "SELECT stored_name FROM presentation_exports WHERE id = ?", (export_id,)
            ).fetchone()
        if row is None:
            raise NotFoundError("Presentation export not found.")
        return row["stored_name"]

    # --------------------------------------------------------------- versions
    def list_versions(self, presentation_id: str) -> VersionList:
        self.repo.get_presentation(presentation_id)
        items = self.repo.list_versions(presentation_id)
        return VersionList(items=items, total=len(items))

    def restore_version(self, presentation_id: str, payload: RestoreRequest) -> PresentationDetail:
        before = self.repo.deck_snapshot(presentation_id)
        snapshot = self.repo.version_snapshot(presentation_id, payload.version)
        slides = snapshot.get("slides", [])
        if not slides:
            raise ValidationFailed("That version has no slides to restore.")
        self.repo.replace_slides(presentation_id, slides)
        theme_key = snapshot.get("theme_key")
        if theme_key:
            self.repo.update_presentation(presentation_id, {"theme_key": theme_key})
        self.repo.update_presentation(presentation_id, {"status": "edited"})
        self._recompose(self.repo.get_presentation(presentation_id))
        self.repo.create_version(
            presentation_id,
            f"Restored version {payload.version}",
            self._snapshot(presentation_id),
        )
        self._record_edit(
            presentation_id,
            None,
            "version_restored",
            "user",
            f"Restored version {payload.version}",
            before,
            self.repo.deck_snapshot(presentation_id),
        )
        self._invalidate_quality(presentation_id)
        return self.detail(presentation_id)

    def save_version(self, presentation_id: str, description: str) -> VersionRecord:
        self.repo.get_presentation(presentation_id)
        return self.repo.create_version(
            presentation_id, description, self._snapshot(presentation_id)
        )

    # ---------------------------------------------------------- edit history
    def recompose(self, presentation_id: str) -> None:
        self._recompose(self.repo.get_presentation(presentation_id))

    def list_edit_events(self, presentation_id: str, limit: int = 100) -> PresentationEditEventList:
        self.repo.get_presentation(presentation_id)
        items = self.quality.list_edit_events(presentation_id, limit) if self.quality else []
        return PresentationEditEventList(items=items, total=len(items))

    def undo(self, presentation_id: str, *, actor: str = "user") -> PresentationDetail:
        if self.quality is None:
            raise ValidationFailed("Edit history is not available.")
        event = self.quality.last_undoable(presentation_id)
        if event is None:
            raise ValidationFailed("There is no edit to undo.")
        before, _ = self.quality.edit_snapshots(event.id)
        self._apply_edit_snapshot(presentation_id, event.action, event.slide_id, before)
        self.quality.set_undone(event.id, True)
        self._capture_undo_version(presentation_id, f"Undo: {event.summary}")
        return self.detail(presentation_id)

    def redo(self, presentation_id: str, *, actor: str = "user") -> PresentationDetail:
        if self.quality is None:
            raise ValidationFailed("Edit history is not available.")
        event = self.quality.last_redoable(presentation_id)
        if event is None:
            raise ValidationFailed("There is no edit to redo.")
        _, after = self.quality.edit_snapshots(event.id)
        self._apply_edit_snapshot(presentation_id, event.action, event.slide_id, after)
        self.quality.set_undone(event.id, False)
        self._capture_undo_version(presentation_id, f"Redo: {event.summary}")
        return self.detail(presentation_id)

    def compare_versions(
        self, presentation_id: str, from_version: int, to_version: int
    ) -> QualityVersionComparison:
        before = self.repo.version_snapshot(presentation_id, from_version).get("slides", [])
        after = self.repo.version_snapshot(presentation_id, to_version).get("slides", [])
        before_map = self._snapshot_slide_map(before)
        after_map = self._snapshot_slide_map(after)
        added = [
            QualitySlideChange(slide_id=key, title=value.get("title", ""))
            for key, value in after_map.items()
            if key not in before_map
        ]
        removed = [
            QualitySlideChange(slide_id=key, title=value.get("title", ""))
            for key, value in before_map.items()
            if key not in after_map
        ]
        changed: list[QualitySlideChange] = []
        for key, old in before_map.items():
            new = after_map.get(key)
            if new is None:
                continue
            fields = [
                field
                for field in (
                    "layout",
                    "title",
                    "subtitle",
                    "body",
                    "notes",
                    "language",
                    "direction",
                )
                if old.get(field) != new.get(field)
            ]
            if fields:
                changed.append(
                    QualitySlideChange(
                        slide_id=key,
                        title=new.get("title") or old.get("title", ""),
                        fields=fields,
                    )
                )
        return QualityVersionComparison(
            presentation_id=presentation_id,
            from_version=from_version,
            to_version=to_version,
            added=added,
            removed=removed,
            changed=changed,
        )

    def _snapshot_slide_map(self, slides: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
        mapped: dict[str, dict[str, Any]] = {}
        for index, slide in enumerate(slides):
            key = slide.get("id") or f"index:{index}"
            mapped[key] = slide
        return mapped

    def _apply_edit_snapshot(
        self, presentation_id: str, action: str, slide_id: str | None, snapshot: dict[str, Any]
    ) -> None:
        if action in {"slide_edited", "autosave"} and slide_id:
            self.repo.restore_slide_snapshot(slide_id, snapshot)
            self._recompose_slide(self.repo.get_presentation(presentation_id), slide_id)
            return
        self.repo.restore_deck_snapshot(presentation_id, snapshot)
        self._recompose(self.repo.get_presentation(presentation_id))

    def _capture_undo_version(self, presentation_id: str, description: str) -> VersionRecord:
        version = self.repo.create_version(
            presentation_id, description, self._snapshot(presentation_id)
        )
        self._invalidate_approval(presentation_id, version.version)
        self._invalidate_quality(presentation_id)
        return version

    def _slide_snapshot(self, slide: Slide) -> dict[str, Any]:
        return {
            "id": slide.id,
            "position": slide.position,
            "layout": slide.layout,
            "title": slide.title,
            "subtitle": slide.subtitle,
            "body": slide.body.model_dump(mode="json"),
            "notes": slide.notes,
            "language": slide.language,
            "direction": slide.direction,
            "source_kind": slide.source_kind,
            "source_id": slide.source_id,
            "elements": [
                {
                    "id": element.id,
                    "kind": element.kind,
                    "x": element.x,
                    "y": element.y,
                    "w": element.w,
                    "h": element.h,
                    "z_index": element.z_index,
                    "payload": element.payload,
                }
                for element in slide.elements
            ],
        }

    def _record_edit(
        self,
        presentation_id: str,
        slide_id: str | None,
        action: str,
        actor: str,
        summary: str,
        before: dict[str, Any],
        after: dict[str, Any],
    ) -> None:
        if self.quality is not None:
            self.quality.record_edit(
                presentation_id,
                slide_id=slide_id,
                action=action,
                actor=actor,
                summary=summary,
                before=before,
                after=after,
            )

    def _invalidate_quality(self, presentation_id: str) -> None:
        if self.quality is not None:
            self.quality.mark_all_stale(presentation_id)

    def _invalidate_quality_for_slide(self, presentation_id: str, slide_id: str) -> None:
        if self.quality is not None:
            self.quality.mark_stale_for_slide(presentation_id, slide_id)

    def _invalidate_approval(self, presentation_id: str, version: int) -> None:
        if self.quality is None:
            return
        latest = self.quality.latest_approval(presentation_id)
        if latest is not None and latest.decision == "approved" and latest.version < version:
            self.quality.create_approval(
                presentation_id,
                version=version,
                run_id=None,
                decision="invalidated",
                actor="system",
                notes="A material edit invalidated the previous approval.",
            )

    def _capture_version(self, presentation_id: str, description: str) -> VersionRecord:
        version = self.repo.create_version(
            presentation_id, description, self._snapshot(presentation_id)
        )
        self._invalidate_approval(presentation_id, version.version)
        return version

    # ------------------------------------------------------------------- jobs
    def get_job(self, job_id: str) -> JobRecord:
        return self.repo.get_job(job_id)

    def list_jobs(self, presentation_id: str) -> list[JobRecord]:
        self.repo.get_presentation(presentation_id)
        return self.repo.list_jobs(presentation_id)

    def cancel_job(self, job_id: str) -> JobRecord:
        job = self.repo.get_job(job_id)
        if job.status != "running":
            raise ConflictError("Only a running job can be cancelled.")
        return self.repo.update_job(job_id, status="cancelled", progress=100, message="Cancelled.")

    # -------------------------------------------------------------- internals
    def _require_project(self, project_id: str):
        project = self.projects.get(project_id)
        if project is None:
            raise NotFoundError("Project not found.")
        return project

    def _resolve_package(
        self, payload: PresentationCreate, plan: TrainingPlanDetail
    ) -> ContentPackage:
        if payload.package_id:
            package = self.content.get_package(payload.package_id)
            if package.plan_id != plan.id:
                raise ValidationFailed("The content package belongs to a different plan.")
            return package
        package = self.content_repo.find_package_by_plan(plan.id)
        if package is None:
            raise ValidationFailed(
                "This plan has no content package. Create and fill the Phase 4 content first."
            )
        return package

    def _package(self, presentation: Presentation) -> ContentPackage | None:
        if not presentation.package_id:
            return None
        try:
            return self.content.get_package(presentation.package_id)
        except NotFoundError:
            return None

    def _validate_scope(self, plan: TrainingPlanDetail, scope: str, scope_id: str | None) -> None:
        if scope == "program":
            return
        if not scope_id:
            raise ValidationFailed(f"A {scope} scope needs a scope_id.")
        if scope == "day" and not any(day.id == scope_id for day in plan.days):
            raise ValidationFailed("The selected training day does not belong to this plan.")
        if scope == "session" and not any(
            session.id == scope_id for day in plan.days for session in day.sessions
        ):
            raise ValidationFailed("The selected session does not belong to this plan.")
        if scope == "topic" and not any(
            topic.id == scope_id
            for day in plan.days
            for session in day.sessions
            for topic in _flatten(session.topics)
        ):
            raise ValidationFailed("The selected topic does not belong to this plan.")

    def _slide_record(self, presentation: Presentation, item: SlidePlanItem) -> dict[str, Any]:
        return {
            "layout": item.layout,
            "title": item.title,
            "subtitle": item.subtitle,
            "body": item.body.model_dump(mode="json"),
            "notes": item.notes,
            "language": presentation.language,
            "direction": presentation.direction,
            "source_kind": item.source_kind,
            "source_id": item.source_id,
        }

    def _asset_paths(self, presentation: Presentation) -> dict[str, str]:
        paths: dict[str, str] = {}
        for asset in self.repo.list_assets(presentation.id):
            stored = self.repo.asset_path(presentation.id, asset.id)
            path = self.storage.asset_file(presentation.project_id, presentation.id, stored)
            if path.exists():
                paths[asset.id] = str(path)
        return paths

    def _compose(self, presentation: Presentation, slide: Slide) -> ComposedSlide:
        _, tokens = self.resolve_theme(presentation.project_id, presentation.theme_key)
        slides = self.repo.list_slides(presentation.id)
        number = slide.position + 1
        return compose_slide(
            layout_key=slide.layout,
            title=slide.title,
            subtitle=slide.subtitle,
            body=slide.body,
            notes=slide.notes,
            language=slide.language,
            direction=slide.direction,
            tokens=tokens,
            slide_width=presentation.slide_width_in,
            slide_height=presentation.slide_height_in,
            slide_number=number,
            slide_total=len(slides),
            show_numbers=presentation.settings.show_slide_numbers,
            footer_text=presentation.settings.branding_text,
            asset_paths=self._asset_paths(presentation),
        )

    def _recompose(self, presentation: Presentation) -> None:
        slides = self.repo.list_slides(presentation.id)
        total = len(slides)
        _, tokens = self.resolve_theme(presentation.project_id, presentation.theme_key)
        asset_paths = self._asset_paths(presentation)
        for index, slide in enumerate(slides):
            composed = compose_slide(
                layout_key=slide.layout,
                title=slide.title,
                subtitle=slide.subtitle,
                body=slide.body,
                notes=slide.notes,
                language=slide.language,
                direction=slide.direction,
                tokens=tokens,
                slide_width=presentation.slide_width_in,
                slide_height=presentation.slide_height_in,
                slide_number=index + 1,
                slide_total=total,
                show_numbers=presentation.settings.show_slide_numbers,
                footer_text=presentation.settings.branding_text,
                asset_paths=asset_paths,
            )
            self._write_elements(slide.id, composed)

    def _recompose_slide(self, presentation: Presentation, slide_id: str) -> None:
        slide = self.repo.get_slide(slide_id)
        composed = self._compose(presentation, slide)
        self._write_elements(slide_id, composed)

    def _write_elements(self, slide_id: str, composed: ComposedSlide) -> None:
        with self.repo.db.transaction() as conn:
            conn.execute("DELETE FROM slide_elements WHERE slide_id = ?", (slide_id,))
            timestamp = _now().isoformat()
            for element in composed.elements:
                conn.execute(
                    "INSERT INTO slide_elements (id, slide_id, kind, x, y, w, h, z_index, payload,"
                    " created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        self._new_asset_id(),
                        slide_id,
                        element.kind,
                        element.x,
                        element.y,
                        element.w,
                        element.h,
                        element.z,
                        json.dumps(element.payload, ensure_ascii=False),
                        timestamp,
                        timestamp,
                    ),
                )

    def _snapshot(self, presentation_id: str) -> dict[str, Any]:
        presentation = self.repo.get_presentation(presentation_id)
        slides = self.repo.list_slides(presentation_id)
        return {
            "theme_key": presentation.theme_key,
            "slide_width_in": presentation.slide_width_in,
            "slide_height_in": presentation.slide_height_in,
            "slides": [
                {
                    "id": slide.id,
                    "layout": slide.layout,
                    "title": slide.title,
                    "subtitle": slide.subtitle,
                    "body": slide.body.model_dump(mode="json"),
                    "notes": slide.notes,
                    "language": slide.language,
                    "direction": slide.direction,
                    "source_kind": slide.source_kind,
                    "source_id": slide.source_id,
                    "elements": [
                        {
                            "kind": element.kind,
                            "x": element.x,
                            "y": element.y,
                            "w": element.w,
                            "h": element.h,
                            "z_index": element.z_index,
                            "payload": element.payload,
                        }
                        for element in slide.elements
                    ],
                }
                for slide in slides
            ],
        }

    def _export_slides(self, presentation_id: str, payload: ExportRequest | None) -> list[Slide]:
        slides = self.repo.list_slides(presentation_id)
        if not slides:
            raise ValidationFailed("Generate the presentation before exporting it.")
        request = payload or ExportRequest()
        start = (request.start_slide or 1) - 1
        end = request.end_slide or len(slides)
        selected = slides[start:end]
        if not selected:
            raise ValidationFailed("The selected slide range is empty.")
        return selected

    def _validate_pptx(self, path: Path, expected: int) -> None:
        if not path.exists() or path.stat().st_size < 2000:
            raise ValidationFailed("The PPTX export is empty.")
        from pptx import Presentation as Pptx

        deck = Pptx(str(path))
        if len(deck.slides) != expected:
            raise ValidationFailed(
                f"The PPTX has {len(deck.slides)} slides but {expected} were expected."
            )

    def _unique_theme_key(self, project_id: str | None, name: str) -> str:
        base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "theme"
        base = base[:50]
        candidate = base
        index = 2
        while builtin_theme(candidate) is not None or (
            project_id and self.repo.find_theme(project_id, candidate) is not None
        ):
            candidate = f"{base}-{index}"
            index += 1
        return candidate

    def _new_asset_id(self) -> str:
        return uuid.uuid4().hex

    def _slug(self, title: str) -> str:
        slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
        return (slug or "presentation")[:60]


def _flatten(topics) -> list:
    result = []
    for topic in topics:
        result.append(topic)
        result.extend(_flatten(topic.children))
    return result


def build_presentation_service(
    db,
    content: ContentService,
    plans: TrainingPlanService,
    projects: ProjectRepository,
    data_dir: Path,
) -> PresentationService:
    from app.db.engine import Database

    assert isinstance(db, Database)
    return PresentationService(
        PresentationRepository(db),
        ContentRepository(db),
        content,
        plans,
        projects,
        PresentationStorage(data_dir),
        QualityRepository(db),
    )
