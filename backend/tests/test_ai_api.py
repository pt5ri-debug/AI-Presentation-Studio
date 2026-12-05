"""End-to-end HTTP tests for the AI endpoints against the real application."""

from __future__ import annotations

import time

from fastapi.testclient import TestClient
from tests.support.ai_stub import StubServer, openai_chat
from tests.support.llama_stub import NativeLlama, configure_native_api, local_provider_id

API_KEY = "sk-test-endpoint-key-999"


def _wait_for_task(api: TestClient, task_id: str, timeout: float = 15.0) -> dict:
    deadline = time.monotonic() + timeout
    body: dict = {}
    while time.monotonic() < deadline:
        response = api.get(f"/api/v1/ai/tasks/{task_id}")
        assert response.status_code == 200, response.text
        body = response.json()
        if body["status"] not in ("pending", "running"):
            return body
        time.sleep(0.05)
    raise AssertionError(f"task {task_id} did not finish: {body}")


def test_ai_endpoints_require_the_app_token(client: TestClient) -> None:
    response = client.get("/api/v1/ai/providers")

    assert response.status_code == 401


def test_default_local_provider_exists(api: TestClient) -> None:
    response = api.get("/api/v1/ai/providers")

    assert response.status_code == 200
    providers = response.json()["items"]
    local = next(item for item in providers if item["kind"] == "llama_cpp")
    assert local["id"] == "llama-cpp-local"
    assert local["base_url"] is None
    assert local["has_credential"] is False


def test_provider_crud_and_connection_test(api: TestClient, native_llama: NativeLlama) -> None:
    native_llama.add_model("qwen2.5-7b.Q4_K_M.gguf")
    provider_id = configure_native_api(api, native_llama)

    tested = api.post(f"/api/v1/ai/providers/{provider_id}/test")

    assert tested.status_code == 200
    body = tested.json()
    assert body["ok"] is True
    assert body["model_count"] == 2

    models = api.get("/api/v1/ai/models").json()["items"]
    assert {model["name"] for model in models} == {"test-model.gguf", "qwen2.5-7b.Q4_K_M.gguf"}
    assert models[0]["source"] == "discovered"
    assert models[0]["quantization"] == "Q4_K_M"


def test_local_status_and_refresh(api: TestClient, native_llama: NativeLlama) -> None:
    configure_native_api(api, native_llama)

    status = api.get("/api/v1/ai/local/status")

    assert status.status_code == 200
    body = status.json()
    assert body["engine_available"] is True
    assert body["models_dir"] == str(native_llama.models_dir)
    assert body["models"] == ["test-model.gguf"]
    assert body["selected_model"] == "test-model.gguf"

    native_llama.add_model("mistral-7b.gguf")
    refreshed = api.post("/api/v1/ai/local/refresh")

    assert refreshed.status_code == 200
    assert [model["name"] for model in refreshed.json()["items"]] == [
        "mistral-7b.gguf",
        "test-model.gguf",
    ]


def test_saving_a_models_folder_never_scans(
    api: TestClient, native_llama: NativeLlama, monkeypatch, tmp_path
) -> None:
    configure_native_api(api, native_llama)

    def fail_scan(*args, **kwargs):
        raise AssertionError("saving settings must not scan the folder")

    monkeypatch.setattr("app.services.ai.discover_gguf_models", fail_scan)
    folder = tmp_path / "other-models"
    folder.mkdir()

    response = api.put("/api/v1/ai/settings", json={"local_models_dir": str(folder)})

    assert response.status_code == 200, response.text
    status = api.get("/api/v1/ai/local/status").json()
    assert status["models"] == []
    assert "Scan models" in status["message"]


def test_local_status_reports_missing_models_folder(api: TestClient) -> None:
    status = api.get("/api/v1/ai/local/status")

    assert status.status_code == 200
    assert status.json()["models_dir"] is None
    assert status.json()["message"]


def test_cloud_provider_is_stored_without_exposing_the_key(
    api: TestClient, stub_server: StubServer
) -> None:
    created = api.post(
        "/api/v1/ai/providers",
        json={
            "kind": "openai",
            "label": "OpenAI",
            "base_url": stub_server.base_url,
            "default_model": "gpt-4o-mini",
            "api_key": API_KEY,
        },
    )

    assert created.status_code == 201, created.text
    body = created.json()
    assert body["id"] == "openai"
    assert body["has_credential"] is True
    assert API_KEY not in created.text

    stub_server.add("GET", "/models", body={"data": [{"id": "gpt-4o-mini"}]})
    tested = api.post(f"/api/v1/ai/providers/{body['id']}/test")

    assert tested.status_code == 200
    assert tested.json()["ok"] is True
    assert stub_server.requests[-1].headers["authorization"] == f"Bearer {API_KEY}"


