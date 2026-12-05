"""OpenAI adapter behaviour, exercised over a real HTTP server with fake responses."""

from __future__ import annotations

import pytest
from app.ai.contracts import GenerationRequest, TaskKind
from app.ai.errors import (
    ProviderAuthError,
    ProviderModelMissingError,
    ProviderRateLimitError,
    ProviderResponseError,
    ProviderTimeoutError,
)
from app.ai.providers.openai import OpenAIAdapter
from tests.support.ai_stub import StubResponse, StubServer, openai_chat

SECRET = "sk-test-not-a-real-key-0123456789"


def _request() -> GenerationRequest:
    return GenerationRequest(
        task=TaskKind.QUIZ,
        prompt="Write three questions",
        system_prompt="You write assessments.",
        temperature=0.1,
        max_tokens=512,
        json_schema={"type": "object", "required": ["items"], "properties": {}},
    )


@pytest.fixture
def adapter(stub_server: StubServer) -> OpenAIAdapter:
    return OpenAIAdapter(
        base_url=stub_server.base_url, model="gpt-4o-mini", timeout=5, api_key=SECRET
    )


async def test_successful_inference_sends_bearer_token_and_returns_usage(
    adapter: OpenAIAdapter, stub_server: StubServer
) -> None:
    stub_server.add("POST", "/chat/completions", body=openai_chat("1. Question?"))

    result = await adapter.generate(_request())

    assert result.text == "1. Question?"
    assert result.usage.total_tokens == 30
    sent = stub_server.requests[-1]
    assert sent.headers["authorization"] == f"Bearer {SECRET}"
    assert sent.body["response_format"] == {"type": "json_object"}
    assert sent.body["messages"][0]["role"] == "system"


async def test_authentication_failure_is_not_retried(
    adapter: OpenAIAdapter, stub_server: StubServer
) -> None:
    stub_server.add("POST", "/chat/completions", status=401, body={"error": "bad key"})

    with pytest.raises(ProviderAuthError) as excinfo:
        await adapter.generate(_request())

    assert excinfo.value.retryable is False
    assert SECRET not in str(excinfo.value.message)
    assert SECRET not in str(excinfo.value.details)


async def test_rate_limit_reports_retry_after(
    adapter: OpenAIAdapter, stub_server: StubServer
) -> None:
    stub_server.add(
        "POST",
        "/chat/completions",
        status=429,
        body={"error": "slow down"},
        headers={"retry-after": "7"},
    )

    with pytest.raises(ProviderRateLimitError) as excinfo:
        await adapter.generate(_request())

    assert excinfo.value.details["retry_after_seconds"] == 7.0
    assert excinfo.value.retryable is True


async def test_timeout(stub_server: StubServer) -> None:
    stub_server.add(
        "POST",
        "/chat/completions",
        response=StubResponse(delay=2.0, body=openai_chat("late")),
    )
    adapter = OpenAIAdapter(
        base_url=stub_server.base_url, model="gpt-4o-mini", timeout=0.3, api_key=SECRET
    )

    with pytest.raises(ProviderTimeoutError):
        await adapter.generate(_request())


async def test_invalid_json_response(adapter: OpenAIAdapter, stub_server: StubServer) -> None:
    stub_server.add("POST", "/chat/completions", raw="not json at all")

    with pytest.raises(ProviderResponseError):
        await adapter.generate(_request())


async def test_missing_choices_is_a_response_error(
    adapter: OpenAIAdapter, stub_server: StubServer
) -> None:
    stub_server.add("POST", "/chat/completions", body={"model": "gpt-4o-mini"})

    with pytest.raises(ProviderResponseError):
        await adapter.generate(_request())


async def test_reasoning_only_response_explains_the_failure(
    adapter: OpenAIAdapter, stub_server: StubServer
) -> None:
    stub_server.add(
        "POST",
        "/chat/completions",
        body={
            "model": "gpt-4o-mini",
            "choices": [
                {
                    "message": {
                        "role": "assistant",
                        "content": None,
                        "reasoning_content": "thinking",
                    },
                    "finish_reason": "length",
                }
            ],
        },
    )

    with pytest.raises(ProviderResponseError, match="reasoning but no final content"):
        await adapter.generate(_request())


async def test_unknown_model_maps_to_model_missing(
    adapter: OpenAIAdapter, stub_server: StubServer
) -> None:
    stub_server.add("POST", "/chat/completions", status=404, body={"error": "no model"})

    with pytest.raises(ProviderModelMissingError):
        await adapter.generate(_request())


async def test_model_listing(adapter: OpenAIAdapter, stub_server: StubServer) -> None:
    stub_server.add(
        "GET",
        "/models",
        body={"data": [{"id": "gpt-4o-mini"}, {"id": "gpt-4o"}]},
    )

    models = await adapter.describe_models()

    assert [model.name for model in models] == ["gpt-4o-mini", "gpt-4o"]
    assert "chat" in models[0].capabilities
    assert "vision" not in models[0].capabilities


async def test_streaming_parses_sse(adapter: OpenAIAdapter, stub_server: StubServer) -> None:
    stub_server.add(
        "POST",
        "/chat/completions",
        response=StubResponse(
            lines=[
                'data: {"choices": [{"delta": {"content": "Hello"}}]}',
                'data: {"choices": [{"delta": {"content": " world"}}]}',
                "data: [DONE]",
            ]
        ),
    )

    chunks = [chunk async for chunk in adapter.stream(_request())]

    assert "".join(chunks) == "Hello world"


async def test_health_reports_failure_without_leaking_key(
    adapter: OpenAIAdapter, stub_server: StubServer
) -> None:
    stub_server.add("GET", "/models", status=401, body={"error": "bad key"})

    health = await adapter.health()

    assert health.available is False
    assert SECRET not in (health.error or "")
