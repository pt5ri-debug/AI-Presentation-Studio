"""Pure time-accounting tests: minutes, breaks, utilization, overallocation."""

from __future__ import annotations

from datetime import UTC, datetime

from app.domain.schemas.training_plan import TrainingDay, TrainingSession
from app.services.time_allocation import (
    day_allocation,
    duration_minutes,
    plan_allocation,
    to_minutes,
)

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def session(
    start: str, end: str, kind: str = "lecture", session_id: str = "s1", **extra
) -> TrainingSession:
    return TrainingSession(
        id=session_id,
        day_id="d1",
        title=f"{kind} {start}",
        start_time=start,
        end_time=end,
        session_type=kind,
        position=extra.pop("position", 0),
        created_at=NOW,
        updated_at=NOW,
        **extra,
    )


def day(*sessions: TrainingSession, start: str = "09:00", end: str = "17:00") -> TrainingDay:
    return TrainingDay(
        id="d1",
        plan_id="p1",
        day_number=1,
        start_time=start,
        end_time=end,
        position=0,
        sessions=list(sessions),
        created_at=NOW,
        updated_at=NOW,
    )


def test_time_parsing_and_durations():
    assert to_minutes("09:30") == 570
    assert duration_minutes("09:00", "10:30") == 90
    assert duration_minutes("10:30", "09:00") == -90


def test_break_time_is_reported_separately():
    allocation = day_allocation(
        day(
            session("09:00", "10:30", "lecture", "s1"),
            session("10:30", "10:45", "break", "s2", position=1),
        )
    )
    assert allocation.instructional_minutes == 90
    assert allocation.break_minutes == 15
    assert allocation.unallocated_minutes == 480 - 105
    assert allocation.utilization_percent == 18.8


def test_overallocated_day_reports_the_excess():
    allocation = day_allocation(
        day(
            session("09:00", "13:00", "workshop", "s1"),
            session("13:00", "17:30", "workshop", "s2", position=1),
        )
    )
    assert allocation.overbooked_minutes == 30
    assert allocation.unallocated_minutes == -30
    assert allocation.utilization_percent == 106.2


def test_overlapping_sessions_are_reported_as_conflicts():
    allocation = day_allocation(
        day(
            session("09:00", "11:00", "lecture", "s1"),
            session("10:30", "12:00", "workshop", "s2", position=1),
        )
    )
    assert allocation.conflicts == ["overlap:s1:s2"]


def test_sessions_outside_working_hours_are_flagged():
    allocation = day_allocation(day(session("08:00", "09:30", "lecture", "s1")))
    assert any(c.startswith("outside_working_hours:") for c in allocation.conflicts)


def test_plan_totals_sum_across_days():
    first = day(session("09:00", "10:00", "lecture", "s1"))
    second = TrainingDay(
        id="d2",
        plan_id="p1",
        day_number=2,
        start_time="09:00",
        end_time="12:00",
        position=1,
        sessions=[session("09:00", "10:30", "workshop", "s3")],
        created_at=NOW,
        updated_at=NOW,
    )
    allocation = plan_allocation([first, second])
    assert allocation.instructional_minutes == 150
    assert allocation.total_working_minutes == 480 + 180
    assert allocation.planned_total_minutes == 150
    assert allocation.overbooked is False
    assert len(allocation.days) == 2


def test_day_without_sessions_is_fully_unallocated():
    allocation = day_allocation(day())
    assert allocation.instructional_minutes == 0
    assert allocation.unallocated_minutes == 480
    assert allocation.utilization_percent == 0.0