def test_duplicate_provider_is_rejected(api: TestClient, stub_server: StubServer) -> None:
    payload = {"kind": "openai", "label": "Cloud", "base_url": stub_server.base_url}
    assert api.post("/api/v1/ai/providers", json=payload).status_code == 201

    again = api.post("/api/v1/ai/providers", json=payload)

    assert again.status_code == 409
    assert again.json()["error"]["code"] == "conflict"


def test_unsupported_provider_kind_is_rejected(api: TestClient) -> None:
    response = api.post("/api/v1/ai/providers", json={"kind": "anthropic", "label": "Claude"})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_failed"


def test_delete_provider(api: TestClient, stub_server: StubServer) -> None:
    created = api.post(
        "/api/v1/ai/providers",
        json={"kind": "openai", "label": "Temp", "base_url": stub_server.base_url},
    ).json()

    deleted = api.delete(f"/api/v1/ai/providers/{created['id']}")

    assert deleted.status_code == 204
    assert api.get(f"/api/v1/ai/providers/{created['id']}").status_code == 404


def test_settings_roundtrip_and_local_only_lock(api: TestClient) -> None:
    current = api.get("/api/v1/ai/settings").json()
    assert current["mode"] == "local_only"
    assert current["local_only_locked"] is False

    updated = api.put(
        "/api/v1/ai/settings",
        json={"local_only_locked": True, "max_context_chars": 5000},
    )

    assert updated.status_code == 200
    assert updated.json()["local_only_locked"] is True
    assert updated.json()["max_context_chars"] == 5000

    blocked = api.put("/api/v1/ai/settings", json={"mode": "cloud_only"})

    assert blocked.status_code == 409
    assert blocked.json()["error"]["code"] == "local_only_enforced"


def test_routing_rule_upsert(api: TestClient) -> None:
    response = api.put(
        "/api/v1/ai/routing/quiz",
        json={"mode": "local_only", "model": "llama3.1:8b", "allow_fallback": False},
    )

    assert response.status_code == 200
    assert response.json()["task"] == "quiz"
    assert response.json()["model"] == "llama3.1:8b"

    rules = api.get("/api/v1/ai/routing").json()["items"]
    assert any(rule["task"] == "quiz" for rule in rules)


def test_prompt_listing_and_new_version(api: TestClient) -> None:
    prompts = api.get("/api/v1/ai/prompts").json()["items"]
    assert len(prompts) == 30
    arabic = next(item for item in prompts if item["locale"] == "ar" and item["key"] == "content")

    updated = api.put(
        f"/api/v1/ai/prompts/{arabic['id']}",
        json={
            "system_prompt": "أنت مدرب تقني دقيق.",
            "user_template": "<<<CONTENT>>>\n{topic}\n<<<END CONTENT>>>",
            "notes": "نسخة مختصرة",
        },
    )

    assert updated.status_code == 200
    assert updated.json()["active_version"] == 2
    assert updated.json()["version"]["notes"] == "نسخة مختصرة"


def test_invalid_prompt_update_is_rejected(api: TestClient) -> None:
    prompt = api.get("/api/v1/ai/prompts").json()["items"][0]

    response = api.put(
        f"/api/v1/ai/prompts/{prompt['id']}",
        json={"system_prompt": "x", "user_template": "no placeholder"},
    )

    assert response.status_code == 422


def test_local_task_runs_end_to_end(api: TestClient, native_llama: NativeLlama) -> None:
    provider_id = configure_native_api(api, native_llama)
    native_llama.respond("Variables are named slots.")

    created = api.post(
        "/api/v1/ai/tasks",
        json={"task": "content", "prompt": "Explain variables", "mode": "local_only"},
    )

    assert created.status_code == 202, created.text
    finished = _wait_for_task(api, created.json()["id"])

    assert finished["status"] == "completed"
    assert finished["result_text"] == "Variables are named slots."
    assert finished["provider_id"] == provider_id
    assert finished["runs"][0]["status"] == "completed"

    usage = api.get("/api/v1/ai/usage").json()
    assert usage["summary"]["total_runs"] >= 1
    assert usage["items"][0]["usage_source"] == "measured"


