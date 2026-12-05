"""Read-only projection of the approved training plan for content generation.

The content engine never writes to Phase 2 tables. This module turns a
``TrainingPlanDetail`` into the small, explicit context that prompts are built
from, and resolves a generation scope to the exact sessions and topics involved.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.domain.schemas.content import ContentDepth, GenerationScope
from app.domain.schemas.training_plan import (
    LearningObjective,
    Topic,
    TrainingPlanDetail,
)
from app.services.time_allocation import session_minutes


@dataclass(frozen=True)
class ContextTopic:
    id: str
    title: str
    description: str
    estimated_minutes: int
    difficulty: str
    prerequisites: str
    objectives: list[LearningObjective] = field(default_factory=list)

    def render(self, indent: str = "  ") -> str:
        lines = [
            f"{indent}- topic_id={self.id} | {self.title} | {self.estimated_minutes} min"
            f" | {self.difficulty}"
        ]
        if self.description:
            lines.append(f"{indent}  description: {self.description}")
        if self.prerequisites:
            lines.append(f"{indent}  prerequisites: {self.prerequisites}")
        for objective in self.objectives:
            lines.append(f"{indent}  objective ({objective.bloom_level}): {objective.description}")
        return "\n".join(lines)


@dataclass(frozen=True)
class ContextSession:
    id: str
    day_id: str
    day_number: int
    title: str
    description: str
    session_type: str
    start_time: str
    end_time: str
    duration_minutes: int
    topics: list[ContextTopic] = field(default_factory=list)

    def render(self) -> str:
        lines = [
            f"- session_id={self.id} | day {self.day_number} | {self.title}"
            f" | {self.start_time}-{self.end_time} ({self.duration_minutes} min)"
            f" | {self.session_type}"
        ]
        if self.description:
            lines.append(f"  description: {self.description}")
        lines.extend(topic.render("  ") for topic in self.topics)
        return "\n".join(lines)


@dataclass(frozen=True)
class ContextDay:
    id: str
    day_number: int
    start_time: str
    end_time: str
    objectives: str
    sessions: list[ContextSession] = field(default_factory=list)

    def render(self) -> str:
        lines = [f"Day {self.day_number} ({self.start_time}-{self.end_time})"]
        if self.objectives:
            lines.append(f"  day objectives: {self.objectives}")
        lines.extend(session.render() for session in self.sessions)
        return "\n".join(lines)


@dataclass(frozen=True)
class PlanContext:
    plan_id: str
    project_id: str
    title: str
    subject: str
    description: str
    audience: str
    level: str
    language: str
    total_days: int
    daily_hours: float
    prerequisites: str
    expected_outcomes: str
    depth: ContentDepth
    days: list[ContextDay] = field(default_factory=list)

    def all_sessions(self) -> list[ContextSession]:
        return [session for day in self.days for session in day.sessions]

    def all_topics(self) -> list[ContextTopic]:
        return [topic for session in self.all_sessions() for topic in session.topics]

    def find_session(self, session_id: str) -> ContextSession | None:
        return next((s for s in self.all_sessions() if s.id == session_id), None)

    def find_topic(self, topic_id: str) -> ContextTopic | None:
        return next((t for t in self.all_topics() if t.id == topic_id), None)

    def render_header(self) -> str:
        lines = [
            f"Programme: {self.title}",
            f"Subject: {self.subject}",
            f"Target audience: {self.audience}",
            f"Training level: {self.level}",
            f"Language: {self.language}",
            f"Duration: {self.total_days} day(s), {self.daily_hours} hours per day",
            f"Required depth: {self.depth}",
        ]
        if self.description:
            lines.append(f"Programme description: {self.description}")
        if self.prerequisites:
            lines.append(f"Prerequisites: {self.prerequisites}")
        if self.expected_outcomes:
            lines.append(f"Expected outcomes: {self.expected_outcomes}")
        return "\n".join(lines)

    def render_scope(self, scope: GenerationScope, scope_id: str | None) -> str:
        """Return the plan fragment a scope refers to; raises ``KeyError`` if absent."""
        if scope == "program":
            return "\n\n".join(day.render() for day in self.days)
        if scope == "day":
            day = next((d for d in self.days if d.id == scope_id), None)
            if day is None:
                raise KeyError(scope_id or "")
            return day.render()
        if scope in ("session", "guide", "learner_materials", "assessment"):
            session = self.find_session(scope_id or "")
            if session is None:
                raise KeyError(scope_id or "")
            return session.render()
        if scope in ("topic", "section", "objectives"):
            topic = self.find_topic(scope_id or "")
            if topic is None:
                raise KeyError(scope_id or "")
            session = next(
                s for s in self.all_sessions() if any(t.id == topic.id for t in s.topics)
            )
            return f"{session.render()}\n\nFocus topic:\n{topic.render('  ')}"
        raise KeyError(scope_id or "")


def _to_topic(topic: Topic) -> ContextTopic:
    return ContextTopic(
        id=topic.id,
        title=topic.title,
        description=topic.description,
        estimated_minutes=topic.estimated_minutes,
        difficulty=topic.difficulty,
        prerequisites=topic.prerequisites,
        objectives=list(topic.objectives),
    )


def build_plan_context(plan: TrainingPlanDetail, *, depth: ContentDepth) -> PlanContext:
    days: list[ContextDay] = []
    for day in plan.days:
        sessions: list[ContextSession] = []
        for session in day.sessions:
            sessions.append(
                ContextSession(
                    id=session.id,
                    day_id=day.id,
                    day_number=day.day_number,
                    title=session.title,
                    description=session.description,
                    session_type=session.session_type,
                    start_time=session.start_time,
                    end_time=session.end_time,
                    duration_minutes=session_minutes(session),
                    topics=[_to_topic(topic) for topic in session.topics],
                )
            )
        days.append(
            ContextDay(
                id=day.id,
                day_number=day.day_number,
                start_time=day.start_time,
                end_time=day.end_time,
                objectives=day.objectives,
                sessions=sessions,
            )
        )
    return PlanContext(
        plan_id=plan.id,
        project_id=plan.project_id,
        title=plan.title,
        subject=plan.main_subject,
        description=plan.description,
        audience=plan.target_audience,
        level=plan.training_level,
        language=plan.training_language,
        total_days=plan.total_training_days,
        daily_hours=plan.daily_training_hours,
        prerequisites=plan.prerequisites,
        expected_outcomes=plan.expected_outcomes,
        depth=depth,
        days=days,
    )
