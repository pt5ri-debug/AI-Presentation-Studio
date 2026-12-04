"""Validated contracts for the multi-day training planner.

Durations are integer minutes everywhere; wall-clock values stay ``HH:MM``
strings so the renderer can display them unchanged in either language.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

TIME_PATTERN = r"^([01][0-9]|2[0-3]):[0-5][0-9]$"
TimeString = Annotated[str, Field(pattern=TIME_PATTERN)]

TrainingLevel = Literal["beginner", "intermediate", "advanced", "expert"]
TrainingLanguage = Literal["en", "ar", "mixed"]
PlanStatus = Literal["draft", "under_review", "approved"]
SessionType = Literal[
    "lecture",
    "practical_demonstration",
    "workshop",
    "case_study",
    "group_discussion",
    "assessment",
    "review",
    "break",
]
BloomLevel = Literal["remember", "understand", "apply", "analyze", "evaluate", "create"]
Priority = Literal["low", "normal", "high", "critical"]
CompletionStatus = Literal["not_started", "in_progress", "complete"]
ActivityKind = Literal["lecture", "practical", "discussion", "assessment", "break"]
ValidationLevel = Literal["valid", "warning", "error"]

MAX_TITLE = 200
MAX_TEXT = 4000
MAX_OBJECTIVE = 500
MAX_DAYS = 60
MAX_DEPTH = 6


def _check_range(start: str, end: str) -> None:
    if end <= start:
        raise ValueError("end_time must be later than start_time")


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class TrainingPlanBase(StrictModel):
    title: str = Field(min_length=1, max_length=MAX_TITLE)
    main_subject: str = Field(default="", max_length=MAX_TITLE)
    description: str = Field(default="", max_length=MAX_TEXT)
    target_audience: str = Field(default="", max_length=MAX_OBJECTIVE)
    training_level: TrainingLevel = "intermediate"
    training_language: TrainingLanguage = "en"
    total_training_days: int = Field(default=1, ge=1, le=MAX_DAYS)
    daily_training_hours: float = Field(default=6, gt=0, le=24)
    prerequisites: str = Field(default="", max_length=MAX_TEXT)
    expected_outcomes: str = Field(default="", max_length=MAX_TEXT)


class TrainingPlanCreate(TrainingPlanBase):
    """Payload for a new plan; the parent project comes from the URL."""


class TrainingPlanUpdate(StrictModel):
    """Partial update. ``expected_revision`` enables optimistic concurrency."""

    title: str | None = Field(default=None, min_length=1, max_length=MAX_TITLE)
    main_subject: str | None = Field(default=None, max_length=MAX_TITLE)
    description: str | None = Field(default=None, max_length=MAX_TEXT)
    target_audience: str | None = Field(default=None, max_length=MAX_OBJECTIVE)
    training_level: TrainingLevel | None = None
    training_language: TrainingLanguage | None = None
    total_training_days: int | None = Field(default=None, ge=1, le=MAX_DAYS)
    daily_training_hours: float | None = Field(default=None, gt=0, le=24)
    prerequisites: str | None = Field(default=None, max_length=MAX_TEXT)
    expected_outcomes: str | None = Field(default=None, max_length=MAX_TEXT)
    status: PlanStatus | None = None
    expected_revision: int | None = Field(default=None, ge=1)


class TrainingDayBase(StrictModel):
    day_number: int = Field(ge=1, le=MAX_DAYS)
    scheduled_date: date | None = None
    start_time: TimeString = "09:00"
    end_time: TimeString = "17:00"
    objectives: str = Field(default="", max_length=MAX_TEXT)
    summary: str = Field(default="", max_length=MAX_TEXT)

    @field_validator("end_time")
    @classmethod
    def _end_after_start(cls, value: str, info) -> str:
        start = info.data.get("start_time")
        if start:
            _check_range(start, value)
        return value


class TrainingDayCreate(TrainingDayBase):
    position: int | None = Field(default=None, ge=0)


class TrainingDayUpdate(StrictModel):
    day_number: int | None = Field(default=None, ge=1, le=MAX_DAYS)
    scheduled_date: date | None = None
    start_time: TimeString | None = None
    end_time: TimeString | None = None
    objectives: str | None = Field(default=None, max_length=MAX_TEXT)
    summary: str | None = Field(default=None, max_length=MAX_TEXT)


class TrainingSessionBase(StrictModel):
    title: str = Field(min_length=1, max_length=MAX_TITLE)
    description: str = Field(default="", max_length=MAX_TEXT)
    start_time: TimeString
    end_time: TimeString
    session_type: SessionType = "lecture"
    trainer_notes: str = Field(default="", max_length=MAX_TEXT)

    @field_validator("end_time")
    @classmethod
    def _end_after_start(cls, value: str, info) -> str:
        start = info.data.get("start_time")
        if start:
            _check_range(start, value)
        return value


class TrainingSessionCreate(TrainingSessionBase):
    position: int | None = Field(default=None, ge=0)


class TrainingSessionUpdate(StrictModel):
    title: str | None = Field(default=None, min_length=1, max_length=MAX_TITLE)
    description: str | None = Field(default=None, max_length=MAX_TEXT)
    start_time: TimeString | None = None
    end_time: TimeString | None = None
    session_type: SessionType | None = None
    trainer_notes: str | None = Field(default=None, max_length=MAX_TEXT)


class TopicBase(StrictModel):
    title: str = Field(min_length=1, max_length=MAX_TITLE)
    description: str = Field(default="", max_length=MAX_TEXT)
    parent_id: str | None = Field(default=None, pattern=r"^[0-9a-f]{32}$")
    estimated_minutes: int = Field(default=0, ge=0, le=6000)
    is_flexible: bool = False
    difficulty: TrainingLevel = "intermediate"
    priority: Priority = "normal"
    prerequisites: str = Field(default="", max_length=MAX_TEXT)
    trainer_notes: str = Field(default="", max_length=MAX_TEXT)
    completion_status: CompletionStatus = "not_started"


class TopicCreate(TopicBase):
    position: int | None = Field(default=None, ge=0)


class TopicUpdate(StrictModel):
    title: str | None = Field(default=None, min_length=1, max_length=MAX_TITLE)
    description: str | None = Field(default=None, max_length=MAX_TEXT)
    parent_id: str | None = Field(default=None, pattern=r"^[0-9a-f]{32}$")
    estimated_minutes: int | None = Field(default=None, ge=0, le=6000)
    is_flexible: bool | None = None
    difficulty: TrainingLevel | None = None
    priority: Priority | None = None
    prerequisites: str | None = Field(default=None, max_length=MAX_TEXT)
    trainer_notes: str | None = Field(default=None, max_length=MAX_TEXT)
    completion_status: CompletionStatus | None = None


class TopicMove(StrictModel):
    """Re-parent and/or re-slot a topic inside one session."""

    session_id: str | None = Field(default=None, pattern=r"^[0-9a-f]{32}$")
    parent_id: str | None = Field(default=None, pattern=r"^[0-9a-f]{32}$")
    position: int = Field(ge=0)


class LearningObjectiveBase(StrictModel):
    description: str = Field(min_length=1, max_length=MAX_OBJECTIVE)
    measurable_outcome: str = Field(default="", max_length=MAX_OBJECTIVE)
    bloom_level: BloomLevel = "understand"
    assessment_method: str = Field(default="", max_length=MAX_OBJECTIVE)
    priority: Priority = "normal"


class LearningObjectiveCreate(LearningObjectiveBase):
    position: int | None = Field(default=None, ge=0)


class LearningObjectiveUpdate(StrictModel):
    description: str | None = Field(default=None, min_length=1, max_length=MAX_OBJECTIVE)
    measurable_outcome: str | None = Field(default=None, max_length=MAX_OBJECTIVE)
    bloom_level: BloomLevel | None = None
    assessment_method: str | None = Field(default=None, max_length=MAX_OBJECTIVE)
    priority: Priority | None = None
    position: int | None = Field(default=None, ge=0)


class SessionActivityBase(StrictModel):
    title: str = Field(min_length=1, max_length=MAX_TITLE)
    kind: ActivityKind = "lecture"
    duration_minutes: int = Field(default=0, ge=0, le=6000)
    description: str = Field(default="", max_length=MAX_TEXT)


class SessionActivityCreate(SessionActivityBase):
    position: int | None = Field(default=None, ge=0)


class SessionActivityUpdate(StrictModel):
    title: str | None = Field(default=None, min_length=1, max_length=MAX_TITLE)
    kind: ActivityKind | None = None
    duration_minutes: int | None = Field(default=None, ge=0, le=6000)
    description: str | None = Field(default=None, max_length=MAX_TEXT)


class ReorderPayload(StrictModel):
    """New order for a sibling list; every id must belong to the same parent."""

    ids: list[str] = Field(min_length=1)


class LearningObjective(LearningObjectiveBase):
    id: str
    topic_id: str
    position: int
    created_at: datetime
    updated_at: datetime


class Topic(TopicBase):
    id: str
    session_id: str
    position: int
    objectives: list[LearningObjective] = Field(default_factory=list)
    children: list[Topic] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class SessionActivity(SessionActivityBase):
    id: str
    session_id: str
    position: int
    created_at: datetime
    updated_at: datetime


class TrainingSession(TrainingSessionBase):
    id: str
    day_id: str
    position: int
    duration_minutes: int = 0
    topics: list[Topic] = Field(default_factory=list)
    activities: list[SessionActivity] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class TrainingDay(TrainingDayBase):
    id: str
    plan_id: str
    position: int
    working_minutes: int = 0
    instructional_minutes: int = 0
    break_minutes: int = 0
    unallocated_minutes: int = 0
    utilization_percent: float = 0.0
    sessions: list[TrainingSession] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class DayAllocation(StrictModel):
    day_id: str
    day_number: int
    start_time: str
    end_time: str
    working_minutes: int
    instructional_minutes: int
    break_minutes: int
    unallocated_minutes: int
    overbooked_minutes: int
    utilization_percent: float
    conflicts: list[str] = Field(default_factory=list)


class PlanAllocation(StrictModel):
    total_working_minutes: int
    instructional_minutes: int
    break_minutes: int
    unallocated_minutes: int
    planned_total_minutes: int
    utilization_percent: float
    overbooked: bool
    days: list[DayAllocation] = Field(default_factory=list)


class ValidationIssue(StrictModel):
    level: ValidationLevel
    code: str
    message: str
    path: str = ""
    target_type: str = "plan"
    target_id: str | None = None


class ValidationReport(StrictModel):
    level: ValidationLevel
    issues: list[ValidationIssue] = Field(default_factory=list)
    error_count: int = 0
    warning_count: int = 0


class TrainingPlan(TrainingPlanBase):
    id: str
    project_id: str
    planned_total_minutes: int = 0
    status: PlanStatus = "draft"
    revision: int = 1
    archived_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class TrainingPlanDetail(TrainingPlan):
    days: list[TrainingDay] = Field(default_factory=list)
    allocation: PlanAllocation
    validation: ValidationReport


class TrainingPlanSummary(StrictModel):
    id: str
    project_id: str
    title: str
    status: PlanStatus
    training_level: TrainingLevel
    training_language: TrainingLanguage
    total_training_days: int
    daily_training_hours: float
    planned_total_minutes: int
    day_count: int
    session_count: int
    revision: int
    archived_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class TrainingPlanList(StrictModel):
    items: list[TrainingPlanSummary]
    total: int = Field(ge=0)


class PlanRevision(StrictModel):
    id: str
    plan_id: str
    revision: int
    change_summary: str
    created_at: datetime


class PlanRevisionList(StrictModel):
    items: list[PlanRevision]
    total: int = Field(ge=0)


class SessionMove(StrictModel):
    """Move a session to another day of the same plan."""

    day_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    position: int = Field(ge=0)
