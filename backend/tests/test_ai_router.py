"""Routing across the four execution modes, including capability verification."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from app.ai.contracts import TaskKind
from app.ai.secrets import MemorySecretStore
from app.core.errors import (
    ConsentRequiredError,
    LocalOnlyEnforced,
    ProviderUnavailableError,
    ValidationFailed,
)
from app.db.engine import Database
from app.domain.repositories.ai import AIRepository
from app.domain.schemas.ai import AIProviderCreate, ConsentRequest
from app.services.ai import AIService
from tests.support.llama_stub import NativeLlama, configure_native_service


@pytest.fixture
def service(tmp_path: Path, native_llama: NativeLlama) -> Iterator[AIService]:
    db = Database(tmp_path / "ai.db")
    db.initialize()
    ai = AIService(AIRepository(db), MemorySecretStore(), retry_base_delay=0.0)
    ai.startup()
    configure_native_service(ai, native_llama)
    yield ai


def _cloud(service: AIService, *, base_url: str = "https://api.example.com/v1") -> str:
    provider = service.create_provider(
        AIProviderCreate(
            kind="openai",
            label="Cloud",
            base_url=base_url,
            default_model="gpt-4o-mini",
            api_key="sk-test",
        )
    )
    return provider.id


def _unlock(service: AIService) -> None:
    service.update_settings(_settings(local_only_locked=False))


def _consent(service: AIService, provider_id: str, project_id: str | None = None) -> None:
    service.grant_consent(
        ConsentRequest(
            provider_id=provider_id,
            project_id=project_id,
            purpose="Test generation",
            data_summary="Prompt text only.",
        )
    )


def test_local_only_picks_the_local_provider(service: AIService) -> None:
    plan = service.router.resolve(TaskKind.CONTENT, mode="local_only")

    assert plan.provider.id == "llama-cpp-local"
    assert plan.requires_consent is False
    assert plan.model == "test-model.gguf"


def test_local_only_never_returns_a_cloud_provider(service: AIService) -> None:
    cloud_id = _cloud(service)
    _consent(service, cloud_id)

    plan = service.router.resolve(TaskKind.CONTENT, mode="local_only")

    assert plan.provider.id != cloud_id
    assert plan.requires_consent is False


def test_cloud_only_requires_consent(service: AIService) -> None:
    _unlock(service)
    cloud_id = _cloud(service)

    with pytest.raises(ConsentRequiredError) as excinfo:
        service.router.resolve(TaskKind.CONTENT, mode="cloud_only")

    assert excinfo.value.details["provider_id"] == cloud_id
    assert excinfo.value.details["scope"] == "cloud_generation"


def test_cloud_only_resolves_once_consent_exists(service: AIService) -> None:
    _unlock(service)
    cloud_id = _cloud(service)
    _consent(service, cloud_id)

    plan = service.router.resolve(TaskKind.CONTENT, mode="cloud_only")

    assert plan.provider.id == cloud_id
    assert plan.requires_consent is True
    assert plan.consent_granted is True


def test_cloud_only_without_configured_provider_fails(service: AIService) -> None:
    _unlock(service)
    with pytest.raises(ProviderUnavailableError):
        service.router.resolve(TaskKind.CONTENT, mode="cloud_only")


def test_hybrid_prefers_local(service: AIService) -> None:
    _unlock(service)
    _cloud(service)

    plan = service.router.resolve(TaskKind.CONTENT, mode="hybrid")

    assert plan.provider.kind == "llama_cpp"
    assert plan.used_fallback is False


def test_hybrid_without_local_and_fallback_disabled_fails(service: AIService) -> None:
    _unlock(service)
    _cloud(service)
    service.update_provider("llama-cpp-local", _disable())

    with pytest.raises(ProviderUnavailableError):
        service.router.resolve(TaskKind.CONTENT, mode="hybrid")


def test_hybrid_falls_back_to_cloud_when_allowed_and_consented(service: AIService) -> None:
    _unlock(service)
    cloud_id = _cloud(service)
    service.update_provider("llama-cpp-local", _disable())
    service.update_settings(_settings(mode="hybrid", allow_cloud_fallback=True))
    _consent(service, cloud_id)

    plan = service.router.resolve(TaskKind.CONTENT, mode="hybrid")

    assert plan.provider.id == cloud_id
    assert plan.used_fallback is True


def test_hybrid_fallback_without_consent_is_refused(service: AIService) -> None:
    _unlock(service)
    _cloud(service)
    service.update_provider("llama-cpp-local", _disable())
    service.update_settings(_settings(mode="hybrid", allow_cloud_fallback=True))

    with pytest.raises(ConsentRequiredError):
        service.router.resolve(TaskKind.CONTENT, mode="hybrid")


def test_manual_mode_requires_a_provider(service: AIService) -> None:
    _unlock(service)
    with pytest.raises(ValidationFailed):
        service.router.resolve(TaskKind.CONTENT, mode="manual")


def test_manual_mode_uses_the_requested_provider(service: AIService) -> None:
    _unlock(service)
    cloud_id = _cloud(service)
    _consent(service, cloud_id)

    plan = service.router.resolve(
        TaskKind.CONTENT, mode="manual", provider_id=cloud_id, model="gpt-4o"
    )

    assert plan.provider.id == cloud_id
    assert plan.model == "gpt-4o"


def test_disabled_provider_is_rejected(service: AIService) -> None:
    service.update_provider("llama-cpp-local", _disable())

    with pytest.raises(ProviderUnavailableError):
        service.router.resolve(TaskKind.CONTENT, mode="local_only")


def test_local_only_lock_blocks_cloud_modes(service: AIService) -> None:
    _cloud(service)
    service.update_settings(_settings(local_only_locked=True))
    assert service.get_settings().local_only_locked is True

    with pytest.raises(LocalOnlyEnforced):
        service.router.resolve(TaskKind.CONTENT, mode="cloud_only")


def test_context_limit_is_enforced(service: AIService) -> None:
    with pytest.raises(Exception) as excinfo:
        service.router.resolve(TaskKind.CONTENT, mode="local_only", prompt_chars=10_000_000)

    assert getattr(excinfo.value, "code", "") == "context_too_large"


def test_capability_is_verified_against_discovered_models(service: AIService) -> None:
    service.repo.replace_models(
        "llama-cpp-local",
        [
            {
                "name": "test-model.gguf",
                "capabilities": ["chat", "streaming"],
                "family": "gguf",
            }
        ],
    )

    with pytest.raises(ValidationFailed) as excinfo:
        service.router.resolve(
            TaskKind.CONTENT, mode="local_only", required_capabilities=["vision"]
        )

    assert excinfo.value.details["missing"] == ["vision"]


def test_capability_unknown_model_is_not_claimed(service: AIService) -> None:
    service.repo.replace_models("llama-cpp-local", [])
    with pytest.raises(ProviderUnavailableError):
        service.router.resolve(TaskKind.CONTENT, mode="local_only", required_capabilities=["chat"])


def test_capability_supported_by_discovered_model_passes(service: AIService) -> None:
    service.repo.replace_models(
        "llama-cpp-local",
        [{"name": "test-model.gguf", "capabilities": ["chat", "streaming"]}],
    )

    plan = service.router.resolve(
        TaskKind.CONTENT, mode="local_only", required_capabilities=["chat"]
    )

    assert plan.provider.id == "llama-cpp-local"


def test_preview_reports_consent_requirement_without_raising(service: AIService) -> None:
    cloud_id = _cloud(service)
    _unlock(service)
    service.update_settings(_settings(mode="cloud_only"))

    preview = service.router.preview(TaskKind.CONTENT, mode="cloud_only")

    assert preview.requires_consent is True
    assert preview.consent_granted is False
    assert preview.reason == "consent_required"
    assert preview.provider_id == cloud_id


def _disable():
    from app.domain.schemas.ai import AIProviderUpdate

    return AIProviderUpdate(enabled=False)


def _settings(**kwargs):
    from app.domain.schemas.ai import AISettingsUpdate

    return AISettingsUpdate(**kwargs)
