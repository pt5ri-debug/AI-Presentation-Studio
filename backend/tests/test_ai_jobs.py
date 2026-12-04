"""Job lifecycle: completion, retries, timeouts, cancellation, restart recovery."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from app.ai.secrets import MemorySecretStore
from app.db.engine import Database
from app.domain.repositories.ai import AIRepository
from app.domain.schemas.ai import AIProviderUpdate, AITaskCreate
from app.services.ai import AIService
from tests.support.ai_stub import StubResponse, StubServer, ollama_chat, ollama_tags


@pytest.fixture
def service(tmp_path: Path, stub_server: StubServer) -> Iterator[AIService]:
    db = Database(tmp_path / "ai.db")
    db.initialize()
    ai = AIService(AIRepository(db), MemorySecretStore(), retry_base_delay=0.0)
    ai.startup()
    ai.update_provider(
        "ollama-local",
        AIProviderUpdate(base_url=stub_server.base_url, default_model="llama3.1:8b", max_retries=0),
    )
    yield ai


def _task(**kwargs) -> AITaskCreate:
    payload = {
        "task": "content",
        "prompt": "Explain variables",
        "locale": "en",
        "mode": "local_only",
        "timeout_seconds": 5,
    }
    payload.update(kwargs)
    return AITaskCreate(**payload)


async def test_job_completes_and_records_measured_usage(
    service: AIService, stub_server: StubServer
) -> None:
    stub_server.add("POST", "/api/chat", body=ollama_chat("Variables hold values."))

    task = await service.create_task(_task())
    assert task.status == "pending"

    finished = await service.jobs.wait(task.id)

    assert finished.status == "completed"
    assert finished.result_text == "Variables hold values."
    assert finished.provider_id == "ollama-local"
    assert finished.started_at is not None and finished.finished_at is not None
    assert [run.status for run in finished.runs] == ["completed"]

    usage = service.usage_report().items[0]
    assert usage.success is True
    assert usage.usage_source == "measured"
    assert usage.total_tokens == 46
    assert usage.estimated_cost_usd is None
    assert usage.cost_source == "none"


async def test_job_failure_is_recorded(service: AIService, stub_server: StubServer) -> None:
    stub_server.add("POST", "/api/chat", status=500, body={"error": "boom"})

    task = await service.create_task(_task())
    finished = await service.jobs.wait(task.id)

    assert finished.status == "failed"
    assert finished.error_code == "provider_unavailable"
    assert finished.error_message
    assert service.usage_report().items[0].success is False
    assert service.usage_report().items[0].error_category == "unavailable"


async def test_retry_then_success(service: AIService, stub_server: StubServer) -> None:
    stub_server.add_sequence(
        "POST",
        "/api/chat",
        [
            StubResponse(status=503, body={"error": "warming up"}),
            StubResponse(body=ollama_chat("Second attempt worked.")),
        ],
    )
    service.update_provider("ollama-local", AIProviderUpdate(max_retries=2))

    task = await service.create_task(_task())
    finished = await service.jobs.wait(task.id)

    assert finished.status == "completed"
    assert [run.status for run in finished.runs] == ["failed", "completed"]
    assert finished.attempts >= 1


async def test_timeout_marks_the_task_timed_out(
    service: AIService, stub_server: StubServer
) -> None:
    stub_server.add("POST", "/api/chat", response=StubResponse(delay=2.0, body=ollama_chat("late")))

    task = await service.create_task(_task(timeout_seconds=0.3))
    finished = await service.jobs.wait(task.id, limit_seconds=15)

    assert finished.status == "timed_out"
    assert finished.runs[0].error_category == "timeout"


async def test_cancellation(service: AIService, stub_server: StubServer) -> None:
    stub_server.add("POST", "/api/chat", response=StubResponse(delay=3.0, body=ollama_chat("slow")))

    task = await service.create_task(_task(timeout_seconds=30))
    cancelled = await service.cancel_task(task.id)

    assert cancelled.status == "cancelled"
    final = service.get_task(task.id)
    assert final.status == "cancelled"
    assert final.error_code == "cancelled"


async def test_cancelling_a_finished_task_is_a_no_op(
    service: AIService, stub_server: StubServer
) -> None:
    stub_server.add("POST", "/api/chat", body=ollama_chat("done"))

    task = await service.create_task(_task())
    await service.jobs.wait(task.id)

    again = await service.cancel_task(task.id)

    assert again.status == "completed"


async def test_duplicate_submission_is_prevented(
    service: AIService, stub_server: StubServer
) -> None:
    stub_server.add("POST", "/api/chat", body=ollama_chat("once"))

    first = await service.create_task(_task(idempotency_key="same-key"))
    second = await service.create_task(_task(idempotency_key="same-key"))

    assert first.id == second.id
    await service.jobs.wait(first.id)
    tasks = service.list_tasks()
    assert tasks.total == 1


async def test_restart_recovery_marks_running_tasks_failed(
    service: AIService, stub_server: StubServer
) -> None:
    stub_server.add("POST", "/api/chat", body=ollama_chat("ok"))
    repo = service.repo
    orphan = repo.create_task(
        {
            "task": "content",
            "mode": "local_only",
            "provider_id": "ollama-local",
            "request_json": '{"prompt": "orphan"}',
            "timeout_seconds": 5,
            "max_attempts": 1,
        }
    )
    repo.update_task(orphan.id, {"status": "running"})

    service.startup()  # simulates a fresh process

    recovered = service.get_task(orphan.id)
    assert recovered.status == "failed"
    assert recovered.error_code == "interrupted"


async def test_prompt_version_is_pinned_to_the_task(
    service: AIService, stub_server: StubServer
) -> None:
    stub_server.add("POST", "/api/chat", body=ollama_chat("ok"))
    stub_server.add("GET", "/api/tags", body=ollama_tags("llama3.1:8b"))

    task = await service.create_task(
        _task(prompt=None, template_key="content", template_variables={"topic": "Loops"})
    )
    finished = await service.jobs.wait(task.id)

    assert finished.status == "completed"
    assert finished.prompt_template_id is not None
    assert finished.prompt_version == 1
    sent = stub_server.requests[-1].body
    assert "Loops" in sent["messages"][-1]["content"]
    assert "<<<CONTENT>>>" in sent["messages"][-1]["content"]


async def test_structured_output_is_validated_and_parsed(
    service: AIService, stub_server: StubServer
) -> None:
    schema = {
        "type": "object",
        "required": ["items"],
        "properties": {"items": {"type": "array", "items": {"type": "string"}}},
    }
    stub_server.add("POST", "/api/chat", body=ollama_chat('{"items": ["a", "b"]}'))

    task = await service.create_task(_task(json_schema=schema))
    finished = await service.jobs.wait(task.id)

    assert finished.status == "completed"
    assert finished.result_json == {"items": ["a", "b"]}


async def test_structured_output_is_repaired_once(
    service: AIService, stub_server: StubServer
) -> None:
    schema = {"type": "object", "required": ["items"]}
    stub_server.add_sequence(
        "POST",
        "/api/chat",
        [
            StubResponse(body=ollama_chat("not json")),
            StubResponse(body=ollama_chat('{"items": []}')),
        ],
    )

    task = await service.create_task(_task(json_schema=schema))
    finished = await service.jobs.wait(task.id)

    assert finished.status == "completed"
    assert finished.result_json == {"items": []}
    assert stub_server.count("POST") == 2
    assert "could not be parsed" in stub_server.requests[-1].body["messages"][-1]["content"]


async def test_unrepairable_structured_output_fails(
    service: AIService, stub_server: StubServer
) -> None:
    schema = {"type": "object", "required": ["items"]}
    stub_server.add("POST", "/api/chat", body=ollama_chat("still not json"))

    task = await service.create_task(_task(json_schema=schema))
    finished = await service.jobs.wait(task.id)

    assert finished.status == "failed"
    assert finished.error_code == "invalid_structured_output"
