"""Presentation, theme, asset, export and job routes."""

from __future__ import annotations

from typing import Annotated

from app.api.deps import get_presentation_service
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
    PresentationCreate,
    PresentationDetail,
    PresentationList,
    PresentationUpdate,
    RestoreRequest,
    Slide,
    SlideCreate,
    SlidePlan,
    SlideReorder,
    SlideUpdate,
    Theme,
    ThemeCreate,
    ThemeList,
    ThemeUpdate,
    VersionList,
    VersionRecord,
)
from app.presentation.layouts import layout_summary
from app.services.presentations import PresentationService
from fastapi import APIRouter, Depends, File, Query, Response, UploadFile, status
from fastapi.responses import FileResponse

router = APIRouter(prefix="/presentations", tags=["presentations"])

Service = Annotated[PresentationService, Depends(get_presentation_service)]


@router.get("/layouts")
def list_layouts() -> list[dict[str, object]]:
    return layout_summary()


@router.get("/themes", response_model=ThemeList)
def list_themes(service: Service, project_id: str | None = None) -> ThemeList:
    return service.list_themes(project_id)


@router.post("/themes", response_model=Theme, status_code=201)
def create_theme(service: Service, payload: ThemeCreate) -> Theme:
    return service.create_theme(payload)


@router.patch("/themes/{theme_id}", response_model=Theme)
def update_theme(service: Service, theme_id: str, payload: ThemeUpdate) -> Theme:
    return service.update_theme(theme_id, payload)


