from __future__ import annotations

import pytest
from app.ai.contracts import (
    AIProvider,
    GenerationRequest,
    GenerationResult,
    ProviderConfig,
    ProviderHealth,
    ProviderKind,
    ProviderRegistry,
    TaskKind,
    TokenUsage,
)
from app.core.errors import ConflictError, ProviderUnavailableError
from pydantic import ValidationError


class FakeProvider:
    """Minimal adapter proving the protocol is implementable and runtime checkable."""

    def __init__(self, provider_id: str = "local-llama") -> None:
        self._provider_id = provider_id
        self._kind = ProviderKind.LLAMA_CPP

    @property
    def provider_id(self) -> str:
        return self._provider_id

    @property
    def kind(self) -> ProviderKind:
        return self._kind

    async def generate(self, request: GenerationRequest) -> GenerationResult:
        return GenerationResult(
            text=f"echo:{request.prompt}",
            provider_id=self._provider_id,
            model="test-model.gguf",
            latency_ms=1,
            usage=TokenUsage(prompt_tokens=1, completion_tokens=1, total_tokens=2),
        )

    async def health(self) -> ProviderHealth:
        return ProviderHealth(
            provider_id=self._provider_id, available=True, model="test-model.gguf"
        )

    async def list_models(self) -> list[str]:
        return ["test-model.gguf"]


def test_fake_provider_satisfies_protocol() -> None:
    assert isinstance(FakeProvider(), AIProvider)


@pytest.mark.asyncio
async def test_protocol_round_trip() -> None:
    provider: AIProvider = FakeProvider()
    request = GenerationRequest(task=TaskKind.CONTENT, prompt="Explain TLS")
    result = await provider.generate(request)
    assert result.text == "echo:Explain TLS"
    assert (await provider.health()).available is True
    assert await provider.list_models() == ["test-model.gguf"]


def test_registry_register_and_lookup() -> None:
    registry = ProviderRegistry()
    provider = FakeProvider()
    registry.register(provider)

    assert len(registry) == 1
    assert registry.get("local-llama") is provider
    assert registry.all() == [provider]


def test_registry_rejects_duplicates() -> None:
    registry = ProviderRegistry()
    registry.register(FakeProvider())
    with pytest.raises(ConflictError):
        registry.register(FakeProvider())


def test_registry_missing_provider() -> None:
    with pytest.raises(ProviderUnavailableError):
        ProviderRegistry().get("absent")


def test_generation_request_validates_locale() -> None:
    assert GenerationRequest(task=TaskKind.QUIZ, prompt="x", locale="ar").locale == "ar"
    with pytest.raises(ValidationError):
        GenerationRequest(task=TaskKind.QUIZ, prompt="x", locale="fr")


def test_provider_config_forbids_inline_secrets() -> None:
    with pytest.raises(ValidationError):
        ProviderConfig(
            id="cloud",
            kind=ProviderKind.OPENAI,
            label="OpenAI",
            model="gpt-4o-mini",
            api_key="sk-inline",  # type: ignore[call-arg]
        )


def test_provider_config_defaults_are_safe() -> None:
    config = ProviderConfig(
        id="local", kind=ProviderKind.LLAMA_CPP, label="Local", model="llama3.1"
    )
    assert config.api_key_ref is None
    assert config.timeout_seconds == 120
    assert config.enabled is True
