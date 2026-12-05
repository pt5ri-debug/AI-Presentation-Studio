"""Quality review, findings, glossary, approvals, reports and edit history."""

from __future__ import annotations

from typing import Annotated

from app.api.deps import get_quality_service
from app.domain.schemas.presentation import PresentationDetail
from app.domain.schemas.quality import (
    GlossaryEntry,
    GlossaryEntryCreate,
    GlossaryEntryUpdate,
    GlossaryList,
    PresentationEditEventList,
    QualityApprovalList,
    QualityApprovalRequest,
    QualityDashboard,
    QualityFinding,
    QualityFindingEvent,
    QualityFindingList,
    QualityFindingUpdate,
    QualityReadiness,
    QualityReportList,
    QualityReportPreview,
    QualityReportRecord,
    QualityReviewRequest,
    QualityReviewRun,
    QualityReviewRunList,
    QualitySettings,
    QualitySettingsUpdate,
    QualityVersionComparison,
)
from app.services.quality import QualityService
from fastapi import APIRouter, Depends, Query, Response, status
from fastapi.responses import FileResponse

router = APIRouter(prefix="/quality", tags=["quality"])

Service = Annotated[QualityService, Depends(get_quality_service)]


@router.get("/settings", response_model=QualitySettings)
def get_settings(service: Service, project_id: str | None = None) -> QualitySettings:
    return service.get_settings(project_id)


@router.put("/settings", response_model=QualitySettings)
def update_settings(
    service: Service, payload: QualitySettingsUpdate, project_id: str | None = None
) -> QualitySettings:
    return service.update_settings(payload, project_id)


@router.post(
    "/presentations/{presentation_id}/reviews",
    response_model=QualityReviewRun,
    status_code=201,
)
def start_review(
    service: Service, presentation_id: str, payload: QualityReviewRequest | None = None
) -> QualityReviewRun:
    return service.start_review(presentation_id, payload or QualityReviewRequest())


@router.get("/presentations/{presentation_id}/reviews", response_model=QualityReviewRunList)
def list_reviews(
    service: Service, presentation_id: str, limit: int = Query(default=50, ge=1, le=200)
) -> QualityReviewRunList:
    return service.list_runs(presentation_id, limit)


@router.get("/reviews/{run_id}", response_model=QualityReviewRun)
def get_review(service: Service, run_id: str) -> QualityReviewRun:
    return service.get_run(run_id)


@router.get("/presentations/{presentation_id}/dashboard", response_model=QualityDashboard)
def dashboard(service: Service, presentation_id: str) -> QualityDashboard:
    return service.dashboard(presentation_id)


@router.get("/presentations/{presentation_id}/readiness", response_model=QualityReadiness)
def readiness(service: Service, presentation_id: str) -> QualityReadiness:
    return service.readiness(presentation_id)


@router.get("/presentations/{presentation_id}/findings", response_model=QualityFindingList)
def list_findings(
    service: Service,
    presentation_id: str,
    severity: str | None = None,
    category: str | None = None,
    status: str | None = None,
    slide_id: str | None = None,
    reviewer: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    search: str | None = None,
    include_stale: bool = False,
    limit: int = Query(default=200, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
) -> QualityFindingList:
    return service.list_findings(
        presentation_id,
        severity=severity,
        category=category,
        status=status,
        slide_id=slide_id,
        reviewer=reviewer,
        date_from=date_from,
        date_to=date_to,
        search=search,
        include_stale=include_stale,
        limit=limit,
        offset=offset,
    )


@router.get("/findings/{finding_id}", response_model=QualityFinding)
def get_finding(service: Service, finding_id: str) -> QualityFinding:
    return service.get_finding(finding_id)


@router.patch("/findings/{finding_id}", response_model=QualityFinding)
def update_finding(
    service: Service, finding_id: str, payload: QualityFindingUpdate
) -> QualityFinding:
    return service.update_finding(finding_id, payload)


@router.get("/findings/{finding_id}/events", response_model=list[QualityFindingEvent])
def finding_events(service: Service, finding_id: str) -> list[QualityFindingEvent]:
    return service.list_finding_events(finding_id)


@router.get("/presentations/{presentation_id}/glossary", response_model=GlossaryList)
def list_glossary(service: Service, presentation_id: str) -> GlossaryList:
    presentation = service.presentation_repo.get_presentation(presentation_id)
    return service.list_glossary(presentation.project_id)


@router.post("/glossary", response_model=GlossaryEntry, status_code=201)
def create_glossary(service: Service, payload: GlossaryEntryCreate) -> GlossaryEntry:
    return service.create_glossary(payload)


@router.patch("/glossary/{entry_id}", response_model=GlossaryEntry)
def update_glossary(service: Service, entry_id: str, payload: GlossaryEntryUpdate) -> GlossaryEntry:
    return service.update_glossary(entry_id, payload)


@router.delete("/glossary/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_glossary(service: Service, entry_id: str) -> Response:
    service.delete_glossary(entry_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/presentations/{presentation_id}/approvals", response_model=QualityApprovalList)
def list_approvals(service: Service, presentation_id: str) -> QualityApprovalList:
    return service.list_approvals(presentation_id)


@router.post("/presentations/{presentation_id}/approvals", response_model=QualityApprovalList)
def decide(
    service: Service, presentation_id: str, payload: QualityApprovalRequest
) -> QualityApprovalList:
    return service.decide(presentation_id, payload)


@router.get("/presentations/{presentation_id}/report", response_model=QualityReportPreview)
def report_preview(
    service: Service, presentation_id: str, run_id: str | None = None
) -> QualityReportPreview:
    return service.report_preview(presentation_id, run_id)


@router.post(
    "/presentations/{presentation_id}/reports",
    response_model=QualityReportRecord,
    status_code=201,
)
def generate_report(
    service: Service, presentation_id: str, run_id: str | None = None
) -> QualityReportRecord:
    return service.generate_report(presentation_id, run_id)


@router.get("/presentations/{presentation_id}/reports", response_model=QualityReportList)
def list_reports(service: Service, presentation_id: str) -> QualityReportList:
    return service.list_reports(presentation_id)


@router.get("/reports/{report_id}/download", response_class=FileResponse)
def download_report(service: Service, report_id: str) -> FileResponse:
    path, filename, mime = service.report_file(report_id)
    return FileResponse(path, media_type=mime, filename=filename)


@router.get("/presentations/{presentation_id}/edits", response_model=PresentationEditEventList)
def list_edits(
    service: Service, presentation_id: str, limit: int = Query(default=100, ge=1, le=500)
) -> PresentationEditEventList:
    return service.presentations.list_edit_events(presentation_id, limit)


@router.post("/presentations/{presentation_id}/undo", response_model=PresentationDetail)
def undo(
    service: Service, presentation_id: str, actor: str = Query(default="user")
) -> PresentationDetail:
    return service.presentations.undo(presentation_id, actor=actor)


@router.post("/presentations/{presentation_id}/redo", response_model=PresentationDetail)
def redo(
    service: Service, presentation_id: str, actor: str = Query(default="user")
) -> PresentationDetail:
    return service.presentations.redo(presentation_id, actor=actor)


@router.get(
    "/presentations/{presentation_id}/versions/compare",
    response_model=QualityVersionComparison,
)
def compare_versions(
    service: Service,
    presentation_id: str,
    from_version: int = Query(ge=1),
    to_version: int = Query(ge=1),
) -> QualityVersionComparison:
    return service.presentations.compare_versions(presentation_id, from_version, to_version)
