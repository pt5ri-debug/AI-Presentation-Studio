"""Typed contracts for the content and trainer engine (Phase 4).

A content package belongs to exactly one approved training plan; topics, guides
and materials reference the Phase 2 ids directly instead of duplicating the plan
tree. Request models forbid unknown fields so a stray key cannot reach a table.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

ContentStatus = Literal[
    "draft",
    "generating",
    "generated",
    "under_review",
    "revision_required",
    "approved",
    "archived",
]
ApprovalStatus = Literal["pending", "approved", "rejected", "revision_required"]
ContentDepth = Literal["concise", "standard", "detailed", "comprehensive"]
ContentLanguage = Literal["en", "ar", "mixed"]
TrainingLevel = Literal["beginner", "intermediate", "advanced", "expert"]
BloomLevel = Literal["remember", "understand", "apply", "analyze", "evaluate", "create"]
Priority = Literal["low", "normal", "high", "critical"]
ContentItemStatus = Literal["draft", "generated", "edited", "approved"]
Origin = Literal["ai", "manual"]
ObjectiveStatus = Literal["proposed", "approved", "rejected"]
ExampleClassification = Literal["hypothetical", "user_provided", "source_supported"]
ActivityKind = Literal[
    "individual_exercise",
    "group_activity",
    "workshop",
    "practical_demonstration",
    "role_play",
    "case_study_discussion",
    "problem_solving",
    "review",
]
ActivityFormat = Literal["individual", "group"]
QuestionKind = Literal[
    "multiple_choice",
    "true_false",
    "short_answer",
    "technical",
    "practical",
    "case_study",
    "scenario",
    "knowledge_check",
    "final_assessment",
]
ReferenceSourceType = Literal[
    "book", "article", "standard", "website", "documentation", "video", "other"
]
VerificationStatus = Literal["verified", "user_provided", "ai_generated", "unverified"]
QualityLevel = Literal["error", "warning", "suggestion", "passed"]
GenerationScope = Literal[
    "program",
    "day",
    "session",
    "topic",
    "section",
    "guide",
    "learner_materials",
    "assessment",
    "objectives",
]
JobStatus = Literal["queued", "running", "completed", "failed", "cancelled"]
Visibility = Literal["trainer", "learner", "both"]
ApprovalDecision = Literal["approved", "rejected", "revision_required"]

MAX_TITLE = 200
MAX_TEXT = 20000
MAX_SHORT = 500
MAX_URL = 500
MAX_ITEMS = 200


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


# --------------------------------------------------------------------- package
class ContentPackageBase(StrictModel):
    title: str = Field(min_length=1, max_length=MAX_TITLE)
    description: str = Field(default="", max_length=MAX_TEXT)
    language: ContentLanguage = "en"
    training_level: TrainingLevel = "intermediate"
    target_audience: str = Field(default="", max_length=MAX_SHORT)
    content_depth: ContentDepth = "comprehensive"


class ContentPackageCreate(StrictModel):
    plan_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    title: str | None = Field(default=None, min_length=1, max_length=MAX_TITLE)
    description: str | None = Field(default=None, max_length=MAX_TEXT)
    language: ContentLanguage | None = None
    training_level: TrainingLevel | None = None
    target_audience: str | None = Field(default=None, max_length=MAX_SHORT)
    content_depth: ContentDepth | None = None


class ContentPackageUpdate(StrictModel):
    title: str | None = Field(default=None, min_length=1, max_length=MAX_TITLE)
    description: str | None = Field(default=None, max_length=MAX_TEXT)
    language: ContentLanguage | None = None
    training_level: TrainingLevel | None = None
    target_audience: str | None = Field(default=None, max_length=MAX_SHORT)
    content_depth: ContentDepth | None = None


class ContentPackage(ContentPackageBase):
    id: str
    project_id: str
    plan_id: str
    status: ContentStatus
    approval_status: ApprovalStatus
    current_version: int
    last_generated_at: datetime | None = None
    archived_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class TopicContentSummary(StrictModel):
    topic_id: str
    title: str
    depth: ContentDepth
    has_content: bool
    manually_edited: bool
    objective_count: int = 0
    example_count: int = 0


class ContentSessionSummary(StrictModel):
    id: str
    day_id: str
    day_number: int
    title: str
    session_type: str
    duration_minutes: int = 0
    topics: list[TopicContentSummary] = Field(default_factory=list)
    has_trainer_guide: bool = False
    has_learner_material: bool = False
    activity_count: int = 0
    activity_minutes: int = 0
    question_count: int = 0
    overallocated_minutes: int = 0


class ContentDaySummary(StrictModel):
    id: str
    day_number: int
    start_time: str
    end_time: str
    sessions: list[ContentSessionSummary] = Field(default_factory=list)


class ContentCounts(StrictModel):
    topics_total: int = 0
    topics_with_content: int = 0
    examples: int = 0
    activities: int = 0
    questions: int = 0
    references: int = 0
    trainer_guides: int = 0
    learner_materials: int = 0
    errors: int = 0
    warnings: int = 0


class ContentPackageDetail(ContentPackage):
    days: list[ContentDaySummary] = Field(default_factory=list)
    counts: ContentCounts = Field(default_factory=ContentCounts)


class ContentPackageList(StrictModel):
    items: list[ContentPackage]
    total: int = Field(ge=0)


# ---------------------------------------------------------------- topic content
class TopicContentBase(StrictModel):
    title: str = Field(min_length=1, max_length=MAX_TITLE)
    introduction: str = Field(default="", max_length=MAX_TEXT)
    prerequisites: str = Field(default="", max_length=MAX_TEXT)
    key_concepts: list[str] = Field(default_factory=list, max_length=MAX_ITEMS)
    detailed_explanation: str = Field(default="", max_length=MAX_TEXT)
    procedures: list[str] = Field(default_factory=list, max_length=MAX_ITEMS)
    common_mistakes: list[str] = Field(default_factory=list, max_length=MAX_ITEMS)
    best_practices: list[str] = Field(default_factory=list, max_length=MAX_ITEMS)
    discussion_questions: list[str] = Field(default_factory=list, max_length=MAX_ITEMS)
    key_takeaways: list[str] = Field(default_factory=list, max_length=MAX_ITEMS)
    summary: str = Field(default="", max_length=MAX_TEXT)
    depth: ContentDepth = "comprehensive"


class TopicContentUpdate(StrictModel):
    title: str | None = Field(default=None, min_length=1, max_length=MAX_TITLE)
    introduction: str | None = Field(default=None, max_length=MAX_TEXT)
    prerequisites: str | None = Field(default=None, max_length=MAX_TEXT)
    key_concepts: list[str] | None = Field(default=None, max_length=MAX_ITEMS)
    detailed_explanation: str | None = Field(default=None, max_length=MAX_TEXT)
    procedures: list[str] | None = Field(default=None, max_length=MAX_ITEMS)
    common_mistakes: list[str] | None = Field(default=None, max_length=MAX_ITEMS)
    best_practices: list[str] | None = Field(default=None, max_length=MAX_ITEMS)
    discussion_questions: list[str] | None = Field(default=None, max_length=MAX_ITEMS)
    key_takeaways: list[str] | None = Field(default=None, max_length=MAX_ITEMS)
    summary: str | None = Field(default=None, max_length=MAX_TEXT)
    depth: ContentDepth | None = None


class ContentSection(StrictModel):
    id: str
    topic_content_id: str
    section_type: str
    heading: str
    body: str
    position: int
    origin: Origin
    manually_edited: bool
    created_at: datetime
    updated_at: datetime


class ContentSectionCreate(StrictModel):
    heading: str = Field(min_length=1, max_length=MAX_TITLE)
    body: str = Field(default="", max_length=MAX_TEXT)
    section_type: str = Field(default="custom", max_length=60)
    position: int | None = Field(default=None, ge=0)


class ContentSectionUpdate(StrictModel):
    heading: str | None = Field(default=None, min_length=1, max_length=MAX_TITLE)
    body: str | None = Field(default=None, max_length=MAX_TEXT)
    section_type: str | None = Field(default=None, max_length=60)
    position: int | None = Field(default=None, ge=0)


class TopicContent(TopicContentBase):
    id: str
    package_id: str
    topic_id: str
    status: ContentItemStatus
    origin: Origin
    manually_edited: bool
    version: int
    ai_task_id: str | None = None
    sections: list[ContentSection] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


# ------------------------------------------------------------------- objectives
class ContentObjectiveBase(StrictModel):
    description: str = Field(min_length=1, max_length=MAX_SHORT)
    measurable_action: str = Field(default="", max_length=MAX_SHORT)
    bloom_level: BloomLevel = "understand"
    assessment_method: str = Field(default="", max_length=MAX_SHORT)
    priority: Priority = "normal"
    status: ObjectiveStatus = "proposed"


class ContentObjectiveCreate(ContentObjectiveBase):
    topic_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    source_objective_id: str | None = Field(default=None, max_length=64)
    position: int | None = Field(default=None, ge=0)


class ContentObjectiveUpdate(StrictModel):
    description: str | None = Field(default=None, min_length=1, max_length=MAX_SHORT)
    measurable_action: str | None = Field(default=None, max_length=MAX_SHORT)
    bloom_level: BloomLevel | None = None
    assessment_method: str | None = Field(default=None, max_length=MAX_SHORT)
    priority: Priority | None = None
    status: ObjectiveStatus | None = None
    position: int | None = Field(default=None, ge=0)


class PlanObjectiveView(StrictModel):
    id: str
    topic_id: str
    description: str
    measurable_outcome: str = ""
    bloom_level: BloomLevel
    assessment_method: str = ""
    priority: Priority


class ContentObjective(ContentObjectiveBase):
    id: str
    package_id: str
    topic_id: str
    source_objective_id: str | None = None
    position: int
    created_at: datetime
    updated_at: datetime


class ObjectiveComparison(StrictModel):
    topic_id: str
    existing: list[PlanObjectiveView] = Field(default_factory=list)
    proposed: list[ContentObjective] = Field(default_factory=list)


# --------------------------------------------------------------------- examples
class ContentExampleBase(StrictModel):
    title: str = Field(min_length=1, max_length=MAX_TITLE)
    description: str = Field(default="", max_length=MAX_TEXT)
    classification: ExampleClassification = "hypothetical"
    difficulty: TrainingLevel = "intermediate"
    objective_id: str | None = Field(default=None, max_length=64)
    scenario: str = Field(default="", max_length=MAX_TEXT)
    required_information: str = Field(default="", max_length=MAX_TEXT)
    tasks: list[str] = Field(default_factory=list, max_length=MAX_ITEMS)
    expected_answer: str = Field(default="", max_length=MAX_TEXT)
    explanation: str = Field(default="", max_length=MAX_TEXT)
    reference_ids: list[str] = Field(default_factory=list, max_length=MAX_ITEMS)


class ContentExampleCreate(ContentExampleBase):
    topic_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    position: int | None = Field(default=None, ge=0)


class ContentExampleUpdate(StrictModel):
    title: str | None = Field(default=None, min_length=1, max_length=MAX_TITLE)
    description: str | None = Field(default=None, max_length=MAX_TEXT)
    classification: ExampleClassification | None = None
    difficulty: TrainingLevel | None = None
    objective_id: str | None = Field(default=None, max_length=64)
    scenario: str | None = Field(default=None, max_length=MAX_TEXT)
    required_information: str | None = Field(default=None, max_length=MAX_TEXT)
    tasks: list[str] | None = Field(default=None, max_length=MAX_ITEMS)
    expected_answer: str | None = Field(default=None, max_length=MAX_TEXT)
    explanation: str | None = Field(default=None, max_length=MAX_TEXT)
    reference_ids: list[str] | None = Field(default=None, max_length=MAX_ITEMS)
    position: int | None = Field(default=None, ge=0)


class ContentExample(ContentExampleBase):
    id: str
    package_id: str
    topic_id: str
    position: int
    created_at: datetime
    updated_at: datetime


# ------------------------------------------------------------------- activities
class ContentActivityBase(StrictModel):
    kind: ActivityKind = "individual_exercise"
    title: str = Field(min_length=1, max_length=MAX_TITLE)
    purpose: str = Field(default="", max_length=MAX_TEXT)
    instructions: str = Field(default="", max_length=MAX_TEXT)
    materials: list[str] = Field(default_factory=list, max_length=MAX_ITEMS)
    duration_minutes: int = Field(default=0, ge=0, le=6000)
    format: ActivityFormat = "individual"
    group_size: str = Field(default="", max_length=60)
    expected_output: str = Field(default="", max_length=MAX_TEXT)
    evaluation_criteria: str = Field(default="", max_length=MAX_TEXT)
    objective_ids: list[str] = Field(default_factory=list, max_length=MAX_ITEMS)
    trainer_instructions: str = Field(default="", max_length=MAX_TEXT)

    @model_validator(mode="after")
    def _group_size_required(self) -> ContentActivityBase:
        if self.format == "group" and not self.group_size.strip():
            raise ValueError("group_size is required for group activities")
        return self


class ContentActivityCreate(ContentActivityBase):
    session_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    topic_id: str | None = Field(default=None, pattern=r"^[0-9a-f]{32}$")
    position: int | None = Field(default=None, ge=0)


class ContentActivityUpdate(StrictModel):
    kind: ActivityKind | None = None
    title: str | None = Field(default=None, min_length=1, max_length=MAX_TITLE)
    purpose: str | None = Field(default=None, max_length=MAX_TEXT)
    instructions: str | None = Field(default=None, max_length=MAX_TEXT)
    materials: list[str] | None = Field(default=None, max_length=MAX_ITEMS)
    duration_minutes: int | None = Field(default=None, ge=0, le=6000)
    format: ActivityFormat | None = None
    group_size: str | None = Field(default=None, max_length=60)
    expected_output: str | None = Field(default=None, max_length=MAX_TEXT)
    evaluation_criteria: str | None = Field(default=None, max_length=MAX_TEXT)
    objective_ids: list[str] | None = Field(default=None, max_length=MAX_ITEMS)
    trainer_instructions: str | None = Field(default=None, max_length=MAX_TEXT)
    position: int | None = Field(default=None, ge=0)


class ContentActivity(ContentActivityBase):
    id: str
    package_id: str
    session_id: str
    topic_id: str | None = None
    position: int
    created_at: datetime
    updated_at: datetime


class ActivityTimeCheck(StrictModel):
    session_id: str
    session_minutes: int
    activity_minutes: int
    overallocated: bool
    overallocated_minutes: int = 0


# ------------------------------------------------------------------ assessment
class AssessmentOptionInput(StrictModel):
    text: str = Field(min_length=1, max_length=1000)
    is_correct: bool = False
    position: int | None = Field(default=None, ge=0)


class AssessmentOption(StrictModel):
    id: str
    question_id: str
    text: str
    is_correct: bool
    position: int


class RubricCriterion(StrictModel):
    criterion: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=1000)
    points: float = Field(default=0, ge=0, le=100)


class AssessmentQuestionBase(StrictModel):
    kind: QuestionKind = "knowledge_check"
    text: str = Field(min_length=1, max_length=4000)
    correct_answer: str = Field(default="", max_length=MAX_TEXT)
    explanation: str = Field(default="", max_length=MAX_TEXT)
    difficulty: TrainingLevel = "intermediate"
    points: float = Field(default=1, ge=0, le=1000)
    rubric: list[RubricCriterion] = Field(default_factory=list, max_length=50)
    learner_visible: bool = False


class AssessmentQuestionCreate(AssessmentQuestionBase):
    session_id: str | None = Field(default=None, pattern=r"^[0-9a-f]{32}$")
    topic_id: str | None = Field(default=None, pattern=r"^[0-9a-f]{32}$")
    objective_id: str | None = Field(default=None, max_length=64)
    options: list[AssessmentOptionInput] = Field(default_factory=list, max_length=12)
    position: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def _choice_needs_options(self) -> AssessmentQuestionCreate:
        if self.kind in ("multiple_choice", "true_false") and not self.options:
            raise ValueError("choice questions need at least two options")
        if self.kind == "multiple_choice" and len(self.options) < 2:
            raise ValueError("multiple_choice needs at least two options")
        if self.kind == "true_false" and len(self.options) != 2:
            raise ValueError("true_false needs exactly two options")
        if self.kind in ("multiple_choice", "true_false") and (
            sum(1 for option in self.options if option.is_correct) != 1
        ):
            raise ValueError("exactly one option must be correct")
        return self


class AssessmentQuestionUpdate(StrictModel):
    kind: QuestionKind | None = None
    text: str | None = Field(default=None, min_length=1, max_length=4000)
    correct_answer: str | None = Field(default=None, max_length=MAX_TEXT)
    explanation: str | None = Field(default=None, max_length=MAX_TEXT)
    difficulty: TrainingLevel | None = None
    points: float | None = Field(default=None, ge=0, le=1000)
    rubric: list[RubricCriterion] | None = Field(default=None, max_length=50)
    learner_visible: bool | None = None
    objective_id: str | None = Field(default=None, max_length=64)
    options: list[AssessmentOptionInput] | None = Field(default=None, max_length=12)
    position: int | None = Field(default=None, ge=0)


class AssessmentQuestion(AssessmentQuestionBase):
    id: str
    package_id: str
    session_id: str | None = None
    topic_id: str | None = None
    objective_id: str | None = None
    position: int
    options: list[AssessmentOption] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class AssessmentQuestionList(StrictModel):
    items: list[AssessmentQuestion]
    total: int = Field(ge=0)
    learner_safe: bool = True


# ---------------------------------------------------------------- trainer guide
class SequenceItem(StrictModel):
    minutes: int = Field(default=0, ge=0, le=6000)
    activity: str = Field(min_length=1, max_length=300)
    notes: str = Field(default="", max_length=1000)


class TrainerGuideBase(StrictModel):
    preparation: str = Field(default="", max_length=MAX_TEXT)
    materials: list[str] = Field(default_factory=list, max_length=MAX_ITEMS)
    opening: str = Field(default="", max_length=MAX_TEXT)
    sequence: list[SequenceItem] = Field(default_factory=list, max_length=100)
    key_points: list[str] = Field(default_factory=list, max_length=MAX_ITEMS)
    suggested_explanations: list[str] = Field(default_factory=list, max_length=MAX_ITEMS)
    questions: list[str] = Field(default_factory=list, max_length=MAX_ITEMS)
    expected_responses: list[str] = Field(default_factory=list, max_length=MAX_ITEMS)
    misconceptions: list[str] = Field(default_factory=list, max_length=MAX_ITEMS)
    demonstration: str = Field(default="", max_length=MAX_TEXT)
    facilitation: str = Field(default="", max_length=MAX_TEXT)
    time_management: str = Field(default="", max_length=MAX_TEXT)
    transitions: list[str] = Field(default_factory=list, max_length=MAX_ITEMS)
    knowledge_checks: list[str] = Field(default_factory=list, max_length=MAX_ITEMS)
    closing: str = Field(default="", max_length=MAX_TEXT)


class TrainerGuideUpdate(StrictModel):
    preparation: str | None = Field(default=None, max_length=MAX_TEXT)
    materials: list[str] | None = Field(default=None, max_length=MAX_ITEMS)
    opening: str | None = Field(default=None, max_length=MAX_TEXT)
    sequence: list[SequenceItem] | None = Field(default=None, max_length=100)
    key_points: list[str] | None = Field(default=None, max_length=MAX_ITEMS)
    suggested_explanations: list[str] | None = Field(default=None, max_length=MAX_ITEMS)
    questions: list[str] | None = Field(default=None, max_length=MAX_ITEMS)
    expected_responses: list[str] | None = Field(default=None, max_length=MAX_ITEMS)
    misconceptions: list[str] | None = Field(default=None, max_length=MAX_ITEMS)
    demonstration: str | None = Field(default=None, max_length=MAX_TEXT)
    facilitation: str | None = Field(default=None, max_length=MAX_TEXT)
    time_management: str | None = Field(default=None, max_length=MAX_TEXT)
    transitions: list[str] | None = Field(default=None, max_length=MAX_ITEMS)
    knowledge_checks: list[str] | None = Field(default=None, max_length=MAX_ITEMS)
    closing: str | None = Field(default=None, max_length=MAX_TEXT)


class TrainerGuide(TrainerGuideBase):
    id: str
    package_id: str
    session_id: str
    planned_minutes: int
    status: ContentItemStatus
    origin: Origin
    manually_edited: bool
    sequence_minutes: int = 0
    fits_session: bool = True
    created_at: datetime
    updated_at: datetime


# ------------------------------------------------------------- learner material
class LearnerMaterialBase(StrictModel):
    notes: str = Field(default="", max_length=MAX_TEXT)
    summaries: list[str] = Field(default_factory=list, max_length=MAX_ITEMS)
    definitions: list[str] = Field(default_factory=list, max_length=MAX_ITEMS)
    examples: list[str] = Field(default_factory=list, max_length=MAX_ITEMS)
    exercises: list[str] = Field(default_factory=list, max_length=MAX_ITEMS)
    reference_list: list[str] = Field(default_factory=list, max_length=MAX_ITEMS)
    practice_questions: list[str] = Field(default_factory=list, max_length=MAX_ITEMS)
    note_areas: str = Field(default="", max_length=MAX_TEXT)
    visibility: Visibility = "learner"
    include_answers: bool = False


class LearnerMaterialUpdate(StrictModel):
    notes: str | None = Field(default=None, max_length=MAX_TEXT)
    summaries: list[str] | None = Field(default=None, max_length=MAX_ITEMS)
    definitions: list[str] | None = Field(default=None, max_length=MAX_ITEMS)
    examples: list[str] | None = Field(default=None, max_length=MAX_ITEMS)
    exercises: list[str] | None = Field(default=None, max_length=MAX_ITEMS)
    reference_list: list[str] | None = Field(default=None, max_length=MAX_ITEMS)
    practice_questions: list[str] | None = Field(default=None, max_length=MAX_ITEMS)
    note_areas: str | None = Field(default=None, max_length=MAX_TEXT)
    visibility: Visibility | None = None
    include_answers: bool | None = None


class LearnerMaterial(LearnerMaterialBase):
    id: str
    package_id: str
    session_id: str
    status: ContentItemStatus
    origin: Origin
    manually_edited: bool
    created_at: datetime
    updated_at: datetime


class LearnerExport(StrictModel):
    """What Phase 5 receives: learner-visible content only."""

    package_id: str
    session_id: str
    material: LearnerMaterial
    questions: list[AssessmentQuestion] = Field(default_factory=list)
    excluded_question_count: int = 0


# ------------------------------------------------------------------ references
class ContentReferenceBase(StrictModel):
    title: str = Field(min_length=1, max_length=300)
    author: str = Field(default="", max_length=300)
    publisher: str = Field(default="", max_length=300)
    publication_date: str = Field(default="", max_length=60)
    url: str = Field(default="", max_length=MAX_URL)
    access_date: str = Field(default="", max_length=60)
    source_type: ReferenceSourceType = "other"
    related_section: str = Field(default="", max_length=200)
    notes: str = Field(default="", max_length=2000)
    verification_status: VerificationStatus = "unverified"


class ContentReferenceCreate(ContentReferenceBase):
    topic_id: str | None = Field(default=None, pattern=r"^[0-9a-f]{32}$")
    position: int | None = Field(default=None, ge=0)


class ContentReferenceUpdate(StrictModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    author: str | None = Field(default=None, max_length=300)
    publisher: str | None = Field(default=None, max_length=300)
    publication_date: str | None = Field(default=None, max_length=60)
    url: str | None = Field(default=None, max_length=MAX_URL)
    access_date: str | None = Field(default=None, max_length=60)
    source_type: ReferenceSourceType | None = None
    related_section: str | None = Field(default=None, max_length=200)
    notes: str | None = Field(default=None, max_length=2000)
    verification_status: VerificationStatus | None = None
    topic_id: str | None = Field(default=None, pattern=r"^[0-9a-f]{32}$")
    position: int | None = Field(default=None, ge=0)


class ContentReference(ContentReferenceBase):
    id: str
    package_id: str
    topic_id: str | None = None
    position: int
    created_at: datetime
    updated_at: datetime


class ContentReferenceList(StrictModel):
    items: list[ContentReference]
    total: int = Field(ge=0)
    unverified_count: int = 0


# --------------------------------------------------------------------- quality
class QualityFinding(StrictModel):
    id: str
    package_id: str
    run_id: str
    level: QualityLevel
    code: str
    message: str
    target_type: str = "package"
    target_id: str | None = None
    reason: str = ""
    suggestion: str = ""
    resolved: bool = False
    resolved_at: datetime | None = None
    created_at: datetime


class QualityReport(StrictModel):
    package_id: str
    run_id: str
    level: Literal["valid", "warning", "error"]
    findings: list[QualityFinding] = Field(default_factory=list)
    error_count: int = 0
    warning_count: int = 0
    suggestion_count: int = 0
    passed_count: int = 0
    blocking: bool = False


# -------------------------------------------------------------------- versions
class ContentVersion(StrictModel):
    id: str
    package_id: str
    version: int
    scope: str
    scope_id: str | None = None
    change_summary: str
    created_by: str
    created_at: datetime


class ContentVersionList(StrictModel):
    items: list[ContentVersion]
    total: int = Field(ge=0)


class VersionComparison(StrictModel):
    from_version: int
    to_version: int
    changed: list[str] = Field(default_factory=list)
    added: list[str] = Field(default_factory=list)
    removed: list[str] = Field(default_factory=list)


class RestoreRequest(StrictModel):
    version: int = Field(ge=1)


# ------------------------------------------------------------------- approvals
class ApprovalRequest(StrictModel):
    decision: ApprovalDecision = "approved"
    notes: str = Field(default="", max_length=4000)
    actor: str = Field(default="user", max_length=120)
    resolve_errors: bool = False


class ContentApproval(StrictModel):
    id: str
    package_id: str
    version: int
    decision: ApprovalDecision
    actor: str
    notes: str
    created_at: datetime


class ReviewCommentCreate(StrictModel):
    body: str = Field(min_length=1, max_length=4000)
    target_type: str = Field(default="package", max_length=40)
    target_id: str | None = Field(default=None, max_length=64)
    author: str = Field(default="user", max_length=120)


class ReviewComment(StrictModel):
    id: str
    package_id: str
    target_type: str
    target_id: str | None = None
    body: str
    author: str
    resolved: bool
    created_at: datetime
    resolved_at: datetime | None = None


# ------------------------------------------------------------------ generation
class GenerationStartRequest(StrictModel):
    scope: GenerationScope = "session"
    scope_id: str | None = Field(default=None, max_length=64)
    depth: ContentDepth | None = None
    regenerate_sections: list[str] = Field(default_factory=list, max_length=50)
    force: bool = False
    mode: Literal["local_only", "cloud_only", "hybrid", "manual"] | None = None
    provider_id: str | None = Field(default=None, max_length=64)
    model: str | None = Field(default=None, max_length=200)

    @model_validator(mode="after")
    def _scope_needs_id(self) -> GenerationStartRequest:
        if (
            self.scope
            in (
                "day",
                "session",
                "topic",
                "section",
                "guide",
                "learner_materials",
            )
            and not self.scope_id
        ):
            raise ValueError("scope_id is required for this scope")
        return self


class GenerationJob(StrictModel):
    id: str
    package_id: str
    scope: GenerationScope
    scope_id: str | None = None
    depth: ContentDepth
    status: JobStatus
    progress: int
    message: str
    options: dict[str, object] = Field(default_factory=dict)
    ai_task_id: str | None = None
    result_summary: str = ""
    error_code: str | None = None
    error_message: str | None = None
    created_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None
    updated_at: datetime


class GenerationJobList(StrictModel):
    items: list[GenerationJob]
    total: int = Field(ge=0)


class QualityResolveRequest(StrictModel):
    resolved: bool = True
