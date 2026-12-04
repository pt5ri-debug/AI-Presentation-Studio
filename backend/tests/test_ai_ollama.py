"""Ollama adapter against a real loopback HTTP server."""

from __future__ import annotations

import httpx
import pytest
from app.ai.contracts import GenerationRequest, TaskKind
from app.ai.errors import (
    ProviderConnectionError,
    ProviderModelMissingError,
    ProviderResponseError,
    ProviderTimeoutError,
)
from app.ai.providers.ollama import OllamaAdapter
from tests.support.ai_stub import StubResponse, StubServer, ollama_chat, ollama_tags


def _request(prompt: str = "Explain recursion") -> GenerationRequest:
    return GenerationRequest(
        task=TaskKind.CONTENT,
        prompt=prompt,
        system_prompt="You are a trainer.",
        locale="en",
        temperature=0.2,
        max_tokens=256,
    )


@pytest.fixture
def adapter(stub_server: StubServer) -> OllamaAdapter:
    return OllamaAdapter(base_url=stub_server.base_url, model="llama3.1:8b", timeout=5)


async def test_service_unavailable_reports_health_failure() -> None:
    # Port 1 on loopback refuses connections on every supported platform.
    adapter = OllamaAdapter(base_url="http://127.0.0.1:1", model="llama3.1:8b", timeout=1)
    health = await adapter.health()
    assert health.available is False
    assert health.error


async def test_generate_when_service_is_down_raises_connection_error() -> None:
    adapter = OllamaAdapter(base_url="http://127.0.0.1:1", model="llama3.1:8b", timeout=1)
    with pytest.raises(ProviderConnectionError):
        await adapter.generate(_request())


async def test_connect_timeout_is_reported_as_connection_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Windows reports a closed loopback port as a connect timeout rather than
    # ECONNREFUSED, so both shapes must map to the same error.
    async def _timeout(*_args: object, **_kwargs: object) -> httpx.Response:
        raise httpx.ConnectTimeout("connect timed out")

    monkeypatch.setattr(httpx.AsyncClient, "request", _timeout)
    adapter = OllamaAdapter(base_url="http://127.0.0.1:1", model="llama3.1:8b", timeout=1)

    with pytest.raises(ProviderConnectionError):
        await adapter.generate(_request())


async def test_model_discovery_reads_tags(adapter: OllamaAdapter, stub_server: StubServer) -> None:
    stub_server.add("GET", "/api/tags", body=ollama_tags("llama3.1:8b", "qwen2.5:7b"))

    models = await adapter.describe_models()

    assert [model.name for model in models] == ["llama3.1:8b", "qwen2.5:7b"]
    assert models[0].family == "llama"
    assert models[0].parameter_size == "8.0B"
    assert models[0].quantization == "Q4_K_M"
    assert models[0].size_bytes == 4_661_224_676
    # Ollama does not report a context window in /api/tags, so none is claimed.
    assert models[0].context_window is None
    assert "chat" in models[0].capabilities


async def test_version_endpoint(adapter: OllamaAdapter, stub_server: StubServer) -> None:
    stub_server.add("GET", "/api/version", body={"version": "0.5.4"})
    assert await adapter.version() == "0.5.4"


async def test_successful_inference_returns_text_and_measured_usage(
    adapter: OllamaAdapter, stub_server: StubServer
) -> None:
    stub_server.add("POST", "/api/chat", body=ollama_chat("Recursion is self-reference."))

    result = await adapter.generate(_request())

    assert result.text == "Recursion is self-reference."
    assert result.provider_id == "ollama-local"
    assert result.model == "llama3.1:8b"
    assert result.usage.prompt_tokens == 12
    assert result.usage.completion_tokens == 34
    assert result.usage.total_tokens == 46

    sent = stub_server.requests[-1].body
    assert sent["model"] == "llama3.1:8b"
    assert sent["stream"] is False
    assert sent["messages"][0] == {"role": "system", "content": "You are a trainer."}
    assert sent["messages"][1]["content"] == "Explain recursion"
    assert sent["options"]["num_predict"] == 256


async def test_missing_model_is_reported(adapter: OllamaAdapter, stub_server: StubServer) -> None:
    stub_server.add(
        "POST",
        "/api/chat",
        status=404,
        body={"error": "model 'llama3.1:8b' not found"},
    )

    with pytest.raises(ProviderModelMissingError):
        await adapter.generate(_request())


async def test_timeout_is_reported(adapter: OllamaAdapter, stub_server: StubServer) -> None:
    stub_server.add("POST", "/api/chat", response=StubResponse(delay=2.0, body=ollama_chat("late")))
    slow = OllamaAdapter(base_url=stub_server.base_url, model="llama3.1:8b", timeout=0.3)

    with pytest.raises(ProviderTimeoutError):
        await slow.generate(_request())


async def test_malformed_response_is_rejected(
    adapter: OllamaAdapter, stub_server: StubServer
) -> None:
    stub_server.add("POST", "/api/chat", raw="<html>gateway error</html>")

    with pytest.raises(ProviderResponseError):
        await adapter.generate(_request())


async def test_response_without_content_is_rejected(
    adapter: OllamaAdapter, stub_server: StubServer
) -> None:
    stub_server.add("POST", "/api/chat", body={"model": "llama3.1:8b", "done": True})

    with pytest.raises(ProviderResponseError):
        await adapter.generate(_request())


async def test_streaming_yields_chunks(adapter: OllamaAdapter, stub_server: StubServer) -> None:
    lines = [
        '{"message": {"content": "Recursion "}, "done": false}',
        '{"message": {"content": "is "}, "done": false}',
        '{"message": {"content": "self-reference."}, "done": false}',
        '{"message": {"content": ""}, "done": true}',
    ]
    stub_server.add("POST", "/api/chat", response=StubResponse(lines=lines))

    chunks = [chunk async for chunk in adapter.stream(_request())]

    assert chunks == ["Recursion ", "is ", "self-reference."]
    assert stub_server.requests[-1].body["stream"] is True


async def test_health_is_available_when_tags_respond(
    adapter: OllamaAdapter, stub_server: StubServer
) -> None:
    stub_server.add("GET", "/api/tags", body=ollama_tags("llama3.1:8b"))

    health = await adapter.health()

    assert health.available is True
    assert health.latency_ms is not None
    assert health.provider_id == "ollama-local"


async def test_health_is_unavailable_on_server_error(
    adapter: OllamaAdapter, stub_server: StubServer
) -> None:
    stub_server.add("GET", "/api/tags", status=500, body={"error": "boom"})

    health = await adapter.health()

    assert health.available is False
    assert health.error is not None
