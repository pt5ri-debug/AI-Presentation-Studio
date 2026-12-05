"""Content generation through the Phase 3 orchestrator, against a real HTTP stub."""

from __future__ import annotations

import json
import time
from typing import Any

from fastapi.testclient import TestClient
from tests.support.ai_stub import StubServer, ollama_chat, ollama_tags
from tests.support.content_helpers import build_plan, create_package, save_topic_content

TERMINAL = ("completed", "failed", "cancelled")


def configure_stub(api: TestClient, stub: StubServer) -> None:
    stub.add("GET", "/api/tags", body=ollama_tags("llama3.1:8b"))
    stub.add("GET", "/api/version", body={"version": "0.5.0"})
    response = api.put(
        "/api/v1/ai/providers/ollama-local",
        json={
            "base_url": stub.base_url,
            "default_model": "llama3.1:8b",
            "max_retries": 0,
        },
    )
    assert response.status_code == 200, response.text


def wait_job(api: TestClient, job_id: str, timeout: float = 15.0) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        job = api.get(f"/api/v1/content/jobs/{job_id}").json()
        if job["status"] in TERMINAL:
            return job
        time.sleep(0.05)
    raise AssertionError(f"job {job_id} did not finish: {job}")


def generate(api: TestClient, package_id: str, **payload: Any) -> dict[str, Any]:
    response = api.post(f"/api/v1/content/packages/{package_id}/generate", json=payload)
    assert response.status_code == 202, response.text
    return response.json()


def topic_payload(topic_id: str, **overrides: Any) -> dict[str, Any]:
    return {
        "topic_id": topic_id,
        "title": "Generated topic",
        "introduction": "Generated introduction.",
        "prerequisites": "None",
        "key_concepts": ["first", "second"],
        "detailed_explanation": "A detailed explanation written for the trainer.",
        "procedures": ["Step one"],
        "common_mistakes": ["Skipping verification"],
        "best_practices": ["Verify before deploying"],
        "discussion_questions": ["Why does this matter?"],
        "key_takeaways": ["Layers separate concerns"],
        "summary": "Generated summary.",
        **overrides,
    }


def test_session_generation_writes_topic_content(api: TestClient, stub_server: StubServer) -> None:
    configure_stub(api, stub_server)
    ids = build_plan(api, sessions_per_day=1, topics_per_session=2)
    package = create_package(api, ids["plan_id"])
    payload = {"topics": [topic_payload(topic_id) for topic_id in ids["topic_ids"]]}
    stub_server.add("POST", "/api/chat", body=ollama_chat(json.dumps(payload)))

    job = generate(api, package["id"], scope="session", scope_id=ids["session_ids"][0])
    finished = wait_job(api, job["id"])

    assert finished["status"] == "completed", finished
    assert "2 topic" in finished["result_summary"]
    stored = api.get(f"/api/v1/content/packages/{package['id']}/topics").json()
    assert len(stored) == 2
    assert stored[0]["origin"] == "ai"
    assert stored[0]["status"] == "generated"
    assert stored[0]["key_concepts"] == ["first", "second"]
    detail = api.get(f"/api/v1/content/packages/{package['id']}").json()
    assert detail["status"] == "generated"
    assert detail["last_generated_at"] is not None


def test_program_and_day_scopes(api: TestClient, stub_server: StubServer) -> None:
    configure_stub(api, stub_server)
    ids = build_plan(api, days=2, sessions_per_day=1, topics_per_session=1)
    package = create_package(api, ids["plan_id"])

    day_payload = {"topics": [topic_payload(ids["topic_ids"][0])]}
    stub_server.add("POST", "/api/chat", body=ollama_chat(json.dumps(day_payload)))
    job = generate(api, package["id"], scope="day", scope_id=ids["day_ids"][0])
    assert wait_job(api, job["id"])["status"] == "completed"

    program_payload = {"topics": [topic_payload(topic_id) for topic_id in ids["topic_ids"]]}
    stub_server.add("POST", "/api/chat", body=ollama_chat(json.dumps(program_payload)))
    job = generate(api, package["id"], scope="program")
    assert wait_job(api, job["id"])["status"] == "completed"

    stored = api.get(f"/api/v1/content/packages/{package['id']}/topics").json()
    assert len(stored) == 2


