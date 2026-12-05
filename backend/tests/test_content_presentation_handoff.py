"""The content engine's generated output must reach the presentation engine."""

from __future__ import annotations

import json
import time
from typing import Any

from fastapi.testclient import TestClient
from tests.support.content_helpers import build_plan, create_package
from tests.support.llama_stub import NativeLlama, configure_native_api
from tests.support.presentation_helpers import (
    generate_presentation,
    new_presentation,
    plan_presentation,
)

TERMINAL = ("completed", "failed", "cancelled")


def _wait_for_job(api: TestClient, job_id: str, timeout: float = 15.0) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        job = api.get(f"/api/v1/content/jobs/{job_id}").json()
        if job["status"] in TERMINAL:
            return job
        time.sleep(0.05)
    raise AssertionError(f"job {job_id} did not finish")


def _topic_payload(topic_id: str) -> dict[str, Any]:
    return {
        "topic_id": topic_id,
        "title": "Generated topic",
        "introduction": "Generated introduction for the deck.",
        "key_concepts": ["first concept", "second concept"],
        "detailed_explanation": "A detailed explanation written for the trainer.",
        "procedures": ["Step one", "Step two"],
        "common_mistakes": ["Skipping verification"],
        "best_practices": ["Verify before deploying"],
        "key_takeaways": ["Layers separate concerns"],
        "summary": "Generated summary.",
    }


def test_ai_generated_content_is_planned_and_rendered_in_the_deck(
    api: TestClient, native_llama: NativeLlama
) -> None:
    configure_native_api(api, native_llama)
    ids = build_plan(api)
    package = create_package(api, ids["plan_id"])
    topic_id = ids["topic_ids"][0]

    native_llama.respond(json.dumps({"topics": [_topic_payload(topic_id)]}))
    response = api.post(
        f"/api/v1/content/packages/{package['id']}/generate",
        json={"scope": "topic", "scope_id": topic_id},
    )
    assert response.status_code == 202, response.text
    assert _wait_for_job(api, response.json()["id"])["status"] == "completed"

    presentation = new_presentation(api, {**ids, "package_id": package["id"]})
    plan = plan_presentation(api, presentation["id"])
    planned_titles = [slide["title"] for slide in plan["slides"]]
    assert "Generated topic" in planned_titles

    detail = generate_presentation(api, presentation["id"])
    slide = next(item for item in detail["slides"] if item["title"] == "Generated topic")
    rendered = json.dumps(slide["elements"], ensure_ascii=False)
    assert "Generated introduction for the deck." in rendered
