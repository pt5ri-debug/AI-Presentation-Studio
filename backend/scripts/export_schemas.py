"""Export Pydantic contracts as JSON Schema for the TypeScript client.

Run from the repository root: ``python backend/scripts/export_schemas.py``.
The generated schemas are committed so the renderer can type-check without Python.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent
OUTPUT_DIR = REPO_ROOT / "packages" / "contracts" / "schemas"

sys.path.insert(0, str(BACKEND_ROOT))

from app.ai.contracts import (  # noqa: E402
    GenerationRequest,
    GenerationResult,
    ProviderConfig,
    ProviderHealth,
)
from app.core.errors import ErrorResponse  # noqa: E402
from app.domain.schemas.ai import (  # noqa: E402
    AIModel,
    AIModelList,
    AIProvider,
    AIProviderCreate,
    AIProviderList,
    AIProviderUpdate,
    AISettings,
    AISettingsUpdate,
    AITask,
    AITaskCreate,
    AITaskList,
    ConsentRecord,
    ConsentRecordList,
    ConsentRequest,
    LocalModelStatus,
    PromptTemplate,
    PromptTemplateList,
    PromptTemplateUpdate,
    ProviderTestResult,
    RoutePreview,
    RoutingRule,
    RoutingRuleList,
    RoutingRuleUpdate,
    UsageRecord,
    UsageReport,
)
from app.domain.schemas.content import (  # noqa: E402
    ActivityTimeCheck,
    ApprovalRequest,
    AssessmentQuestion,
    AssessmentQuestionCreate,
    AssessmentQuestionList,
    AssessmentQuestionUpdate,
    ContentActivity,
    ContentActivityCreate,
    ContentActivityUpdate,
    ContentApproval,
    ContentCounts,
    ContentDaySummary,
    ContentExample,
    ContentExampleCreate,
    ContentExampleUpdate,
    ContentObjective,
    ContentObjectiveCreate,
    ContentObjectiveUpdate,
    ContentPackage,
    ContentPackageCreate,
    ContentPackageDetail,
    ContentPackageList,
    ContentPackageUpdate,
    ContentReference,
    ContentReferenceCreate,
    ContentReferenceList,
    ContentReferenceUpdate,
    ContentSection,
    ContentSectionCreate,
    ContentSectionUpdate,
    ContentSessionSummary,
    ContentVersion,
    ContentVersionList,
    GenerationJob,
    GenerationStartRequest,
    LearnerExport,
    LearnerMaterial,
    LearnerMaterialUpdate,
    ObjectiveComparison,
    PlanObjectiveView,
    QualityFinding,
    QualityReport,
    QualityResolveRequest,
    ReviewComment,
    ReviewCommentCreate,
    TopicContent,
    TopicContentUpdate,
    TrainerGuide,
    TrainerGuideUpdate,
    VersionComparison,
)
from app.domain.schemas.presentation import (  # noqa: E402
    Asset,
    AssetList,
    AssetUpdate,
    CardSpec,
    ChartSeries,
    ChartSpec,
    ColumnSpec,
    DiagramEdge,
    DiagramNode,
    DiagramSpec,
    ExportList,
    ExportRecord,
    ExportRequest,
    GenerateRequest,
    ImageRef,
    JobRecord,
    PlanRequest,
    Presentation,
    PresentationCreate,
    PresentationDetail,
    PresentationList,
    PresentationSettings,
    PresentationSummary,
    PresentationUpdate,
    RestoreRequest,
    Slide,
    SlideBody,
    SlideCreate,
    SlideElement,
    SlidePlan,
    SlidePlanItem,
    SlideReorder,
    SlideUpdate,
    TableSpec,
    Theme,
    ThemeCreate,
    ThemeList,
    ThemeTokens,
    ThemeUpdate,
    VersionList,
    VersionRecord,
)
from app.domain.schemas.project import (  # noqa: E402
    Project,
    ProjectCreate,
    ProjectList,
    ProjectUpdate,
)
from app.domain.schemas.quality import (  # noqa: E402
    GlossaryEntry,
    GlossaryEntryCreate,
    GlossaryEntryUpdate,
    GlossaryList,
    PresentationEditEvent,
    PresentationEditEventList,
    QualityApproval,
    QualityApprovalList,
    QualityApprovalRequest,
    QualityCategoryStatus,
    QualityDashboard,
    QualityException,
    QualityExceptionInput,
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
    QualitySlideChange,
    QualityVersionComparison,
)
from app.domain.schemas.quality import (  # noqa: E402
    QualityFinding as DeckQualityFinding,
)
from app.domain.schemas.training_plan import (  # noqa: E402
    LearningObjectiveCreate,
    LearningObjectiveUpdate,
    PlanAllocation,
    PlanRevisionList,
    ReorderPayload,
    SessionActivityCreate,
    SessionActivityUpdate,
    TopicCreate,
    TopicUpdate,
    TrainingDayCreate,
    TrainingDayUpdate,
    TrainingPlanCreate,
    TrainingPlanDetail,
    TrainingPlanList,
    TrainingPlanSummary,
    TrainingPlanUpdate,
    TrainingSessionCreate,
    TrainingSessionUpdate,
    ValidationReport,
)

SCHEMAS: dict[str, type] = {
    "project": Project,
    "project-create": ProjectCreate,
    "project-update": ProjectUpdate,
    "project-list": ProjectList,
    "error": ErrorResponse,
    "training-plan-detail": TrainingPlanDetail,
    "training-plan-list": TrainingPlanList,
    "training-plan-create": TrainingPlanCreate,
    "training-plan-update": TrainingPlanUpdate,
    "training-day-create": TrainingDayCreate,
    "training-day-update": TrainingDayUpdate,
    "training-session-create": TrainingSessionCreate,
    "training-session-update": TrainingSessionUpdate,
    "topic-create": TopicCreate,
    "topic-update": TopicUpdate,
    "learning-objective-create": LearningObjectiveCreate,
    "learning-objective-update": LearningObjectiveUpdate,
    "session-activity-create": SessionActivityCreate,
    "session-activity-update": SessionActivityUpdate,
    "plan-allocation": PlanAllocation,
    "validation-report": ValidationReport,
    "plan-revision-list": PlanRevisionList,
    "reorder-payload": ReorderPayload,
    "ai-generation-request": GenerationRequest,
    "ai-generation-result": GenerationResult,
    "ai-provider-config": ProviderConfig,
    "ai-provider-health": ProviderHealth,
    "ai-provider": AIProvider,
    "ai-provider-create": AIProviderCreate,
    "ai-provider-update": AIProviderUpdate,
    "ai-provider-list": AIProviderList,
    "ai-model": AIModel,
    "ai-model-list": AIModelList,
    "ai-settings": AISettings,
    "ai-settings-update": AISettingsUpdate,
    "ai-task": AITask,
    "ai-task-create": AITaskCreate,
    "ai-task-list": AITaskList,
    "ai-route-preview": RoutePreview,
    "ai-consent-record": ConsentRecord,
    "ai-consent-request": ConsentRequest,
    "ai-consent-record-list": ConsentRecordList,
    "ai-usage-record": UsageRecord,
    "ai-usage-report": UsageReport,
    "ai-routing-rule": RoutingRule,
    "ai-routing-rule-list": RoutingRuleList,
    "ai-routing-rule-update": RoutingRuleUpdate,
    "ai-prompt-template": PromptTemplate,
    "ai-prompt-template-list": PromptTemplateList,
    "ai-prompt-template-update": PromptTemplateUpdate,
    "ai-local-model-status": LocalModelStatus,
    "ai-provider-test-result": ProviderTestResult,
    "content-package": ContentPackage,
    "content-package-create": ContentPackageCreate,
    "content-package-update": ContentPackageUpdate,
    "content-package-detail": ContentPackageDetail,
    "content-package-list": ContentPackageList,
    "topic-content": TopicContent,
    "topic-content-update": TopicContentUpdate,
    "content-section": ContentSection,
    "content-section-create": ContentSectionCreate,
    "content-section-update": ContentSectionUpdate,
    "content-objective": ContentObjective,
    "content-objective-create": ContentObjectiveCreate,
    "content-objective-update": ContentObjectiveUpdate,
    "objective-comparison": ObjectiveComparison,
    "content-example": ContentExample,
    "content-example-create": ContentExampleCreate,
    "content-example-update": ContentExampleUpdate,
    "content-activity": ContentActivity,
    "content-activity-create": ContentActivityCreate,
    "content-activity-update": ContentActivityUpdate,
    "activity-time-check": ActivityTimeCheck,
    "assessment-question": AssessmentQuestion,
    "assessment-question-create": AssessmentQuestionCreate,
    "assessment-question-update": AssessmentQuestionUpdate,
    "assessment-question-list": AssessmentQuestionList,
    "trainer-guide": TrainerGuide,
    "trainer-guide-update": TrainerGuideUpdate,
    "learner-material": LearnerMaterial,
    "learner-material-update": LearnerMaterialUpdate,
    "learner-export": LearnerExport,
    "content-reference": ContentReference,
    "content-reference-create": ContentReferenceCreate,
    "content-reference-update": ContentReferenceUpdate,
    "content-reference-list": ContentReferenceList,
    "quality-report": QualityReport,
    "quality-resolve-request": QualityResolveRequest,
    "content-version": ContentVersion,
    "content-version-list": ContentVersionList,
    "version-comparison": VersionComparison,
    "content-approval": ContentApproval,
    "approval-request": ApprovalRequest,
    "review-comment": ReviewComment,
    "review-comment-create": ReviewCommentCreate,
    "generation-job": GenerationJob,
    "generation-start-request": GenerationStartRequest,
    "content-counts": ContentCounts,
    "content-day-summary": ContentDaySummary,
    "content-session-summary": ContentSessionSummary,
    "training-plan-summary": TrainingPlanSummary,
    "quality-finding": QualityFinding,
    "plan-objective-view": PlanObjectiveView,
    "presentation": Presentation,
    "presentation-create": PresentationCreate,
    "presentation-update": PresentationUpdate,
    "presentation-detail": PresentationDetail,
    "presentation-list": PresentationList,
    "presentation-summary": PresentationSummary,
    "presentation-settings": PresentationSettings,
    "presentation-theme": Theme,
    "presentation-theme-create": ThemeCreate,
    "presentation-theme-update": ThemeUpdate,
    "presentation-theme-list": ThemeList,
    "presentation-theme-tokens": ThemeTokens,
    "slide": Slide,
    "slide-body": SlideBody,
    "slide-create": SlideCreate,
    "slide-update": SlideUpdate,
    "slide-element": SlideElement,
    "slide-plan": SlidePlan,
    "slide-plan-item": SlidePlanItem,
    "slide-reorder": SlideReorder,
    "slide-table": TableSpec,
    "slide-chart": ChartSpec,
    "slide-chart-series": ChartSeries,
    "slide-diagram": DiagramSpec,
    "slide-diagram-node": DiagramNode,
    "slide-diagram-edge": DiagramEdge,
    "slide-column": ColumnSpec,
    "slide-card": CardSpec,
    "slide-image": ImageRef,
    "presentation-plan-request": PlanRequest,
    "presentation-generate-request": GenerateRequest,
    "presentation-asset": Asset,
    "presentation-asset-list": AssetList,
    "presentation-asset-update": AssetUpdate,
    "presentation-export": ExportRecord,
    "presentation-export-list": ExportList,
    "presentation-export-request": ExportRequest,
    "presentation-version": VersionRecord,
    "presentation-version-list": VersionList,
    "presentation-restore-request": RestoreRequest,
    "presentation-job": JobRecord,
    "quality-rules": QualityRules,
    "quality-settings": QualitySettings,
    "quality-settings-update": QualitySettingsUpdate,
    "quality-review-request": QualityReviewRequest,
    "quality-review-run": QualityReviewRun,
    "quality-review-run-list": QualityReviewRunList,
    "presentation-quality-finding": DeckQualityFinding,
    "presentation-quality-finding-update": QualityFindingUpdate,
    "presentation-quality-finding-event": QualityFindingEvent,
    "presentation-quality-finding-list": QualityFindingList,
    "quality-category-status": QualityCategoryStatus,
    "quality-dashboard": QualityDashboard,
    "quality-readiness": QualityReadiness,
    "quality-exception-input": QualityExceptionInput,
    "quality-approval-request": QualityApprovalRequest,
    "quality-exception": QualityException,
    "quality-approval": QualityApproval,
    "quality-approval-list": QualityApprovalList,
    "glossary-entry": GlossaryEntry,
    "glossary-entry-create": GlossaryEntryCreate,
    "glossary-entry-update": GlossaryEntryUpdate,
    "glossary-list": GlossaryList,
    "presentation-quality-report-record": QualityReportRecord,
    "presentation-quality-report-list": QualityReportList,
    "presentation-quality-report-preview": QualityReportPreview,
    "presentation-edit-event": PresentationEditEvent,
    "presentation-edit-event-list": PresentationEditEventList,
    "quality-slide-change": QualitySlideChange,
    "quality-version-comparison": QualityVersionComparison,
}


def _strip_nested_titles(node: object) -> object:
    """Drop per-field ``title`` annotations so the TS generator inlines primitives
    instead of creating one alias per property.

    Property names are preserved: keys inside ``properties``/``$defs`` maps are
    names, not annotations, so a field literally called ``title`` survives.
    """
    if isinstance(node, dict):
        result: dict[str, object] = {}
        for key, value in node.items():
            if key in ("properties", "$defs") and isinstance(value, dict):
                result[key] = {name: _strip_nested_titles(sub) for name, sub in value.items()}
                continue
            if key == "title":
                continue
            result[key] = _strip_nested_titles(value)
        return result
    if isinstance(node, list):
        return [_strip_nested_titles(item) for item in node]
    return node


def _allow_freeform_objects(node: object) -> object:
    """Mark ``dict[str, Any]``-style objects as open so generated types are
    index signatures instead of ``{}``."""
    if isinstance(node, dict):
        result = {key: _allow_freeform_objects(value) for key, value in node.items()}
        if (
            result.get("type") == "object"
            and "properties" not in result
            and "additionalProperties" not in result
        ):
            result["additionalProperties"] = True
        return result
    if isinstance(node, list):
        return [_allow_freeform_objects(item) for item in node]
    return node


def export(output_dir: Path = OUTPUT_DIR) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for name, model in SCHEMAS.items():
        schema = model.model_json_schema(mode="serialization")
        root_title = schema.get("title", model.__name__)
        schema = _allow_freeform_objects(_strip_nested_titles(schema))
        schema["title"] = root_title
        schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
        schema["$id"] = f"https://ai-presentation-studio.local/schemas/{name}.schema.json"
        path = output_dir / f"{name}.schema.json"
        path.write_text(
            json.dumps(schema, indent=2, ensure_ascii=False, sort_keys=False) + "\n",
            encoding="utf-8",
        )
        written.append(path)
    return written


if __name__ == "__main__":
    for written_path in export():
        print(f"wrote {written_path.relative_to(REPO_ROOT)}")
