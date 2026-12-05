"""Typed AI provider contracts.

Phase 0 defines the interfaces only. The native llama.cpp and cloud adapters are
implemented in later phases (see AI_ROUTING.md); nothing here performs network I/O.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Any, Literal, Protocol, runtime_checkable

from app.core.errors import ConflictError, ProviderUnavailableError
from pydantic import BaseModel, ConfigDict, Field

Language = Literal["en", "ar"]


class ProviderKind(StrEnum):
    LLAMA_CPP = "llama_cpp"
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    AZURE_OPENAI = "azure_openai"
    CUSTOM = "custom"


# Local CPU generation is measured in minutes, not seconds. Cloud timeouts stay
# at the provider value; the orchestrator and adapter never go below this floor
# for llama.cpp.
LOCAL_GENERATION_TIMEOUT_SECONDS = 3600.0


class TaskKind(StrEnum):
    OUTLINE = "outline"
    CONTENT = "content"
    RESEARCH = "research"
    OBJECTIVES = "objectives"
    TRAINER_NOTES = "trainer_notes"
    EXERCISES = "exercises"
    QUIZ = "quiz"
    DIAGRAM = "diagram"
    QA_REVIEW = "qa_review"
    TRANSLATION = "translation"


class ModelRole(StrEnum):
    REASONING = "reasoning"
    WRITING = "writing"
    VISION = "vision"
    FAST = "fast"


class ProviderConfig(BaseModel):
    """Persisted provider configuration. Secrets live in the OS keychain only."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=64)
    kind: ProviderKind
    label: str = Field(min_length=1, max_length=120)
    model: str = Field(min_length=1, max_length=200)
    base_url: str | None = None
    role: ModelRole = ModelRole.WRITING
    api_key_ref: str | None = Field(default=None, max_length=200)
    timeout_seconds: float = Field(default=120.0, gt=0, le=3600)
    max_retries: int = Field(default=2, ge=0, le=5)
    enabled: bool = True


class TokenUsage(BaseModel):
    prompt_tokens: int = Field(default=0, ge=0)
    completion_tokens: int = Field(default=0, ge=0)
    total_tokens: int = Field(default=0, ge=0)


class GenerationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task: TaskKind
    prompt: str = Field(min_length=1)
    system_prompt: str | None = None
    locale: Language = "en"
    temperature: float = Field(default=0.3, ge=0, le=2)
    max_tokens: int = Field(default=4096, ge=1)
    json_schema: dict[str, Any] | None = None
    request_id: str | None = None


class GenerationResult(BaseModel):
    text: str
    provider_id: str
    model: str
    latency_ms: int = Field(ge=0)
    usage: TokenUsage = Field(default_factory=TokenUsage)
    cached: bool = False


class ProviderHealth(BaseModel):
    provider_id: str
    available: bool
    model: str | None = None
    model_count: int | None = Field(default=None, ge=0)
    latency_ms: int | None = Field(default=None, ge=0)
    error: str | None = None


@runtime_checkable
class AIProvider(Protocol):
    """Every local or cloud adapter must satisfy this contract."""

    @property
    def provider_id(self) -> str: ...

    @property
    def kind(self) -> ProviderKind: ...

    async def generate(self, request: GenerationRequest) -> GenerationResult: ...

    async def health(self) -> ProviderHealth: ...

    async def list_models(self) -> list[str]: ...


class ProviderRegistry:
    """In-process registry; the router resolves providers from it."""

    def __init__(self) -> None:
        self._providers: dict[str, AIProvider] = {}

    def register(self, provider: AIProvider) -> None:
        if provider.provider_id in self._providers:
            raise ConflictError(
                "Provider already registered.",
                details={"provider_id": provider.provider_id},
            )
        self._providers[provider.provider_id] = provider

    def get(self, provider_id: str) -> AIProvider:
        provider = self._providers.get(provider_id)
        if provider is None:
            raise ProviderUnavailableError(
                "Provider is not registered.", details={"provider_id": provider_id}
            )
        return provider

    def all(self) -> list[AIProvider]:
        return list(self._providers.values())

    def __len__(self) -> int:
        return len(self._providers)
