"""Typed contracts for the Phase 6 quality assurance and editing layer.

Quality review is deterministic by default. Every finding carries the check that
produced it, the evidence, and a stable fingerprint so a recheck can update the
same record without inventing history. AI-assisted findings are modelled but are
only produced through the Phase 3 orchestrator when the owner enables them.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

QualitySeverity = Literal["CRITICAL", "MAJOR", "MINOR", "SUGGESTION"]
QualityFindingStatus = Literal[
    "OPEN", "IN_PROGRESS", "RESOLVED", "REJECTED", "ACCEPTED_WITH_JUSTIFICATION"
]
QualityCategory = Literal[
    "content", "language", "visual", "data", "notes", "references", "direction", "integrity"
]
QualityRunStatus = Literal["queued", "running", "completed", "failed", "cancelled"]
QualityReviewScope = Literal["full", "slide", "element"]
QualityApprovalStatus = Literal[
    "DRAFT", "UNDER_REVIEW", "CORRECTIONS_REQUIRED", "READY_FOR_APPROVAL", "APPROVED"
]
QualityDecision = Literal["submit", "approve", "reject", "revision_required"]
QualityDetection = Literal["deterministic", "ai_assisted", "manual"]
QualityConfidence = Literal["verified", "probable", "suggestion"]
QualityStatus = Literal["passed", "warning", "failed", "not_reviewed", "stale"]
GlossaryLanguage = Literal["en", "ar", "mixed"]

MAX_TITLE = 300
MAX_TEXT = 20000
MAX_SHORT = 1000
MAX_ITEMS = 200


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class QualityRules(StrictModel):
    max_bullets: int = Field(default=7, ge=1, le=40)
    max_chars_per_bullet: int = Field(default=180, ge=20, le=2000)
    max_text_chars_per_slide: int = Field(default=1200, ge=100, le=20000)
    max_elements_per_slide: int = Field(default=16, ge=1, le=100)
    min_font_pt: float = Field(default=11.0, ge=6, le=48)
    min_contrast_ratio: float = Field(default=4.5, ge=1, le=21)
    overlap_tolerance_in: float = Field(default=0.02, ge=0, le=1)
    require_notes: bool = True
    require_objectives_slide: bool = True
    require_summary_slide: bool = True
    require_references: bool = False
    require_exercises: bool = False
    require_case_studies: bool = False
    require_pptx: bool = False
    require_pdf: bool = False
    major_blocks_approval: bool = True
    minor_blocks_approval: bool = False
    allow_major_exceptions: bool = True
    ai_review_enabled: bool = False


class QualitySettings(StrictModel):
    id: str
    project_id: str | None = None
    rules: QualityRules = Field(default_factory=QualityRules)
    created_at: datetime | None = None
    updated_at: datetime | None = None


class QualitySettingsUpdate(StrictModel):
    rules: QualityRules


class QualityReviewRequest(StrictModel):
    scope: QualityReviewScope = "full"
    slide_ids: list[str] = Field(default_factory=list, max_length=MAX_ITEMS)
    element_ids: list[str] = Field(default_factory=list, max_length=MAX_ITEMS)
    categories: list[QualityCategory] = Field(default_factory=list, max_length=8)
    include_ai: bool = False
    actor: str = Field(default="user", max_length=120)

    @model_validator(mode="after")
    def _scope_needs_targets(self) -> QualityReviewRequest:
        if self.scope == "slide" and not self.slide_ids:
            raise ValueError("slide_ids is required for a slide-scoped review")
        if self.scope == "element" and not self.element_ids:
            raise ValueError("element_ids is required for an element-scoped review")
        return self


class QualityReviewRun(StrictModel):
    id: str
    presentation_id: str
    version: int = 0
    scope: QualityReviewScope
    status: QualityRunStatus
    categories: list[QualityCategory] = Field(default_factory=list)
    slide_ids: list[str] = Field(default_factory=list)
    element_ids: list[str] = Field(default_factory=list)
    requested_by: str = "user"
    ai_requested: bool = False
    ai_used: bool = False
    checks_total: int = 0
    checks_passed: int = 0
    checks_failed: int = 0
    critical_count: int = 0
    major_count: int = 0
    minor_count: int = 0
    suggestion_count: int = 0
    error: str = ""
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime


class QualityReviewRunList(StrictModel):
    items: list[QualityReviewRun]
    total: int = Field(ge=0)


class QualityFinding(StrictModel):
    model_config = ConfigDict(
        title="PresentationQualityFinding", extra="forbid", str_strip_whitespace=True
    )

    id: str
    presentation_id: str
    slide_id: str | None = None
    element_id: str | None = None
    code: str
    category: QualityCategory
    severity: QualitySeverity
    title: str
    description: str = ""
    reason: str = ""
    recommendation: str = ""
    detection_method: QualityDetection = "deterministic"
    confidence: QualityConfidence = "verified"
    status: QualityFindingStatus = "OPEN"
    fingerprint: str
    source: Literal["deterministic", "ai_assisted"] = "deterministic"
    first_seen_run_id: str | None = None
    last_seen_run_id: str | None = None
    stale: bool = False
    stale_since: datetime | None = None
    reviewer: str = ""
    resolution_note: str = ""
    resolved_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class QualityFindingUpdate(StrictModel):
    status: QualityFindingStatus
    reviewer: str = Field(default="user", max_length=120)
    resolution_note: str = Field(default="", max_length=4000)

    @model_validator(mode="after")
    def _justification_required(self) -> QualityFindingUpdate:
        if self.status == "ACCEPTED_WITH_JUSTIFICATION" and len(self.resolution_note.strip()) < 3:
            raise ValueError("resolution_note is required when accepting with justification")
        return self


class QualityFindingEvent(StrictModel):
    id: str
    finding_id: str
    run_id: str | None = None
    action: str
    from_status: QualityFindingStatus | None = None
    to_status: QualityFindingStatus | None = None
    note: str = ""
    actor: str = "user"
    created_at: datetime


class QualityFindingList(StrictModel):
    items: list[QualityFinding] = Field(default_factory=list)
    total: int = Field(default=0, ge=0)
    severity_counts: dict[str, int] = Field(default_factory=dict)
    status_counts: dict[str, int] = Field(default_factory=dict)


class QualityCategoryStatus(StrictModel):
    category: QualityCategory
    status: QualityStatus
    open_count: int = 0
    critical: int = 0
    major: int = 0
    minor: int = 0
    suggestion: int = 0


class QualityDashboard(StrictModel):
    presentation_id: str
    project_id: str
    project_name: str = ""
    title: str
    total_slides: int = 0
    total_checks: int = 0
    checks_passed: int = 0
    checks_failed: int = 0
    critical: int = 0
    major: int = 0
    minor: int = 0
    suggestions: int = 0
    resolved: int = 0
    open: int = 0
    stale: int = 0
    overall_status: QualityStatus = "not_reviewed"
    approval_status: QualityApprovalStatus = "DRAFT"
    current_version: int = 0
    latest_run_id: str | None = None
    last_reviewed_at: datetime | None = None
    category_statuses: list[QualityCategoryStatus] = Field(default_factory=list)


class QualityReadiness(StrictModel):
    presentation_id: str
    status: QualityApprovalStatus
    can_submit: bool = False
    can_approve: bool = False
    current_version: int = 0
    latest_run_id: str | None = None
    latest_run_version: int | None = None
    blocking_finding_ids: list[str] = Field(default_factory=list)
    reasons: list[str] = Field(default_factory=list)
    stale: bool = False


class QualityExceptionInput(StrictModel):
    finding_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    justification: str = Field(min_length=3, max_length=4000)


class QualityApprovalRequest(StrictModel):
    decision: QualityDecision
    actor: str = Field(default="user", max_length=120)
    notes: str = Field(default="", max_length=4000)
    exceptions: list[QualityExceptionInput] = Field(default_factory=list, max_length=200)
    acknowledge_minor: bool = False


class QualityException(StrictModel):
    id: str
    finding_id: str
    approval_id: str
    justification: str
    actor: str
    created_at: datetime


class QualityApproval(StrictModel):
    id: str
    presentation_id: str
    version: int
    run_id: str | None = None
    decision: str
    actor: str
    notes: str = ""
    created_at: datetime


class QualityApprovalList(StrictModel):
    items: list[QualityApproval] = Field(default_factory=list)
    total: int = Field(default=0, ge=0)
    exceptions: list[QualityException] = Field(default_factory=list)


class GlossaryEntryCreate(StrictModel):
    project_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    source_term: str = Field(min_length=1, max_length=200)
    preferred_term: str = Field(min_length=1, max_length=200)
    language: GlossaryLanguage = "en"
    case_sensitive: bool = False
    notes: str = Field(default="", max_length=MAX_SHORT)
    active: bool = True


class GlossaryEntryUpdate(StrictModel):
    source_term: str | None = Field(default=None, min_length=1, max_length=200)
    preferred_term: str | None = Field(default=None, min_length=1, max_length=200)
    language: GlossaryLanguage | None = None
    case_sensitive: bool | None = None
    notes: str | None = Field(default=None, max_length=MAX_SHORT)
    active: bool | None = None


class GlossaryEntry(StrictModel):
    id: str
    project_id: str
    source_term: str
    preferred_term: str
    language: GlossaryLanguage
    case_sensitive: bool
    notes: str
    active: bool
    created_at: datetime
    updated_at: datetime


class GlossaryList(StrictModel):
    items: list[GlossaryEntry] = Field(default_factory=list)
    total: int = Field(default=0, ge=0)


class QualityReportRecord(StrictModel):
    id: str
    presentation_id: str
    run_id: str | None = None
    filename: str
    byte_size: int = 0
    created_at: datetime
    url: str = ""


class QualityReportList(StrictModel):
    items: list[QualityReportRecord] = Field(default_factory=list)
    total: int = Field(default=0, ge=0)


class QualityReportPreview(StrictModel):
    presentation_id: str
    title: str
    project_name: str = ""
    generated_at: datetime
    review_run_id: str | None = None
    review_date: datetime | None = None
    version: int = 0
    scope: QualityReviewScope = "full"
    checks_performed: list[str] = Field(default_factory=list)
    overall_result: QualityStatus = "not_reviewed"
    findings_summary: dict[str, int] = Field(default_factory=dict)
    severity_distribution: dict[str, int] = Field(default_factory=dict)
    category_distribution: dict[str, int] = Field(default_factory=dict)
    findings: list[QualityFinding] = Field(default_factory=list)
    resolved_findings: list[QualityFinding] = Field(default_factory=list)
    unresolved_findings: list[QualityFinding] = Field(default_factory=list)
    exceptions: list[QualityException] = Field(default_factory=list)
    approval_status: QualityApprovalStatus = "DRAFT"
    reviewer: str = ""


class PresentationEditEvent(StrictModel):
    id: str
    presentation_id: str
    slide_id: str | None = None
    action: str
    actor: str = "user"
    summary: str = ""
    undone: bool = False
    redoable: bool = True
    created_at: datetime


class PresentationEditEventList(StrictModel):
    items: list[PresentationEditEvent] = Field(default_factory=list)
    total: int = Field(default=0, ge=0)


class QualitySlideChange(StrictModel):
    slide_id: str
    title: str
    fields: list[str] = Field(default_factory=list)


class QualityVersionComparison(StrictModel):
    presentation_id: str
    from_version: int
    to_version: int
    added: list[QualitySlideChange] = Field(default_factory=list)
    removed: list[QualitySlideChange] = Field(default_factory=list)
    changed: list[QualitySlideChange] = Field(default_factory=list)
