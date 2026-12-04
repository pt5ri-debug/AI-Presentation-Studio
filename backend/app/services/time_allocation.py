"""Deterministic minute-based time accounting for training days and plans.

Everything here is pure: it takes the validated plan tree and returns totals,
so the API, the validator and the tests all share one implementation.
"""

from __future__ import annotations

from app.domain.schemas.training_plan import (
    DayAllocation,
    PlanAllocation,
    TrainingDay,
    TrainingSession,
)

BREAK_TYPE = "break"


def to_minutes(value: str) -> int:
    hours, minutes = value.split(":")
    return int(hours) * 60 + int(minutes)


def duration_minutes(start: str, end: str) -> int:
    """Signed duration; a negative value means the range is invalid."""
    return to_minutes(end) - to_minutes(start)


def session_minutes(session: TrainingSession) -> int:
    return max(duration_minutes(session.start_time, session.end_time), 0)


def _overlaps(sessions: list[TrainingSession]) -> list[str]:
    conflicts: list[str] = []
    ordered = sorted(sessions, key=lambda item: (item.start_time, item.end_time))
    for index, current in enumerate(ordered):
        for following in ordered[index + 1 :]:
            if following.start_time >= current.end_time:
                break
            conflicts.append(f"overlap:{current.id}:{following.id}")
    return conflicts


def day_allocation(day: TrainingDay) -> DayAllocation:
    working = max(duration_minutes(day.start_time, day.end_time), 0)
    instructional = sum(
        session_minutes(session) for session in day.sessions if session.session_type != BREAK_TYPE
    )
    breaks = sum(
        session_minutes(session) for session in day.sessions if session.session_type == BREAK_TYPE
    )
    allocated = instructional + breaks
    overbooked = max(allocated - working, 0)
    conflicts = _overlaps(day.sessions)

    outside = [
        session.id
        for session in day.sessions
        if session.start_time < day.start_time or session.end_time > day.end_time
    ]
    if outside:
        conflicts.append(f"outside_working_hours:{','.join(outside)}")

    utilization = round(instructional / working * 100, 1) if working else 0.0
    return DayAllocation(
        day_id=day.id,
        day_number=day.day_number,
        start_time=day.start_time,
        end_time=day.end_time,
        working_minutes=working,
        instructional_minutes=instructional,
        break_minutes=breaks,
        unallocated_minutes=working - allocated,
        overbooked_minutes=overbooked,
        utilization_percent=utilization,
        conflicts=conflicts,
    )


def plan_allocation(training_days: list[TrainingDay]) -> PlanAllocation:
    days = [day_allocation(day) for day in training_days]
    working = sum(day.working_minutes for day in days)
    instructional = sum(day.instructional_minutes for day in days)
    breaks = sum(day.break_minutes for day in days)
    overbooked = sum(day.overbooked_minutes for day in days)
    utilization = round(instructional / working * 100, 1) if working else 0.0
    return PlanAllocation(
        total_working_minutes=working,
        instructional_minutes=instructional,
        break_minutes=breaks,
        unallocated_minutes=working - instructional - breaks,
        planned_total_minutes=instructional,
        utilization_percent=utilization,
        overbooked=overbooked > 0,
        days=days,
    )
