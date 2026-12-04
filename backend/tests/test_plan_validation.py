"""Validator rules: ERROR blocks approval, WARNING is advisory, VALID is clean."""

from __future__ import annotations

from datetime import UTC, datetime

from app.domain.schemas.training_plan import (
    LearningObjective,
    Topic,
    TrainingDay,
    TrainingPlanDetail,
    TrainingSession,
    ValidationReport,
)
from app.services.plan_validation import validate_plan
from app.services.time_allocation import plan_allocation

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def objective(topic_id: str = "t1") -> LearningObjective:
    return LearningObjective(
        id="o1",
        topic_id=topic_id,
        description="Explain the control",
        measurable_outcome="Lists the three controls",
        bloom_level="understand",
        assessment_method="quiz",
        position=0,
        created_at=NOW,
        updated_at=NOW,
    )


def topic(
    topic_id: str = "t1",
    *,
    title: str = "Topic",
    description: str = "A description",
    minutes: int = 30,
    difficulty: str = "intermediate",
    prerequisites: str = "",
    flexible: bool = False,
    objectives: list[LearningObjective] | None = None,
    children: list[Topic] | None = None,
) -> Topic:
    return Topic(
        id=topic_id,
        session_id="s1",
        title=title,
        description=description,
        estimated_minutes=minutes,
        difficulty=difficulty,
        prerequisites=prerequisites,
        is_flexible=flexible,
        objectives=[objective(topic_id)] if objectives is None else objectives,
        children=children or [],
        position=0,
        created_at=NOW,
        updated_at=NOW,
    )


def session(
    *topics: Topic, start: str = "09:00", end: str = "10:00", kind: str = "lecture"
) -> TrainingSession:
    return TrainingSession(
        id="s1",
        day_id="d1",
        title="Session",
        start_time=start,
        end_time=end,
        session_type=kind,
        topics=list(topics),
        position=0,
        created_at=NOW,
        updated_at=NOW,
    )


def day(
    *sessions: TrainingSession,
    number: int = 1,
    start: str = "09:00",
    end: str = "17:00",
) -> TrainingDay:
    return TrainingDay(
        id=f"d{number}",
        plan_id="p1",
        day_number=number,
        start_time=start,
        end_time=end,
        position=number - 1,
        sessions=list(sessions),
        created_at=NOW,
        updated_at=NOW,
    )


def detail(days: list[TrainingDay], **overrides) -> TrainingPlanDetail:
    payload = {
        "id": "p1",
        "project_id": "proj1",
        "title": "Plan",
        "total_training_days": max(len(days), 1),
        "created_at": NOW,
        "updated_at": NOW,
    }
    payload.update(overrides)
    allocation = plan_allocation(days)
    payload.setdefault("planned_total_minutes", allocation.planned_total_minutes)
    return TrainingPlanDetail(
        **payload,
        days=days,
        allocation=allocation,
        validation=ValidationReport(level="valid"),
    )


def codes(report) -> list[str]:
    return [issue.code for issue in report.issues]


def test_empty_plan_is_an_error_and_blocks_approval():
    report = validate_plan(detail([]))
    assert report.level == "error"
    assert report.error_count >= 1
    assert "no_training_days" in codes(report)


def test_valid_plan_reports_valid():
    report = validate_plan(detail([day(session(topic()), start="09:00", end="10:00")]))
    assert report.level == "valid", codes(report)
    assert report.error_count == 0
    assert report.warning_count == 0


def test_day_count_mismatch_is_a_warning():
    report = validate_plan(detail([day(session(topic()))], total_training_days=3))
    assert "day_count_mismatch" in codes(report)
    assert report.level == "warning"


def test_empty_day_and_empty_session_are_warnings():
    report = validate_plan(detail([day(), day(session(), number=2)], total_training_days=2))
    assert "empty_day" in codes(report)
    assert "empty_session" in codes(report)


def test_duplicate_topics_in_a_session_are_reported():
    report = validate_plan(
        detail([day(session(topic("t1", title="Firewalls"), topic("t2", title="firewalls")))])
    )
    assert "duplicate_topic" in codes(report)


def test_missing_objective_description_and_prerequisites_are_warnings():
    report = validate_plan(
        detail(
            [
                day(
                    session(
                        topic("t1", description="", objectives=[]),
                        topic(
                            "t2",
                            title="Advanced routing",
                            difficulty="expert",
                            prerequisites="",
                        ),
                    )
                )
            ]
        )
    )
    found = codes(report)
    assert "missing_objective" in found
    assert "topic_missing_description" in found
    assert "missing_prerequisites" in found


def test_level_mismatch_warns_when_topic_is_far_above_plan_level():
    report = validate_plan(
        detail(
            [day(session(topic(difficulty="expert", prerequisites="basics")))],
            training_level="beginner",
        )
    )
    assert "level_mismatch" in codes(report)


def test_overlapping_sessions_are_errors():
    report = validate_plan(
        detail(
            [
                day(
                    session(topic("t1"), start="09:00", end="11:00"),
                    session(topic("t2"), start="10:30", end="12:00"),
                )
            ]
        )
    )
    assert report.level == "error"
    assert "overlapping_sessions" in codes(report)
    assert {issue.target_id for issue in report.issues if issue.target_type == "session"} == {
        "s1"
    } or "s1" in {
        issue.target_id for issue in report.issues if issue.code == "overlapping_sessions"
    }


def test_session_outside_working_hours_is_an_error():
    report = validate_plan(detail([day(session(topic(), start="08:00", end="09:30"))]))
    assert "session_outside_working_hours" in codes(report)
    assert report.level == "error"


def test_overallocated_day_is_an_error():
    report = validate_plan(
        detail(
            [
                day(
                    session(topic(), start="09:00", end="14:00"),
                    session(topic("t2"), start="14:00", end="18:00"),
                )
            ]
        )
    )
    assert "overallocated_day" in codes(report)
    assert report.level == "error"


def test_topic_durations_exceeding_the_session_are_errors_unless_flexible():
    too_long = validate_plan(detail([day(session(topic(minutes=120)))]))
    assert "topic_duration_exceeds_session" in codes(too_long)
    assert too_long.level == "error"

    flexible = validate_plan(detail([day(session(topic(minutes=120, flexible=True)))]))
    issue = next(i for i in flexible.issues if i.code == "topic_duration_exceeds_session")
    assert issue.level == "warning"
    assert flexible.level == "warning"


def test_subtopics_are_validated_too():
    child = topic("t2", title="Subtopic", description="", objectives=[])
    report = validate_plan(detail([day(session(topic("t1", children=[child])))]))
    assert "topic_missing_description" in codes(report)
    assert {issue.target_id for issue in report.issues if issue.code == "missing_objective"} == {
        "t2"
    }
