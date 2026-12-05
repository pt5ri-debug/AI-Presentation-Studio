"""Helpers that build an approved Phase 4 package for Phase 5 tests."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient
from tests.support.content_helpers import (
    add_day,
    add_objective,
    add_session,
    add_topic,
    approve_plan,
    create_package,
    find_topic,
    new_plan,
    new_project,
    save_topic_content,
)

TABLE = """
| Protocol | Packets |
| --- | --- |
| TCP | 120 |
| UDP | 80 |
"""

ARABIC = {
    "title": "أمن الشبكات",
    "introduction": "مقدمة عن أمن الشبكات وحماية البيانات.",
    "key_concepts": ["التشفير", "الجدران النارية", "المصادقة"],
    "detailed_explanation": (
        "يحمي التشفير البيانات أثناء النقل.\n\nتتحقق المصادقة من هوية المستخدم."
    ),
    "procedures": ["حدد الأصول", "قيّم المخاطر", "طبق الضوابط"],
    "common_mistakes": ["إهمال التحديثات"],
    "best_practices": ["استخدم كلمات مرور قوية", "راقب السجلات"],
    "key_takeaways": ["التشفير يحمي البيانات", "المراقبة تكشف الهجمات"],
    "summary": "أمن الشبكات يحمي البيانات والأنظمة.",
}


def build_deck(
    api: TestClient,
    *,
    days: int = 1,
    sessions_per_day: int = 1,
    topics_per_session: int = 2,
    language: str = "en",
    approve: bool = True,
) -> dict[str, Any]:
    project_id = new_project(api, name="Phase 5 deck")
    plan = new_plan(
        api,
        project_id,
        training_language=language,
        total_training_days=days,
        **({"title": "أمن الشبكات", "main_subject": "أمن الشبكات"} if language == "ar" else {}),
    )
    plan_id = plan["id"]
    session_ids: list[str] = []
    topic_ids: list[str] = []
    for day_number in range(1, days + 1):
        detail = add_day(api, plan_id, day_number=day_number)
        day = detail["days"][day_number - 1]
        for session_index in range(sessions_per_day):
            start = 9 + session_index * 2
            detail = add_session(
                api,
                day["id"],
                title=f"Day {day_number} session {session_index + 1}",
                start_time=f"{start:02d}:00",
                end_time=f"{start + 1:02d}:30",
            )
            session = detail["days"][day_number - 1]["sessions"][session_index]
            session_ids.append(session["id"])
            for topic_index in range(topics_per_session):
                title = f"D{day_number} S{session_index + 1} T{topic_index + 1}"
                detail = add_topic(api, session["id"], title=title, estimated_minutes=20)
                topic = find_topic(detail, title)
                topic_ids.append(topic["id"])
                add_objective(api, topic["id"], description=f"Explain {title}")
    if approve:
        approve_plan(api, plan_id)
    package = create_package(api, plan_id)
    for index, topic_id in enumerate(topic_ids):
        if language == "ar":
            fields = dict(ARABIC)
        else:
            fields = {
                "title": f"Topic {index + 1}",
                "introduction": f"Introduction to topic {index + 1}.",
                "key_concepts": ["Encapsulation", "Routing", "Fragmentation"],
                "detailed_explanation": (
                    f"Encapsulation wraps data for topic {index + 1}.\n\n"
                    "Routing selects a path through the network."
                    + (f"\n\n{TABLE}" if index == 0 else "")
                ),
                "procedures": ["Capture traffic", "Filter by host", "Inspect headers"],
                "common_mistakes": ["Ignoring checksums"],
                "best_practices": ["Segment the network", "Log every change"],
                "discussion_questions": ["Why does encapsulation matter?"],
                "key_takeaways": ["Encapsulation wraps data", "Routing chooses a path"],
                "summary": f"Topic {index + 1} summary.",
            }
        save_topic_content(api, package["id"], topic_id, **fields)
    if session_ids and language == "en":
        add_activity(api, package["id"], session_ids[0], topic_ids[0])
        add_question(api, package["id"], session_ids[0], topic_ids[0])
        save_guide(api, package["id"], session_ids[0])
        add_reference(api, package["id"], topic_ids[0])
    return {
        "project_id": project_id,
        "plan_id": plan_id,
        "package_id": package["id"],
        "session_ids": session_ids,
        "topic_ids": topic_ids,
    }


def add_activity(
    api: TestClient, package_id: str, session_id: str, topic_id: str
) -> dict[str, Any]:
    response = api.post(
        f"/api/v1/content/packages/{package_id}/activities",
        json={
            "session_id": session_id,
            "topic_id": topic_id,
            "kind": "individual_exercise",
            "title": "Capture and inspect packets",
            "purpose": "Practise packet inspection.",
            "instructions": "Open the capture tool.\nStart a capture.\nInspect the first packet.",
            "materials": ["Capture tool", "Sample capture"],
            "duration_minutes": 20,
            "format": "individual",
            "expected_output": "A one-page inspection note.",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def add_question(
    api: TestClient, package_id: str, session_id: str, topic_id: str
) -> dict[str, Any]:
    response = api.post(
        f"/api/v1/content/packages/{package_id}/questions",
        json={
            "session_id": session_id,
            "topic_id": topic_id,
            "kind": "multiple_choice",
            "text": "Which layer adds the TCP header?",
            "correct_answer": "Transport layer",
            "explanation": "TCP is a transport-layer protocol.",
            "options": [
                {"text": "Transport layer", "is_correct": True},
                {"text": "Network layer", "is_correct": False},
            ],
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def save_guide(api: TestClient, package_id: str, session_id: str) -> dict[str, Any]:
    response = api.put(
        f"/api/v1/content/packages/{package_id}/sessions/{session_id}/trainer-guide",
        json={
            "opening": "Welcome the group and set expectations.",
            "key_points": ["Encapsulation", "Routing"],
            "suggested_explanations": ["Walk through the packet diagram."],
            "questions": ["Where does encapsulation happen?"],
            "demonstration": "Show a live capture.",
            "closing": "Recap the three key ideas.",
        },
    )
    assert response.status_code == 200, response.text
    return response.json()


def add_reference(api: TestClient, package_id: str, topic_id: str) -> dict[str, Any]:
    response = api.post(
        f"/api/v1/content/packages/{package_id}/references",
        json={
            "topic_id": topic_id,
            "title": "RFC 791 — Internet Protocol",
            "author": "IETF",
            "publication_date": "1981",
            "source_type": "standard",
            "verification_status": "verified",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def new_presentation(api: TestClient, ids: dict[str, Any], **overrides: Any) -> dict[str, Any]:
    payload = {
        "project_id": ids["project_id"],
        "plan_id": ids["plan_id"],
        "package_id": ids["package_id"],
        **overrides,
    }
    response = api.post("/api/v1/presentations", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def plan_presentation(api: TestClient, presentation_id: str, **payload: Any) -> dict[str, Any]:
    response = api.post(f"/api/v1/presentations/{presentation_id}/plan", json=payload)
    assert response.status_code == 200, response.text
    return response.json()


def generate_presentation(api: TestClient, presentation_id: str, **payload: Any) -> dict[str, Any]:
    response = api.post(f"/api/v1/presentations/{presentation_id}/generate", json=payload)
    assert response.status_code == 200, response.text
    return response.json()


def generated_deck(api: TestClient, **overrides: Any) -> tuple[dict[str, Any], dict[str, Any]]:
    ids = build_deck(api)
    presentation = new_presentation(api, ids, **overrides)
    plan_presentation(api, presentation["id"])
    detail = generate_presentation(api, presentation["id"])
    return ids, detail
