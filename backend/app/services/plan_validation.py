"""Training plan validation: VALID / WARNING / ERROR with navigable targets.

The rules are deliberately permissive enough to keep drafts saveable and strict
enough to block approval: only ERROR-level findings block a plan.
"""

from __future__ import annotations

from collections import Counter

from app.domain.schemas.training_plan import (
    TrainingPlanDetail,
    ValidationIssue,
    ValidationReport,
)
from app.services.time_allocation import day_allocation, session_minutes

_LEVEL_RANK = {"beginner": 0, "intermediate": 1, "advanced": 2, "expert": 3}


def _issue(
    level: str,
    code: str,
    message: str,
    *,
    path: str = "",
    target_type: str = "plan",
    target_id: str | None = None,
) -> ValidationIssue:
    return ValidationIssue(
        level=level,  # type: ignore[arg-type]
        code=code,
        message=message,
        path=path,
        target_type=target_type,
        target_id=target_id,
    )


def validate_plan(plan: TrainingPlanDetail) -> ValidationReport:
    issues: list[ValidationIssue] = []

    if not plan.days:
        issues.append(_issue("error", "no_training_days", "The plan has no training days yet."))
    elif len(plan.days) != plan.total_training_days:
        issues.append(
            _issue(
                "warning",
                "day_count_mismatch",
                f"The plan declares {plan.total_training_days} training days but "
                f"{len(plan.days)} "
                f"{'is' if len(plan.days) == 1 else 'are'} scheduled.",
            )
        )

    all_topics = [
        topic for day in plan.days for session in day.sessions for topic in session.topics
    ]
    if not all_topics:
        issues.append(_issue("warning", "no_topics", "No topics have been defined yet."))

    for day in plan.days:
        allocation = day_allocation(day)
        day_path = f"days[{day.day_number}]"

        if not day.sessions:
            issues.append(
                _issue(
                    "warning",
                    "empty_day",
                    f"Day {day.day_number} has no sessions.",
                    path=day_path,
                    target_type="day",
                    target_id=day.id,
                )
            )

        if allocation.overbooked_minutes > 0:
            issues.append(
                _issue(
                    "error",
                    "overallocated_day",
                    f"Day {day.day_number} is overbooked by "
                    f"{allocation.overbooked_minutes} minutes.",
                    path=day_path,
                    target_type="day",
                    target_id=day.id,
                )
            )

        if day.sessions and allocation.unallocated_minutes > 0:
            issues.append(
                _issue(
                    "warning",
                    "unallocated_time",
                    f"Day {day.day_number} has {allocation.unallocated_minutes} "
                    "unallocated minutes.",
                    path=day_path,
                    target_type="day",
                    target_id=day.id,
                )
            )

        overlapping = [c for c in allocation.conflicts if c.startswith("overlap:")]
        if overlapping:
            issues.append(
                _issue(
                    "error",
                    "overlapping_sessions",
                    f"Day {day.day_number} has overlapping sessions.",
                    path=day_path,
                    target_type="day",
                    target_id=day.id,
                )
            )
            for pair in overlapping:
                _, first, second = pair.split(":")
                issues.append(
                    _issue(
                        "error",
                        "overlapping_sessions",
                        "These two sessions overlap in time.",
                        path=f"{day_path}.sessions",
                        target_type="session",
                        target_id=first,
                    )
                )
                issues.append(
                    _issue(
                        "error",
                        "overlapping_sessions",
                        "These two sessions overlap in time.",
                        path=f"{day_path}.sessions",
                        target_type="session",
                        target_id=second,
                    )
                )

        for session in day.sessions:
            session_path = f"{day_path}.sessions[{session.position}]"
            minutes = session_minutes(session)

            if minutes <= 0:
                issues.append(
                    _issue(
                        "error",
                        "invalid_session_time",
                        f"Session “{session.title}” ends before it starts.",
                        path=session_path,
                        target_type="session",
                        target_id=session.id,
                    )
                )

            if session.start_time < day.start_time or session.end_time > day.end_time:
                issues.append(
                    _issue(
                        "error",
                        "session_outside_working_hours",
                        f"Session “{session.title}” falls outside the working hours of "
                        f"day {day.day_number}.",
                        path=session_path,
                        target_type="session",
                        target_id=session.id,
                    )
                )

            if not session.topics and session.session_type != "break":
                issues.append(
                    _issue(
                        "warning",
                        "empty_session",
                        f"Session “{session.title}” has no topics.",
                        path=session_path,
                        target_type="session",
                        target_id=session.id,
                    )
                )

            topic_minutes = sum(topic.estimated_minutes for topic in session.topics)
            flexible = any(topic.is_flexible for topic in session.topics)
            if minutes and topic_minutes > minutes:
                level = "warning" if flexible else "error"
                issues.append(
                    _issue(
                        level,
                        "topic_duration_exceeds_session",
                        f"Topics in “{session.title}” need {topic_minutes} minutes but the "
                        f"session is {minutes} minutes.",
                        path=session_path,
                        target_type="session",
                        target_id=session.id,
                    )
                )

            titles = Counter(topic.title.strip().casefold() for topic in session.topics)
            for title, count in titles.items():
                if count > 1:
                    issues.append(
                        _issue(
                            "warning",
                            "duplicate_topic",
                            f"Session “{session.title}” repeats the topic “{title}” "
                            f"{count} times.",
                            path=session_path,
                            target_type="session",
                            target_id=session.id,
                        )
                    )

            for topic in _walk(session.topics):
                topic_path = f"{session_path}.topics"
                if not topic.description.strip():
                    issues.append(
                        _issue(
                            "warning",
                            "topic_missing_description",
                            f"Topic “{topic.title}” has no description.",
                            path=topic_path,
                            target_type="topic",
                            target_id=topic.id,
                        )
                    )
                if not topic.objectives:
                    issues.append(
                        _issue(
                            "warning",
                            "missing_objective",
                            f"Topic “{topic.title}” has no learning objective.",
                            path=topic_path,
                            target_type="topic",
                            target_id=topic.id,
                        )
                    )
                if topic.difficulty in ("advanced", "expert") and not topic.prerequisites.strip():
                    issues.append(
                        _issue(
                            "warning",
                            "missing_prerequisites",
                            f"Topic “{topic.title}” is {topic.difficulty} but lists no "
                            "prerequisites.",
                            path=topic_path,
                            target_type="topic",
                            target_id=topic.id,
                        )
                    )
                if _LEVEL_RANK[topic.difficulty] - _LEVEL_RANK[plan.training_level] >= 2:
                    issues.append(
                        _issue(
                            "warning",
                            "level_mismatch",
                            f"Topic “{topic.title}” is {topic.difficulty} while the plan "
                            f"targets {plan.training_level} learners.",
                            path=topic_path,
                            target_type="topic",
                            target_id=topic.id,
                        )
                    )

    if plan.planned_total_minutes != plan.allocation.planned_total_minutes:
        issues.append(
            _issue(
                "warning",
                "planned_total_mismatch",
                f"Stored total ({plan.planned_total_minutes} minutes) differs from the "
                f"computed total ({plan.allocation.planned_total_minutes} minutes).",
            )
        )

    error_count = sum(1 for issue in issues if issue.level == "error")
    warning_count = sum(1 for issue in issues if issue.level == "warning")
    level = "error" if error_count else "warning" if warning_count else "valid"
    return ValidationReport(
        level=level,  # type: ignore[arg-type]
        issues=issues,
        error_count=error_count,
        warning_count=warning_count,
    )


def _walk(topics) -> list:
    """Depth-first flatten of the topic tree."""
    flattened = []
    for topic in topics:
        flattened.append(topic)
        flattened.extend(_walk(topic.children))
    return flattened