@router.delete("/themes/{theme_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_theme(service: Service, theme_id: str) -> Response:
    service.delete_theme(theme_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("", response_model=PresentationList)
def list_presentations(
    service: Service,
    project_id: str,
    include_archived: bool = False,
) -> PresentationList:
    return service.list(project_id, include_archived=include_archived)


@router.post("", response_model=PresentationDetail, status_code=201)
def create_presentation(service: Service, payload: PresentationCreate) -> PresentationDetail:
    return service.create(payload)


@router.get("/jobs/{job_id}", response_model=JobRecord)
def get_job(service: Service, job_id: str) -> JobRecord:
    return service.get_job(job_id)


@router.post("/jobs/{job_id}/cancel", response_model=JobRecord)
def cancel_job(service: Service, job_id: str) -> JobRecord:
    return service.cancel_job(job_id)


@router.get("/assets/{asset_id}/content", response_class=FileResponse)
def asset_content(service: Service, asset_id: str) -> FileResponse:
    path, filename, mime = service.asset_file(asset_id)
    return FileResponse(path, media_type=mime, filename=filename)


@router.patch("/assets/{asset_id}", response_model=Asset)
def update_asset(service: Service, asset_id: str, payload: AssetUpdate) -> Asset:
    return service.update_asset(asset_id, payload)


@router.delete("/assets/{asset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_asset(service: Service, asset_id: str) -> Response:
    service.delete_asset(asset_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/exports/{export_id}/download", response_class=FileResponse)
def download_export(service: Service, export_id: str) -> FileResponse:
    path, filename, mime = service.export_file(export_id)
    return FileResponse(path, media_type=mime, filename=filename)


@router.get("/slides/{slide_id}", response_model=Slide)
def get_slide(service: Service, slide_id: str) -> Slide:
    return service.get_slide(slide_id)


@router.patch("/slides/{slide_id}", response_model=Slide)
def update_slide(
    service: Service,
    slide_id: str,
    payload: SlideUpdate,
    autosave: bool = False,
    actor: str = Query(default="user"),
) -> Slide:
    return service.update_slide(slide_id, payload, actor=actor, autosave=autosave)


@router.delete("/slides/{slide_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_slide(service: Service, slide_id: str, actor: str = Query(default="user")) -> Response:
    service.delete_slide(slide_id, actor=actor)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/slides/{slide_id}/duplicate", response_model=Slide, status_code=201)
def duplicate_slide(service: Service, slide_id: str, actor: str = Query(default="user")) -> Slide:
    return service.duplicate_slide(slide_id, actor=actor)


@router.get("/{presentation_id}", response_model=PresentationDetail)
def get_presentation(service: Service, presentation_id: str) -> PresentationDetail:
    return service.detail(presentation_id)


@router.patch("/{presentation_id}", response_model=PresentationDetail)
def update_presentation(
    service: Service, presentation_id: str, payload: PresentationUpdate
) -> PresentationDetail:
    return service.update(presentation_id, payload)


@router.delete("/{presentation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_presentation(service: Service, presentation_id: str) -> Response:
    service.delete(presentation_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{presentation_id}/archive", response_model=PresentationDetail)
def archive_presentation(
    service: Service, presentation_id: str, archived: bool = Query(default=True)
) -> PresentationDetail:
    return service.archive(presentation_id, archived)


@router.post("/{presentation_id}/plan", response_model=SlidePlan)
def plan_presentation(
    service: Service, presentation_id: str, payload: PlanRequest | None = None
) -> SlidePlan:
    return service.plan(presentation_id, payload)


@router.get("/{presentation_id}/plan", response_model=SlidePlan | None)
def stored_plan(service: Service, presentation_id: str) -> SlidePlan | None:
    return service.stored_plan(presentation_id)


@router.post("/{presentation_id}/generate", response_model=PresentationDetail)
def generate_presentation(
    service: Service, presentation_id: str, payload: GenerateRequest | None = None
) -> PresentationDetail:
    return service.generate(presentation_id, payload)


@router.post("/{presentation_id}/preview", response_model=PresentationDetail)
def preview_presentation(service: Service, presentation_id: str) -> PresentationDetail:
    return service.preview(presentation_id)


@router.get("/{presentation_id}/slides", response_model=list[Slide])
def list_slides(service: Service, presentation_id: str) -> list[Slide]:
    return service.list_slides(presentation_id)


@router.post("/{presentation_id}/slides", response_model=Slide, status_code=201)
def add_slide(
    service: Service,
    presentation_id: str,
    payload: SlideCreate,
    actor: str = Query(default="user"),
) -> Slide:
    return service.add_slide(presentation_id, payload, actor=actor)


@router.post("/{presentation_id}/slides/reorder", response_model=list[Slide])
def reorder_slides(
    service: Service,
    presentation_id: str,
    payload: SlideReorder,
    actor: str = Query(default="user"),
) -> list[Slide]:
    return service.reorder_slides(presentation_id, payload, actor=actor)


@router.post("/{presentation_id}/assets", response_model=Asset, status_code=201)
async def upload_asset(
    service: Service,
    presentation_id: str,
    file: Annotated[UploadFile, File()],
    topic_id: str | None = None,
) -> Asset:
    data = await file.read()
    return service.upload_asset(presentation_id, file.filename or "image", data, topic_id=topic_id)


@router.get("/{presentation_id}/assets", response_model=AssetList)
def list_assets(service: Service, presentation_id: str) -> AssetList:
    return service.list_assets(presentation_id)


@router.post("/{presentation_id}/exports/pptx", response_model=ExportRecord, status_code=201)
def export_pptx(
    service: Service, presentation_id: str, payload: ExportRequest | None = None
) -> ExportRecord:
    return service.export_pptx(presentation_id, payload)


@router.post("/{presentation_id}/exports/pdf", response_model=ExportRecord, status_code=201)
def export_pdf(
    service: Service, presentation_id: str, payload: ExportRequest | None = None
) -> ExportRecord:
    return service.export_pdf(presentation_id, payload)


@router.get("/{presentation_id}/exports", response_model=ExportList)
def list_exports(service: Service, presentation_id: str) -> ExportList:
    return service.list_exports(presentation_id)


@router.get("/{presentation_id}/versions", response_model=VersionList)
def list_versions(service: Service, presentation_id: str) -> VersionList:
    return service.list_versions(presentation_id)


@router.post("/{presentation_id}/versions", response_model=VersionRecord, status_code=201)
def save_version(
    service: Service, presentation_id: str, description: str = Query(default="Manual save")
) -> VersionRecord:
    return service.save_version(presentation_id, description)


@router.post("/{presentation_id}/versions/restore", response_model=PresentationDetail)
def restore_version(
    service: Service, presentation_id: str, payload: RestoreRequest
) -> PresentationDetail:
    return service.restore_version(presentation_id, payload)


@router.get("/{presentation_id}/jobs", response_model=list[JobRecord])
def list_jobs(service: Service, presentation_id: str) -> list[JobRecord]:
    return service.list_jobs(presentation_id)