def test_section_regeneration_touches_only_requested_fields(
    api: TestClient, stub_server: StubServer
) -> None:
    configure_stub(api, stub_server)
    ids = build_plan(api)
    package = create_package(api, ids["plan_id"])
    topic_id = ids["topic_ids"][0]
    save_topic_content(
        api,
        package["id"],
        topic_id,
        introduction="Keep me",
        summary="Old summary",
    )

    payload = {"topics": [topic_payload(topic_id, introduction="Replace me", summary="New")]}
    stub_server.add("POST", "/api/chat", body=ollama_chat(json.dumps(payload)))
    job = generate(
        api,
        package["id"],
        scope="section",
        scope_id=topic_id,
        regenerate_sections=["summary"],
        force=True,
    )
    assert wait_job(api, job["id"])["status"] == "completed"

    content = api.get(f"/api/v1/content/packages/{package['id']}/topics/{topic_id}").json()
    assert content["summary"] == "New"
    assert content["introduction"] == "Keep me"


def test_manual_edits_are_preserved_until_forced(api: TestClient, stub_server: StubServer) -> None:
    configure_stub(api, stub_server)
    ids = build_plan(api)
    package = create_package(api, ids["plan_id"])
    topic_id = ids["topic_ids"][0]
    save_topic_content(api, package["id"], topic_id, introduction="My own words")

    payload = {"topics": [topic_payload(topic_id, introduction="AI replacement")]}
    stub_server.add("POST", "/api/chat", body=ollama_chat(json.dumps(payload)))

    job = generate(api, package["id"], scope="topic", scope_id=topic_id)
    finished = wait_job(api, job["id"])
    assert finished["status"] == "completed"
    assert "Preserved" in finished["result_summary"]
    content = api.get(f"/api/v1/content/packages/{package['id']}/topics/{topic_id}").json()
    assert content["introduction"] == "My own words"

    job = generate(api, package["id"], scope="topic", scope_id=topic_id, force=True)
    assert wait_job(api, job["id"])["status"] == "completed"
    content = api.get(f"/api/v1/content/packages/{package['id']}/topics/{topic_id}").json()
    assert content["introduction"] == "AI replacement"
    assert content["manually_edited"] is False


def test_invalid_ai_output_fails_the_job(api: TestClient, stub_server: StubServer) -> None:
    configure_stub(api, stub_server)
    ids = build_plan(api)
    package = create_package(api, ids["plan_id"])
    stub_server.add("POST", "/api/chat", body=ollama_chat("this is not JSON"))

    job = generate(api, package["id"], scope="topic", scope_id=ids["topic_ids"][0])
    finished = wait_job(api, job["id"])

    assert finished["status"] == "failed"
    assert finished["error_code"] in ("invalid_structured_output", "structured_output_invalid")
    stored = api.get(f"/api/v1/content/packages/{package['id']}/topics").json()
    assert stored == []


def test_empty_ai_output_fails_the_job(api: TestClient, stub_server: StubServer) -> None:
    configure_stub(api, stub_server)
    ids = build_plan(api)
    package = create_package(api, ids["plan_id"])
    stub_server.add("POST", "/api/chat", body=ollama_chat(json.dumps({"topics": []})))

    job = generate(api, package["id"], scope="topic", scope_id=ids["topic_ids"][0])
    finished = wait_job(api, job["id"])

    assert finished["status"] == "failed"
    assert finished["error_code"] == "invalid_ai_output"


def test_provider_failure_fails_the_job(api: TestClient, stub_server: StubServer) -> None:
    configure_stub(api, stub_server)
    ids = build_plan(api)
    package = create_package(api, ids["plan_id"])
    stub_server.add("POST", "/api/chat", status=500, body={"error": "boom"})

    job = generate(api, package["id"], scope="topic", scope_id=ids["topic_ids"][0])
    finished = wait_job(api, job["id"])

    assert finished["status"] == "failed"
    assert finished["error_code"]