def test_task_uses_template_and_records_version(api: TestClient, native_llama: NativeLlama) -> None:
    configure_native_api(api, native_llama)
    native_llama.respond("اهداف تعليمية")

    created = api.post(
        "/api/v1/ai/tasks",
        json={
            "task": "objectives",
            "template_key": "objectives",
            "template_variables": {"topic": "الشبكات"},
            "locale": "ar",
            "mode": "local_only",
        },
    )
    finished = _wait_for_task(api, created.json()["id"])

    assert finished["status"] == "completed"
    assert finished["prompt_version"] == 1
    sent = native_llama.requests[-1]
    assert "الشبكات" in sent["messages"][-1]["content"]
    assert "أجب بالعربية" in sent["messages"][0]["content"]


def test_cloud_task_requires_consent_through_the_api(
    api: TestClient, stub_server: StubServer
) -> None:
    provider = api.post(
        "/api/v1/ai/providers",
        json={
            "kind": "openai",
            "label": "Cloud",
            "base_url": stub_server.base_url,
            "default_model": "gpt-4o-mini",
            "api_key": API_KEY,
        },
    ).json()
    api.put("/api/v1/ai/settings", json={"local_only_locked": False})

    refused = api.post(
        "/api/v1/ai/tasks",
        json={"task": "content", "prompt": "Hello", "mode": "cloud_only"},
    )

    assert refused.status_code == 403
    body = refused.json()["error"]
    assert body["code"] == "consent_required"
    assert body["details"]["provider_id"] == provider["id"]
    assert body["details"]["data_summary"]


def test_consent_then_cloud_task_completes(api: TestClient, stub_server: StubServer) -> None:
    provider = api.post(
        "/api/v1/ai/providers",
        json={
            "kind": "openai",
            "label": "Cloud",
            "base_url": stub_server.base_url,
            "default_model": "gpt-4o-mini",
            "api_key": API_KEY,
        },
    ).json()
    consent = api.post(
        "/api/v1/ai/consent",
        json={
            "provider_id": provider["id"],
            "purpose": "Generate training content",
            "data_summary": "Prompt text only.",
        },
    )
    assert consent.status_code == 201, consent.text
    stub_server.add("POST", "/chat/completions", body=openai_chat("Cloud answer"))

    created = api.post(
        "/api/v1/ai/tasks",
        json={"task": "content", "prompt": "Hello", "mode": "cloud_only"},
    )
    finished = _wait_for_task(api, created.json()["id"])

    assert finished["status"] == "completed"
    assert finished["result_text"] == "Cloud answer"

    revoked = api.delete(f"/api/v1/ai/consent/{consent.json()['id']}")
    assert revoked.status_code == 200
    assert revoked.json()["granted"] is False

    blocked = api.post(
        "/api/v1/ai/tasks",
        json={"task": "content", "prompt": "Hello", "mode": "cloud_only"},
    )
    assert blocked.status_code == 403


def test_task_preview(api: TestClient) -> None:
    preview = api.post(
        "/api/v1/ai/tasks/preview",
        json={"task": "content", "prompt": "Hello", "mode": "local_only"},
    )

    assert preview.status_code == 200
    assert preview.json()["provider_id"] == local_provider_id(api)
    assert preview.json()["requires_consent"] is False


def test_task_listing_and_cancellation(api: TestClient, native_llama: NativeLlama) -> None:
    configure_native_api(api, native_llama)
    native_llama.respond("slow", delay=3.0)

    created = api.post(
        "/api/v1/ai/tasks",
        json={"task": "content", "prompt": "slow", "mode": "local_only", "timeout_seconds": 30},
    ).json()

    cancelled = api.post(f"/api/v1/ai/tasks/{created['id']}/cancel")

    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"

    listing = api.get("/api/v1/ai/tasks?limit=10").json()
    assert listing["total"] >= 1


def test_unknown_task_returns_404(api: TestClient) -> None:
    response = api.get("/api/v1/ai/tasks/does-not-exist")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_phase_two_data_survives_the_ai_migration(api: TestClient) -> None:
    project = api.post(
        "/api/v1/projects",
        json={"name": "Legacy course", "description": "kept"},
    ).json()

    providers = api.get("/api/v1/ai/providers")
    assert providers.status_code == 200

    again = api.get(f"/api/v1/projects/{project['id']}")

    assert again.status_code == 200
    assert again.json()["name"] == "Legacy course"
