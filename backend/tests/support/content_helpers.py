"""Helpers that build a realistic Phase 2 plan through the public API."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

PLAN = {
    "title": "Network Security",
    "main_subject": "Network security",
    "description": "Five-day practitioner programme.",
    "target_audience": "IT operations staff",
    "training_level": "intermediate",
    "training_language": "en",
    "total_training_days": 1,
    "daily_training_hours": 8,
}


def new_project(api: TestClient, name: str = "Demo") -> str:
    response = api.post("/api/v1/projects", json={"name": name, "training_days": 5})
    assert response.status_code == 201, response.text
    return response.json()["id"]


def new_plan(api: TestClient, project_id: str, **overrides: Any) -> dict[str, Any]:
    response = api.post(f"/api/v1/projects/{project_id}/plans", json={**PLAN, **overrides})
    assert response.status_code == 201, response.text
    return response.json()


def add_day(
    api: TestClient,
    plan_id: str,
    *,
    day_number: int = 1,
    start_time: str = "09:00",
    end_time: str = "17:00",
) -> dict[str, Any]:
    response = api.post(
        f"/api/v1/plans/{plan_id}/days",
        json={"day_number": day_number, "start_time": start_time, "end_time": end_time},
    )
    assert response.status_code == 201, response.text
    return response.json()


def add_session(
    api: TestClient,
    day_id: str,
    *,
    title: str = "Session",
    start_time: str = "09:00",
    end_time: str = "10:30",
    session_type: str = "lecture",
) -> dict[str, Any]:
    response = api.post(
        f"/api/v1/days/{day_id}/sessions",
        json={
            "title": title,
            "start_time": start_time,
            "end_time": end_time,
            "session_type": session_type,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def add_topic(
    api: TestClient,
    session_id: str,
    *,
    title: str = "Topic",
    description: str = "Description",
    estimated_minutes: int = 45,
    parent_id: str | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "title": title,
        "description": description,
        "estimated_minutes": estimated_minutes,
    }
    if parent_id:
        payload["parent_id"] = parent_id
    response = api.post(f"/api/v1/sessions/{session_id}/topics", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def add_objective(
    api: TestClient,
    topic_id: str,
    description: str = "Explain the main components of a network",
    bloom_level: str = "understand",
) -> dict[str, Any]:
    response = api.post(
        f"/api/v1/topics/{topic_id}/objectives",
        json={"description": description, "bloom_level": bloom_level},
    )
    assert response.status_code == 201, response.text
    return response.json()


def find_topic(detail: dict[str, Any], title: str) -> dict[str, Any]:
    def walk(topics: list[dict[str, Any]]) -> dict[str, Any] | None:
        for topic in topics:
            if topic["title"] == title:
                return topic
            found = walk(topic["children"])
            if found is not None:
                return found
        return None

    for day in detail["days"]:
        for session in day["sessions"]:
            found = walk(session["topics"])
            if found is not None:
                return found
    raise AssertionError(f"topic {title!r} not found")


def approve_plan(api: TestClient, plan_id: str) -> dict[str, Any]:
    response = api.post(f"/api/v1/plans/{plan_id}/approve")
    assert response.status_code == 200, response.text
    return response.json()


def build_plan(
    api: TestClient,
    *,
    days: int = 1,
    sessions_per_day: int = 1,
    topics_per_session: int = 1,
    approve: bool = True,
) -> dict[str, Any]:
    """Return a plan tree plus the flat ids the content tests need."""
    project_id = new_project(api)
    plan = new_plan(api, project_id, total_training_days=days)
    plan_id = plan["id"]
    day_ids: list[str] = []
    session_ids: list[str] = []
    topic_ids: list[str] = []
    for day_number in range(1, days + 1):
        detail = add_day(api, plan_id, day_number=day_number)
        day = detail["days"][day_number - 1]
        day_ids.append(day["id"])
        for session_index in range(sessions_per_day):
            start_hour = 9 + session_index * 2
            detail = add_session(
                api,
                day["id"],
                title=f"Day {day_number} session {session_index + 1}",
                start_time=f"{start_hour:02d}:00",
                end_time=f"{start_hour + 1:02d}:30",
            )
            session = detail["days"][day_number - 1]["sessions"][session_index]
            session_ids.append(session["id"])
            for topic_index in range(topics_per_session):
                detail = add_topic(
                    api,
                    session["id"],
                    title=f"D{day_number} S{session_index + 1} T{topic_index + 1}",
                )
                topic = find_topic(detail, f"D{day_number} S{session_index + 1} T{topic_index + 1}")
                topic_ids.append(topic["id"])
                add_objective(api, topic["id"])
    if approve:
        approve_plan(api, plan_id)
    return {
        "project_id": project_id,
        "plan_id": plan_id,
        "day_ids": day_ids,
        "session_ids": session_ids,
        "topic_ids": topic_ids,
    }


def create_package(api: TestClient, plan_id: str, **overrides: Any) -> dict[str, Any]:
    response = api.post("/api/v1/content/packages", json={"plan_id": plan_id, **overrides})
    assert response.status_code == 201, response.text
    return response.json()


def save_topic_content(
    api: TestClient,
    package_id: str,
    topic_id: str,
    **fields: Any,
) -> dict[str, Any]:
    payload = {
        "title": "Topic",
        "introduction": "A clear introduction.",
        "detailed_explanation": "A detailed explanation of the topic.",
        "summary": "A short summary.",
        **fields,
    }
    response = api.put(f"/api/v1/content/packages/{package_id}/topics/{topic_id}", json=payload)
    assert response.status_code == 200, response.text
    return response.json()