def test_generation_can_be_cancelled(api: TestClient, stub_server: StubServer) -> None:
    configure_stub(api, stub_server)
    ids = build_plan(api)
    package = create_package(api, ids["plan_id"])
    payload = {"topics": [topic_payload(ids["topic_ids"][0])]}
    stub_server.add(
        "POST",
        "/api/chat",
        body=ollama_chat(json.dumps(payload)),
        delay=2.0,
    )

    job = generate(api, package["id"], scope="topic", scope_id=ids["topic_ids"][0])
    cancelled = api.post(f"/api/v1/content/jobs/{job['id']}/cancel")
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"

    time.sleep(0.5)
    assert api.get(f"/api/v1/content/jobs/{job['id']}").json()["status"] == "cancelled"


def test_generation_requires_an_approved_plan(api: TestClient, stub_server: StubServer) -> None:
    configure_stub(api, stub_server)
    ids = build_plan(api, approve=False)
    package = create_package(api, ids["plan_id"])

    response = api.post(
        f"/api/v1/content/packages/{package['id']}/generate",
        json={"scope": "topic", "scope_id": ids["topic_ids"][0]},
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "conflict"


def test_generation_requires_topics_in_scope(api: TestClient, stub_server: StubServer) -> None:
    configure_stub(api, stub_server)
    project_plan = build_plan(api)
    package = create_package(api, project_plan["plan_id"])
    # A plan with an empty day: create a second plan without topics.
    from tests.support.content_helpers import add_day, approve_plan, new_plan, new_project

    project_id = new_project(api)
    plan = new_plan(api, project_id)
    day = add_day(api, plan["id"])["days"][0]
    approve_plan(api, plan["id"])
    empty_package = create_package(api, plan["id"])

    response = api.post(
        f"/api/v1/content/packages/{empty_package['id']}/generate",
        json={"scope": "day", "scope_id": day["id"]},
    )
    assert response.status_code == 422
    assert package["id"] != empty_package["id"]


def test_cloud_generation_requires_consent(api: TestClient, stub_server: StubServer) -> None:
    ids = build_plan(api)
    package = create_package(api, ids["plan_id"])
    provider = api.post(
        "/api/v1/ai/providers",
        json={
            "kind": "openai",
            "label": "Cloud",
            "base_url": "https://api.example.test",
            "default_model": "gpt-4o-mini",
            "api_key": "test-key",
        },
    )
    assert provider.status_code == 201, provider.text

    response = api.post(
        f"/api/v1/content/packages/{package['id']}/generate",
        json={
            "scope": "topic",
            "scope_id": ids["topic_ids"][0],
            "mode": "cloud_only",
            "provider_id": provider.json()["id"],
        },
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "consent_required"
    assert stub_server.count("POST") == 0


def test_objectives_generation_replaces_only_proposals(
    api: TestClient, stub_server: StubServer
) -> None:
    configure_stub(api, stub_server)
    ids = build_plan(api)
    package = create_package(api, ids["plan_id"])
    topic_id = ids["topic_ids"][0]
    payload = {
        "objectives": [
            {
                "topic_id": topic_id,
                "description": "Apply a specified inspection method",
                "measurable_action": "Apply",
                "bloom_level": "apply",
                "assessment_method": "Practical",
                "priority": "high",
            }
        ]
    }
    stub_server.add("POST", "/api/chat", body=ollama_chat(json.dumps(payload)))

    job = generate(api, package["id"], scope="objectives", scope_id=topic_id)
    finished = wait_job(api, job["id"])

    assert finished["status"] == "completed"
    objectives = api.get(
        f"/api/v1/content/packages/{package['id']}/objectives?topic_id={topic_id}"
    ).json()
    assert len(objectives) == 1
    assert objectives[0]["bloom_level"] == "apply"
    assert objectives[0]["status"] == "proposed"


def test_guide_and_learner_material_generation(api: TestClient, stub_server: StubServer) -> None:
    configure_stub(api, stub_server)
    ids = build_plan(api)
    package = create_package(api, ids["plan_id"])
    session_id = ids["session_ids"][0]

    guide_payload = {
        "preparation": "Prepare the lab.",
        "materials": ["Slides"],
        "opening": "Welcome.",
        "sequence": [{"minutes": 45, "activity": "Teach", "notes": "Cover layers"}],
        "key_points": ["Encapsulation"],
        "suggested_explanations": ["Use the envelope analogy"],
        "questions": ["What is a layer?"],
        "expected_responses": ["A separation of concerns"],
        "misconceptions": ["Layers are physical"],
        "demonstration": "Trace a packet",
        "facilitation": "Walk the room",
        "time_management": "Keep to 45 minutes",
        "transitions": ["Move to the lab"],
        "knowledge_checks": ["Name three layers"],
        "closing": "Summarise.",
    }
    stub_server.add("POST", "/api/chat", body=ollama_chat(json.dumps(guide_payload)))
    job = generate(api, package["id"], scope="guide", scope_id=session_id)
    assert wait_job(api, job["id"])["status"] == "completed"
    guide = api.get(
        f"/api/v1/content/packages/{package['id']}/sessions/{session_id}/trainer-guide"
    ).json()
    assert guide["planned_minutes"] == 90
    assert guide["sequence_minutes"] == 45
    assert guide["fits_session"] is True
    assert guide["origin"] == "ai"

    material_payload = {
        "notes": "Learner notes.",
        "summaries": ["Layers separate concerns"],
        "definitions": ["Encapsulation: wrapping data"],
        "examples": ["A letter in an envelope"],
        "exercises": ["Label the layers"],
        "reference_list": ["Course handout"],
        "practice_questions": ["Which layer routes packets?"],
        "note_areas": "Space for notes",
    }
    stub_server.add("POST", "/api/chat", body=ollama_chat(json.dumps(material_payload)))
    job = generate(api, package["id"], scope="learner_materials", scope_id=session_id)
    assert wait_job(api, job["id"])["status"] == "completed"
    material = api.get(
        f"/api/v1/content/packages/{package['id']}/sessions/{session_id}/learner-material"
    ).json()
    assert material["notes"] == "Learner notes."
    assert material["include_answers"] is False
    assert material["visibility"] == "learner"


def test_assessment_generation_rejects_malformed_items(
    api: TestClient, stub_server: StubServer
) -> None:
    configure_stub(api, stub_server)
    ids = build_plan(api)
    package = create_package(api, ids["plan_id"])
    payload = {
        "questions": [
            {
                "kind": "multiple_choice",
                "text": "Which layer routes packets?",
                "options": [
                    {"text": "Layer 2", "is_correct": False},
                    {"text": "Layer 3", "is_correct": True},
                ],
                "difficulty": "intermediate",
                "points": 1,
                "learner_visible": True,
            },
            {
                "kind": "multiple_choice",
                "text": "Broken item",
                "options": [
                    {"text": "A", "is_correct": True},
                    {"text": "B", "is_correct": True},
                ],
            },
            {
                "kind": "short_answer",
                "text": "Explain encapsulation.",
                "correct_answer": "Wrapping data with headers.",
                "rubric": [{"criterion": "Accuracy", "points": 2}],
            },
        ]
    }
    stub_server.add("POST", "/api/chat", body=ollama_chat(json.dumps(payload)))

    job = generate(api, package["id"], scope="assessment", scope_id=ids["session_ids"][0])
    finished = wait_job(api, job["id"])

    assert finished["status"] == "completed"
    assert "2 assessment question" in finished["result_summary"]
    assert "Rejected 1" in finished["result_summary"]
    questions = api.get(
        f"/api/v1/content/packages/{package['id']}/questions" f"?session_id={ids['session_ids'][0]}"
    ).json()
    assert questions["total"] == 2
    choice = next(q for q in questions["items"] if q["kind"] == "multiple_choice")
    assert sum(1 for option in choice["options"] if option["is_correct"]) == 1
