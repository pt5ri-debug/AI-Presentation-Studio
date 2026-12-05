"""Quality review, findings, approvals, reports and edit-history use cases."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from app.core.errors import ConflictError, NotFoundError, ValidationFailed
from app.domain.repositories.presentations import PresentationRepository
from app.domain.repositories.projects import ProjectRepository
from app.domain.repositories.quality import QualityRepository
from app.domain.schemas.content import ContentReference
from app.domain.schemas.presentation import PresentationDetail
from app.domain.schemas.quality import (
    GlossaryEntry,
    GlossaryEntryCreate,
    GlossaryEntryUpdate,
    GlossaryList,
    QualityApprovalList,
    QualityApprovalRequest,
    QualityApprovalStatus,
    QualityCategoryStatus,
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
    QualityRules,
    QualitySettings,
    QualitySettingsUpdate,
    QualityStatus,
)
from app.presentation.storage import PresentationStorage, safe_filename
from app.quality.engine import QualityEngine, ReviewContext
from app.quality.report_pdf import render_quality_report
from app.services.content.service import ContentService
from app.services.presentations import PresentationService
from app.services.training_plans import TrainingPlanService

CATEGORY_ORDER = (
    "content",
    "language",
    "visual",
    "data",
    "notes",
    "references",
    "direction",
    "integrity",
)
SEVERITY_ORDER = ("CRITICAL", "MAJOR", "MINOR", "SUGGESTION")
OPEN_STATUSES = {"OPEN", "IN_PROGRESS"}


def _now() -> datetime:
    return datetime.now(UTC)


class QualityService:
    def __init__(
        self,
        *,
        repo: QualityRepository,
        presentations: PresentationService,
        presentation_repo: PresentationRepository,
        content: ContentService,
        plans: TrainingPlanService,
        projects: ProjectRepository,
        storage: PresentationStorage,
    ) -> None:
        self.repo = repo
        self.presentations = presentations
        self.presentation_repo = presentation_repo
        self.content = content
        self.plans = plans
        self.projects = projects
        self.storage = storage
        self.engine = QualityEngine()

    # --------------------------------------------------------------- settings
    def get_settings(self, project_id: str | None = None) -> QualitySettings:
        settings = self.repo.get_settings(project_id)
        if settings is not None:
            return settings
        return QualitySettings(
            id=project_id or "global",
            project_id=project_id,
            rules=QualityRules(),
        )

    def update_settings(
        self, payload: QualitySettingsUpdate, project_id: str | None = None
    ) -> QualitySettings:
        if project_id and self.projects.get(project_id) is None:
            raise NotFoundError("Project not found.")
        return self.repo.upsert_settings(payload.rules, project_id)

    # ----------------------------------------------------------------- review
    def start_review(self, presentation_id: str, request: QualityReviewRequest) -> QualityReviewRun:
        detail = self.presentations.detail(presentation_id)
        settings = self.get_settings(detail.project_id)
        if request.include_ai and not settings.rules.ai_review_enabled:
            raise ValidationFailed(
                "AI-assisted review is not enabled for this project.",
                details={"hint": "Enable ai_review_enabled in Quality Settings first."},
            )
        run = self.repo.create_run(
            presentation_id,
            version=detail.current_version,
            scope=request.scope,
            categories=list(request.categories),
            slide_ids=list(request.slide_ids),
            element_ids=list(request.element_ids),
            requested_by=request.actor,
            ai_requested=request.include_ai,
        )
        try:
            context = self._context(detail, settings.rules)
            result = self.engine.run(
                context,
                categories=request.categories or None,
                slide_ids=request.slide_ids or None,
                element_ids=request.element_ids or None,
                full=request.scope == "full",
            )
            findings, observed = self.repo.upsert_findings(presentation_id, run.id, result.findings)
            self.repo.resolve_missing(
                presentation_id,
                run.id,
                observed,
                slide_ids=set(request.slide_ids) or None,
                element_ids=set(request.element_ids) or None,
                full=request.scope == "full",
            )
            return self.repo.complete_run(
                run.id,
                checks_total=result.checks_total,
                checks_passed=result.checks_passed,
                checks_failed=result.checks_failed,
                findings=result.findings,
                ai_used=False,
            )
        except Exception as exc:  # noqa: BLE001 - recorded and re-raised
            self.repo.fail_run(run.id, str(exc))
            raise

    def get_run(self, run_id: str) -> QualityReviewRun:
        return self.repo.get_run(run_id)

    def list_runs(self, presentation_id: str, limit: int = 50) -> QualityReviewRunList:
        self.presentation_repo.get_presentation(presentation_id)
        items = self.repo.list_runs(presentation_id, limit)
        return QualityReviewRunList(items=items, total=len(items))

    def _context(self, detail: PresentationDetail, rules: QualityRules) -> ReviewContext:
        presentation = self.presentation_repo.get_presentation(detail.id)
        plan = None
        try:
            plan = self.plans.get(presentation.plan_id)
        except NotFoundError:
            plan = None
        package = None
        references: list[ContentReference] = []
        if presentation.package_id:
            try:
                package = self.content.get_package(presentation.package_id)
                references = self.content.list_references(package.id).items
            except NotFoundError:
                package = None
        exports = self.presentation_repo.list_exports(detail.id)
        export_files: dict[str, bool] = {}
        for kind in ("pptx", "pdf"):
            completed = [
                export for export in exports if export.kind == kind and export.status == "completed"
            ]
            if completed:
                try:
                    self.presentations.export_file(completed[0].id)
                    export_files[kind] = True
                except NotFoundError:
                    export_files[kind] = False
        return ReviewContext(
            presentation=presentation,
            slides=self.presentation_repo.list_slides(detail.id),
            theme=detail.theme or self._fallback_theme(),
            rules=rules,
            glossary=self.repo.list_glossary(presentation.project_id),
            assets=self.presentation_repo.list_assets(detail.id),
            exports=exports,
            plan=plan,
            package=package,
            references=references,
            export_files=export_files,
        )

    @staticmethod
    def _fallback_theme():
        from app.domain.schemas.presentation import Theme, ThemeTokens

        return Theme(id="builtin:fallback", key="fallback", name="Fallback", tokens=ThemeTokens())

    # --------------------------------------------------------------- findings
    def list_findings(
        self,
        presentation_id: str,
        *,
        severity: str | None = None,
        category: str | None = None,
        status: str | None = None,
        slide_id: str | None = None,
        reviewer: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        search: str | None = None,
        include_stale: bool = False,
        limit: int = 200,
        offset: int = 0,
    ) -> QualityFindingList:
        self.presentation_repo.get_presentation(presentation_id)
        return self.repo.list_findings(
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

    def get_finding(self, finding_id: str) -> QualityFinding:
        return self.repo.get_finding(finding_id)

    def list_finding_events(self, finding_id: str) -> list[QualityFindingEvent]:
        self.repo.get_finding(finding_id)
        return self.repo.list_finding_events(finding_id)

    def update_finding(self, finding_id: str, payload: QualityFindingUpdate) -> QualityFinding:
        finding = self.repo.get_finding(finding_id)
        if payload.status == "ACCEPTED_WITH_JUSTIFICATION" and not payload.resolution_note.strip():
            raise ValidationFailed("A justification is required to accept a finding.")
        return self.repo.update_finding_status(
            finding_id,
            status=payload.status,
            reviewer=payload.reviewer,
            note=payload.resolution_note,
            run_id=finding.last_seen_run_id,
        )

    # -------------------------------------------------------------- dashboard
    def dashboard(self, presentation_id: str) -> QualityDashboard:
        presentation = self.presentation_repo.get_presentation(presentation_id)
        project = self.projects.get(presentation.project_id)
        detail = self.presentations.detail(presentation_id)
        latest = self.repo.latest_completed_run(presentation_id)
        findings = self.repo.all_findings(presentation_id, include_stale=False)
        open_findings = [finding for finding in findings if finding.status in OPEN_STATUSES]
        stale = self.repo.stale_count(presentation_id)
        run_stale = latest is None or latest.version != presentation.current_version or stale > 0
        counts = self._severity_counts(open_findings)
        resolved = sum(1 for finding in findings if finding.status == "RESOLVED")
        category_statuses = self._category_statuses(open_findings, run_stale, latest is not None)
        if latest is None:
            overall: QualityStatus = "not_reviewed"
        elif run_stale:
            overall = "stale"
        elif counts["CRITICAL"] or counts["MAJOR"]:
            overall = "failed"
        elif counts["MINOR"] or counts["SUGGESTION"]:
            overall = "warning"
        else:
            overall = "passed"
        readiness = self.readiness(presentation_id)
        return QualityDashboard(
            presentation_id=presentation_id,
            project_id=presentation.project_id,
            project_name=project.name if project else "",
            title=presentation.title,
            total_slides=len(detail.slides),
            total_checks=latest.checks_total if latest else 0,
            checks_passed=latest.checks_passed if latest else 0,
            checks_failed=latest.checks_failed if latest else 0,
            critical=counts["CRITICAL"],
            major=counts["MAJOR"],
            minor=counts["MINOR"],
            suggestions=counts["SUGGESTION"],
            resolved=resolved,
            open=len(open_findings),
            stale=stale,
            overall_status=overall,
            approval_status=readiness.status,
            current_version=presentation.current_version,
            latest_run_id=latest.id if latest else None,
            last_reviewed_at=latest.completed_at if latest else None,
            category_statuses=category_statuses,
        )

    def _category_statuses(
        self, findings: list[QualityFinding], stale: bool, reviewed: bool
    ) -> list[QualityCategoryStatus]:
        statuses: list[QualityCategoryStatus] = []
        for category in CATEGORY_ORDER:
            category_findings = [finding for finding in findings if finding.category == category]
            counts = self._severity_counts(category_findings)
            if not reviewed:
                status: QualityStatus = "not_reviewed"
            elif stale:
                status = "stale"
            elif counts["CRITICAL"] or counts["MAJOR"]:
                status = "failed"
            elif counts["MINOR"] or counts["SUGGESTION"]:
                status = "warning"
            else:
                status = "passed"
            statuses.append(
                QualityCategoryStatus(
                    category=category,  # type: ignore[arg-type]
                    status=status,
                    open_count=len(category_findings),
                    critical=counts["CRITICAL"],
                    major=counts["MAJOR"],
                    minor=counts["MINOR"],
                    suggestion=counts["SUGGESTION"],
                )
            )
        return statuses

    @staticmethod
    def _severity_counts(findings: list[QualityFinding]) -> dict[str, int]:
        counts = {severity: 0 for severity in SEVERITY_ORDER}
        for finding in findings:
            counts[finding.severity] = counts.get(finding.severity, 0) + 1
        return counts

    # -------------------------------------------------------------- readiness
    def readiness(self, presentation_id: str) -> QualityReadiness:
        presentation = self.presentation_repo.get_presentation(presentation_id)
        settings = self.get_settings(presentation.project_id)
        latest = self.repo.latest_completed_run(presentation_id)
        findings = self.repo.all_findings(presentation_id, include_stale=False)
        open_findings = [finding for finding in findings if finding.status in OPEN_STATUSES]
        stale = self.repo.stale_count(presentation_id)
        run_stale = latest is None or latest.version != presentation.current_version or stale > 0
        blocking: list[QualityFinding] = []
        reasons: list[str] = []
        for finding in open_findings:
            if (
                finding.severity == "CRITICAL"
                or finding.severity == "MAJOR"
                and settings.rules.major_blocks_approval
                or finding.severity == "MINOR"
                and settings.rules.minor_blocks_approval
            ):
                blocking.append(finding)
        if latest is None:
            reasons.append("Run a quality review before submitting the presentation.")
        elif latest.version != presentation.current_version:
            reasons.append(
                "The latest review is for an older version; run the review again after editing."
            )
        if stale:
            reasons.append(
                f"{stale} finding(s) are stale after edits; recheck the affected slides."
            )
        if blocking:
            reasons.append(f"{len(blocking)} blocking finding(s) must be resolved or excepted.")
        latest_approval = self.repo.latest_approval(presentation_id)
        status: QualityApprovalStatus
        if latest_approval is not None and latest_approval.decision == "approved":
            if (
                latest_approval.version == presentation.current_version
                and not blocking
                and not run_stale
            ):
                status = "APPROVED"
            else:
                status = "CORRECTIONS_REQUIRED"
        elif (
            latest_approval is not None
            and latest_approval.decision == "submitted"
            and latest_approval.version == presentation.current_version
        ):
            status = "UNDER_REVIEW"
        elif latest_approval is not None and latest_approval.decision in {
            "rejected",
            "revision_required",
            "invalidated",
        }:
            status = "CORRECTIONS_REQUIRED"
        elif latest is None:
            status = "DRAFT"
        elif blocking or run_stale:
            status = "CORRECTIONS_REQUIRED"
        else:
            status = "READY_FOR_APPROVAL"
        return QualityReadiness(
            presentation_id=presentation_id,
            status=status,
            can_submit=latest is not None and not run_stale,
            can_approve=latest is not None and not run_stale and not blocking,
            current_version=presentation.current_version,
            latest_run_id=latest.id if latest else None,
            latest_run_version=latest.version if latest else None,
            blocking_finding_ids=[finding.id for finding in blocking],
            reasons=reasons,
            stale=run_stale,
        )

    # --------------------------------------------------------------- approval
    def list_approvals(self, presentation_id: str) -> QualityApprovalList:
        self.presentation_repo.get_presentation(presentation_id)
        items = self.repo.list_approvals(presentation_id)
        exceptions = []
        for approval in items:
            exceptions.extend(self.repo.list_exceptions(approval.id))
        return QualityApprovalList(items=items, total=len(items), exceptions=exceptions)

    def decide(self, presentation_id: str, payload: QualityApprovalRequest) -> QualityApprovalList:
        presentation = self.presentation_repo.get_presentation(presentation_id)
        readiness = self.readiness(presentation_id)
        latest = self.repo.latest_completed_run(presentation_id)
        if payload.decision == "submit":
            if not readiness.can_submit or latest is None:
                raise ConflictError(
                    "The presentation is not ready to submit for approval.",
                    details={"reasons": readiness.reasons},
                )
            self.repo.create_approval(
                presentation_id,
                version=presentation.current_version,
                run_id=latest.id,
                decision="submitted",
                actor=payload.actor,
                notes=payload.notes,
            )
            return self.list_approvals(presentation_id)
        if payload.decision in {"reject", "revision_required"}:
            self.repo.create_approval(
                presentation_id,
                version=presentation.current_version,
                run_id=latest.id if latest else None,
                decision=payload.decision,
                actor=payload.actor,
                notes=payload.notes,
            )
            return self.list_approvals(presentation_id)

        if not readiness.can_submit or latest is None:
            raise ConflictError(
                "The presentation cannot be approved yet.",
                details={"reasons": readiness.reasons},
            )
        settings = self.get_settings(presentation.project_id)
        blocking = [
            self.repo.get_finding(finding_id) for finding_id in readiness.blocking_finding_ids
        ]
        exceptions = {item.finding_id: item.justification for item in payload.exceptions}
        for finding in blocking:
            if finding.severity == "CRITICAL":
                raise ConflictError(
                    "Critical findings block approval and cannot be excepted.",
                    details={"finding_id": finding.id, "title": finding.title},
                )
            if finding.severity == "MAJOR" and not settings.rules.allow_major_exceptions:
                raise ConflictError(
                    "Major findings block approval and exceptions are disabled.",
                    details={"finding_id": finding.id, "title": finding.title},
                )
            if finding.id not in exceptions:
                raise ConflictError(
                    "Every blocking finding needs a recorded justification.",
                    details={"finding_id": finding.id, "title": finding.title},
                )
        approval = self.repo.create_approval(
            presentation_id,
            version=presentation.current_version,
            run_id=latest.id,
            decision="approved",
            actor=payload.actor,
            notes=payload.notes,
        )
        for finding in blocking:
            justification = exceptions[finding.id]
            self.repo.update_finding_status(
                finding.id,
                status="ACCEPTED_WITH_JUSTIFICATION",
                reviewer=payload.actor,
                note=justification,
                run_id=latest.id,
            )
            self.repo.create_exception(
                finding.id,
                approval.id,
                justification,
                payload.actor,
            )
        return self.list_approvals(presentation_id)

    # --------------------------------------------------------------- glossary
    def list_glossary(self, project_id: str) -> GlossaryList:
        if self.projects.get(project_id) is None:
            raise NotFoundError("Project not found.")
        items = self.repo.list_glossary(project_id)
        return GlossaryList(items=items, total=len(items))

    def create_glossary(self, payload: GlossaryEntryCreate) -> GlossaryEntry:
        if self.projects.get(payload.project_id) is None:
            raise NotFoundError("Project not found.")
        return self.repo.create_glossary(
            project_id=payload.project_id,
            source_term=payload.source_term,
            preferred_term=payload.preferred_term,
            language=payload.language,
            case_sensitive=payload.case_sensitive,
            notes=payload.notes,
            active=payload.active,
        )

    def update_glossary(self, entry_id: str, payload: GlossaryEntryUpdate) -> GlossaryEntry:
        return self.repo.update_glossary(entry_id, payload.model_dump(exclude_none=True))

    def delete_glossary(self, entry_id: str) -> None:
        self.repo.delete_glossary(entry_id)

    # ----------------------------------------------------------------- report
    def report_preview(
        self, presentation_id: str, run_id: str | None = None
    ) -> QualityReportPreview:
        presentation = self.presentation_repo.get_presentation(presentation_id)
        project = self.projects.get(presentation.project_id)
        run = (
            self.repo.get_run(run_id) if run_id else self.repo.latest_completed_run(presentation_id)
        )
        findings = self.repo.all_findings(presentation_id, include_stale=True)
        if run is not None:
            findings = [
                finding
                for finding in findings
                if finding.last_seen_run_id == run.id or finding.first_seen_run_id == run.id
            ]
        unresolved = [finding for finding in findings if finding.status in OPEN_STATUSES]
        resolved = [finding for finding in findings if finding.status == "RESOLVED"]
        severity = self._severity_counts(findings)
        categories: dict[str, int] = {category: 0 for category in CATEGORY_ORDER}
        for finding in findings:
            categories[finding.category] = categories.get(finding.category, 0) + 1
        readiness = self.readiness(presentation_id)
        exceptions = []
        if run is not None:
            latest_approval = self.repo.latest_approval(presentation_id)
            if latest_approval is not None:
                exceptions = self.repo.list_exceptions(latest_approval.id)
        if run is None:
            overall: QualityStatus = "not_reviewed"
        elif severity["CRITICAL"] or severity["MAJOR"]:
            overall = "failed"
        elif severity["MINOR"] or severity["SUGGESTION"]:
            overall = "warning"
        else:
            overall = "passed"
        return QualityReportPreview(
            presentation_id=presentation_id,
            title=presentation.title,
            project_name=project.name if project else "",
            generated_at=_now(),
            review_run_id=run.id if run else None,
            review_date=run.completed_at if run else None,
            version=run.version if run else presentation.current_version,
            scope=run.scope if run else "full",
            checks_performed=run.categories if run and run.categories else list(CATEGORY_ORDER),
            overall_result=overall,
            findings_summary={
                "total": len(findings),
                "open": len(unresolved),
                "resolved": len(resolved),
                "critical": severity["CRITICAL"],
                "major": severity["MAJOR"],
                "minor": severity["MINOR"],
                "suggestion": severity["SUGGESTION"],
            },
            severity_distribution=severity,
            category_distribution=categories,
            findings=findings,
            resolved_findings=resolved,
            unresolved_findings=unresolved,
            exceptions=exceptions,
            approval_status=readiness.status,
            reviewer=run.requested_by if run else "",
        )

    def generate_report(
        self, presentation_id: str, run_id: str | None = None
    ) -> QualityReportRecord:
        presentation = self.presentation_repo.get_presentation(presentation_id)
        preview = self.report_preview(presentation_id, run_id)
        timestamp = _now().strftime("%Y%m%d-%H%M%S")
        filename = f"{safe_filename(presentation.title, 'presentation')}-quality-report.pdf"
        stored = f"{timestamp}-quality-report.pdf"
        path = self.storage.quality_file(presentation.project_id, presentation_id, stored)
        render_quality_report(preview, path)
        record = self.repo.create_report(
            presentation_id,
            run_id=preview.review_run_id,
            filename=filename,
            stored_name=stored,
            byte_size=path.stat().st_size,
        )
        return record.model_copy(update={"url": f"/api/v1/quality/reports/{record.id}/download"})

    def list_reports(self, presentation_id: str) -> QualityReportList:
        self.presentation_repo.get_presentation(presentation_id)
        items = self.repo.list_reports(presentation_id)
        items = [
            item.model_copy(update={"url": f"/api/v1/quality/reports/{item.id}/download"})
            for item in items
        ]
        return QualityReportList(items=items, total=len(items))

    def report_file(self, report_id: str) -> tuple[Path, str, str]:
        record = self.repo.get_report(report_id)
        presentation = self.presentation_repo.get_presentation(record.presentation_id)
        path = self.storage.quality_file(
            presentation.project_id,
            record.presentation_id,
            self.repo.report_stored_name(record.id),
        )
        if not path.exists():
            raise NotFoundError("The quality report file is missing.")
        return path, record.filename, "application/pdf"


def build_quality_service(
    db,
    presentations: PresentationService,
    content: ContentService,
    plans: TrainingPlanService,
    projects: ProjectRepository,
    data_dir: Path,
) -> QualityService:
    from app.db.engine import Database

    assert isinstance(db, Database)
    return QualityService(
        repo=QualityRepository(db),
        presentations=presentations,
        presentation_repo=PresentationRepository(db),
        content=content,
        plans=plans,
        projects=projects,
        storage=PresentationStorage(data_dir),
    )
