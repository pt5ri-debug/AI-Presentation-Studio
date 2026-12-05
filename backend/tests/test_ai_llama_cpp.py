"""Native llama.cpp adapter: discovery, path safety, inference and streaming."""

from __future__ import annotations

import asyncio
import sys

import pytest
from app.ai.contracts import GenerationRequest, TaskKind
from app.ai.errors import (
    ContextTooLargeError,
    ProviderModelMissingError,
    ProviderResponseError,
    ProviderTimeoutError,
)
from app.ai.local_models import discover_gguf_models
from app.ai.providers.llama_cpp import (
    LlamaCppAdapter,
    _is_illegal_instruction,
    loaded_model_names,
    shutdown_models,
)
from tests.support.llama_stub import NativeLlama


def _request(prompt: str = "Explain recursion", **kwargs) -> GenerationRequest:
    kwargs.setdefault("max_tokens", 256)
    return GenerationRequest(
        task=TaskKind.CONTENT,
        prompt=prompt,
        system_prompt="You are a trainer.",
        locale="en",
        temperature=0.2,
        **kwargs,
    )


@pytest.fixture
def adapter(native_llama: NativeLlama) -> LlamaCppAdapter:
    return LlamaCppAdapter(
        models_dir=native_llama.models_dir,
        model="test-model.gguf",
        context_window=4096,
        timeout=5,
    )


