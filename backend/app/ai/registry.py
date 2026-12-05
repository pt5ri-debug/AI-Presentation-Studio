"""Provider manager: builds adapters from stored metadata plus the secret store.

Adapters are created per call and never cached with credentials in memory beyond
the lifetime of a request. Provider kinds without an adapter are rejected
explicitly instead of pretending to work.
"""

from __future__ import annotations

from app.ai.contracts import LOCAL_GENERATION_TIMEOUT_SECONDS, ProviderKind
from app.ai.providers.base import ProviderAdapter
from app.ai.providers.llama_cpp import LlamaCppAdapter, shutdown_models
from app.ai.providers.openai import DEFAULT_BASE_URL as OPENAI_BASE_URL
from app.ai.providers.openai import OpenAIAdapter
from app.ai.secrets import SecretStore
from app.core.errors import ProviderUnavailableError
from app.domain.repositories.ai import AIRepository
from app.domain.schemas.ai import AIProvider

SUPPORTED_KINDS: frozenset[ProviderKind] = frozenset({ProviderKind.LLAMA_CPP, ProviderKind.OPENAI})

DEFAULT_BASE_URLS: dict[ProviderKind, str] = {
    ProviderKind.OPENAI: OPENAI_BASE_URL,
}


class ProviderManager:
    def __init__(self, repo: AIRepository, secrets: SecretStore) -> None:
        self.repo = repo
        self.secrets = secrets

    def supports(self, kind: ProviderKind) -> bool:
        return kind in SUPPORTED_KINDS

    def adapter(self, provider: AIProvider, *, model: str | None = None) -> ProviderAdapter:
        if not provider.enabled:
            raise ProviderUnavailableError(
                "This AI provider is disabled.", details={"provider_id": provider.id}
            )
        target_model = model or provider.default_model
        timeout = provider.timeout_seconds
        if provider.kind is ProviderKind.LLAMA_CPP:
            timeout = max(timeout, LOCAL_GENERATION_TIMEOUT_SECONDS)

        if provider.kind is ProviderKind.LLAMA_CPP:
            settings = self.repo.get_settings()
            return LlamaCppAdapter(
                provider_id=provider.id,
                models_dir=settings.local_models_dir,
                model=target_model,
                context_window=settings.local_context_window,
                gpu_layers=settings.local_gpu_layers,
                threads=settings.local_threads,
                timeout=timeout,
            )

        base_url = provider.base_url or DEFAULT_BASE_URLS.get(provider.kind)
        if base_url is None:
            raise ProviderUnavailableError(
                "This provider needs a base URL.", details={"provider_id": provider.id}
            )
        if provider.kind is ProviderKind.OPENAI:
            api_key = self._api_key(provider)
            return OpenAIAdapter(
                provider_id=provider.id,
                base_url=base_url,
                model=target_model,
                timeout=timeout,
                api_key=api_key,
            )
        raise ProviderUnavailableError(
            "No adapter is implemented for this provider kind.",
            details={"provider_id": provider.id, "kind": str(provider.kind)},
        )

    def shutdown(self) -> None:
        shutdown_models()

    def _api_key(self, provider: AIProvider) -> str | None:
        if not provider.has_credential:
            return None
        ref = self.repo.get_credential_ref(provider.id)
        if not ref:
            return None
        return self.secrets.get_secret(ref)