def test_engine_status_reports_a_missing_package(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    monkeypatch.setitem(sys.modules, "llama_cpp", None)
    adapter = LlamaCppAdapter(models_dir=tmp_path, model="x.gguf")
    import asyncio

    health = asyncio.run(adapter.health())
    assert health.available is False
    assert "not installed" in (health.error or "")


async def test_model_discovery_reads_gguf_files(
    adapter: LlamaCppAdapter, native_llama: NativeLlama
) -> None:
    native_llama.add_model("nested/qwen2.5-7b.Q4_K_M.gguf")

    models = await adapter.describe_models()

    assert [model.name for model in models] == [
        "nested/qwen2.5-7b.Q4_K_M.gguf",
        "test-model.gguf",
    ]
    assert models[0].quantization == "Q4_K_M"
    assert models[0].context_window == 4096
    assert "chat" in models[0].capabilities


async def test_missing_model_is_reported(adapter: LlamaCppAdapter) -> None:
    adapter.model = "missing.gguf"
    with pytest.raises(ProviderModelMissingError):
        await adapter.generate(_request())


async def test_model_path_cannot_escape_the_models_folder(adapter: LlamaCppAdapter) -> None:
    adapter.model = "../outside.gguf"
    with pytest.raises(ProviderModelMissingError):
        await adapter.generate(_request())


async def test_successful_inference_returns_text_and_measured_usage(
    adapter: LlamaCppAdapter, native_llama: NativeLlama
) -> None:
    native_llama.respond("Recursion is self-reference.")

    result = await adapter.generate(_request())

    assert result.text == "Recursion is self-reference."
    assert result.provider_id == "llama-cpp-local"
    assert result.model == "test-model.gguf"
    assert result.usage.prompt_tokens == 12
    assert result.usage.completion_tokens == 34
    assert result.usage.total_tokens == 46

    sent = native_llama.requests[-1]
    assert sent["messages"][0] == {"role": "system", "content": "You are a trainer."}
    assert sent["messages"][1]["content"] == "Explain recursion"
    assert sent["max_tokens"] == 256
    assert sent["stream"] is True


async def test_json_schema_requests_json_object_output(
    adapter: LlamaCppAdapter, native_llama: NativeLlama
) -> None:
    native_llama.respond('{"items": []}')

    await adapter.generate(_request(json_schema={"type": "object"}))

    assert native_llama.requests[-1]["response_format"] == {"type": "json_object"}


async def test_native_runtime_failure_is_reported(
    adapter: LlamaCppAdapter, native_llama: NativeLlama
) -> None:
    native_llama.fail(RuntimeError("bad gguf"))

    with pytest.raises(ProviderResponseError):
        await adapter.generate(_request())


async def test_timeout_is_reported(adapter: LlamaCppAdapter, native_llama: NativeLlama) -> None:
    native_llama.respond("late", delay=2.0)
    slow = LlamaCppAdapter(
        models_dir=native_llama.models_dir,
        model="test-model.gguf",
        timeout=0.3,
    )

    with pytest.raises(ProviderTimeoutError):
        await slow.generate(_request())


async def test_completion_tokens_are_capped_to_the_context_window(
    adapter: LlamaCppAdapter, native_llama: NativeLlama
) -> None:
    native_llama.respond("ok")

    await adapter.generate(_request(max_tokens=100_000))

    sent = native_llama.requests[-1]
    assert 0 < sent["max_tokens"] < adapter.context_window


async def test_prompt_larger_than_context_is_reported_clearly(native_llama: NativeLlama) -> None:
    adapter = LlamaCppAdapter(
        models_dir=native_llama.models_dir,
        model="test-model.gguf",
        context_window=512,
    )

    with pytest.raises(ContextTooLargeError, match="context window"):
        await adapter.generate(_request(prompt="x" * 4_000))

    assert native_llama.requests == []


async def test_timeout_stops_the_native_loop_before_the_next_call(
    adapter: LlamaCppAdapter, native_llama: NativeLlama
) -> None:
    native_llama.respond("one two three four five six", stream_delay=0.2)
    adapter.timeout = 0.3

    with pytest.raises(ProviderTimeoutError):
        await adapter.generate(_request())

    native_llama.respond("next")
    adapter.timeout = 5.0
    result = await asyncio.wait_for(adapter.generate(_request()), timeout=2.0)

    assert result.text == "next"


async def test_native_context_error_is_reported_as_context_too_large(
    adapter: LlamaCppAdapter, native_llama: NativeLlama
) -> None:
    native_llama.fail(ValueError("Requested tokens (9000) exceed context window of 8192"))

    with pytest.raises(ContextTooLargeError, match="context window"):
        await adapter.generate(_request())


async def test_reasoning_only_response_explains_the_failure(
    adapter: LlamaCppAdapter, native_llama: NativeLlama
) -> None:
    native_llama.respond_reasoning_only("thinking forever")
    native_llama.respond("")

    with pytest.raises(ProviderResponseError, match="reasoning but no final content"):
        await adapter.generate(_request())


async def test_reasoning_only_response_falls_back_to_plain_completion(
    adapter: LlamaCppAdapter, native_llama: NativeLlama
) -> None:
    native_llama.respond_reasoning_only("thinking forever")
    native_llama.respond("final answer")

    result = await adapter.generate(_request())

    assert result.text == "final answer"
    assert native_llama.requests[-1]["plain"] is True


async def test_model_without_chat_support_falls_back_to_plain_completion(
    adapter: LlamaCppAdapter, native_llama: NativeLlama
) -> None:
    native_llama.fail(ValueError("This model does not support chat completion"))
    native_llama.respond("plain answer")

    result = await adapter.generate(_request())

    assert result.text == "plain answer"
    assert native_llama.requests[-1]["plain"] is True


async def test_json_mode_is_retried_without_response_format(
    adapter: LlamaCppAdapter, native_llama: NativeLlama
) -> None:
    native_llama.reject_response_format = True
    native_llama.respond("plain json")

    result = await adapter.generate(_request(json_schema={"type": "object"}))

    assert result.text == "plain json"
    assert len(native_llama.requests) == 2
    assert native_llama.requests[0]["response_format"] == {"type": "json_object"}
    assert native_llama.requests[1]["response_format"] is None


async def test_streaming_yields_chunks(adapter: LlamaCppAdapter, native_llama: NativeLlama) -> None:
    native_llama.respond("Recursion is self-reference.")

    chunks = [chunk async for chunk in adapter.stream(_request())]

    assert "".join(chunks).strip() == "Recursion is self-reference."
    assert native_llama.requests[-1]["stream"] is True


async def test_health_reports_ready_when_the_selected_file_exists(
    adapter: LlamaCppAdapter,
) -> None:
    health = await adapter.health()

    assert health.available is True
    assert health.model_count == 1
    assert health.latency_ms is not None


async def test_shutdown_releases_cached_models(adapter: LlamaCppAdapter) -> None:
    await adapter.generate(_request())
    assert loaded_model_names() == ["test-model.gguf"]

    shutdown_models()

    assert loaded_model_names() == []


def test_illegal_instruction_detection() -> None:
    class NativeError(Exception):
        pass

    error = NativeError("[WinError -1073741795] Windows Error 0xc000001d")
    error.winerror = -1073741795

    assert _is_illegal_instruction(error)
    assert _is_illegal_instruction(OSError("Windows Error 0xc000001d"))
    assert not _is_illegal_instruction(OSError("access denied"))


def test_discovery_skips_noise_directories(tmp_path) -> None:
    (tmp_path / "models").mkdir()
    (tmp_path / "models" / "good.gguf").write_bytes(b"GGUF")
    for noise in ("node_modules", ".git", "__pycache__", "Windows"):
        (tmp_path / noise).mkdir()
        (tmp_path / noise / "bad.gguf").write_bytes(b"GGUF")

    models = discover_gguf_models(tmp_path, context_window=4096)

    assert [model.name for model in models] == ["models/good.gguf"]


def test_discovery_caps_the_number_of_models(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.ai.local_models.MAX_MODELS", 2)
    for index in range(5):
        (tmp_path / f"model-{index}.gguf").write_bytes(b"GGUF")

    models = discover_gguf_models(tmp_path, context_window=4096)

    assert len(models) == 2
