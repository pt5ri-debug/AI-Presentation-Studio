"""AI task router.

Turns a task plus the user's execution mode into a concrete provider and model.
The router is the single place where privacy is enforced: a cloud provider is
only returned when a matching consent record exists, and a local failure never
turns into a cloud call unless the user enabled fallback *and* consented.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from urllib.parse import urlparse

from app.ai.consent import ConsentManager
from app.ai.contracts import TaskKind
from app.ai.errors import ContextTooLargeError
from app.core.errors import (
    ConsentRequiredError,
    LocalOnlyEnforced,
    ProviderUnavailableError,
    ValidationFailed,
)
from app.domain.repositories.ai import AIRepository
from app.domain.schemas.ai import (
    AIProvider,
    ExecutionMode,
    RoutePreview,
    is_local_kind,
)

CONSENT_SCOPE = "cloud_generation"


def _is_loopback(base_url: str | None) -> bool:
    """An OpenAI-compatible server on this machine needs no API key."""
    if not base_url:
        return False
    host = urlparse(base_url).hostname or ""
    return host in {"127.0.0.1", "localhost", "::1"}


@dataclass(frozen=True)
class RoutePlan:
    task: TaskKind
    mode: ExecutionMode
    provider: AIProvider
    model: str | None
    requires_consent: bool
    consent_granted: bool
    used_fallback: bool = False
    reason: str | None = None


class AIRouter:
    def __init__(self, repo: AIRepository, consent: ConsentManager) -> None:
        self.repo = repo
        self.consent = consent

    # ------------------------------------------------------------------ public
    def resolve(
        self,
        task: TaskKind,
        *,
        mode: ExecutionMode | None = None,
        project_id: str | None = None,
        provider_id: str | None = None,
        model: str | None = None,
        prompt_chars: int = 0,
        required_capabilities: Sequence[str] = (),
        purpose: str = "Generate training content",
        data_summary: str = "The prompt text and any project context included in it.",
    ) -> RoutePlan:
        settings = self.repo.get_settings()
        effective_mode: ExecutionMode = mode or settings.mode

        if settings.local_only_locked and effective_mode != "local_only":
            raise LocalOnlyEnforced()

        rule = self.repo.get_rule(str(task), effective_mode)
        pinned_provider = provider_id or (rule.provider_id if rule else None)
        pinned_model = model or (rule.model if rule else None)

        max_chars = (rule.max_context_chars if rule else None) or settings.max_context_chars
        if prompt_chars > max_chars:
            raise ContextTooLargeError(
                details={"prompt_chars": prompt_chars, "max_context_chars": max_chars}
            )

        if effective_mode == "local_only":
            provider = self._pick_local(pinned_provider)
        elif effective_mode == "cloud_only":
            provider = self._pick_cloud(pinned_provider)
        elif effective_mode == "manual":
            if not pinned_provider:
                raise ValidationFailed(
                    "Manual mode requires an explicit provider.",
                    details={"field": "provider_id"},
                )
            provider = self._get_enabled(pinned_provider)
        else:  # hybrid
            provider = self._pick_local(pinned_provider, required=False)
            if provider is None:
                if not (settings.allow_cloud_fallback or (rule and rule.allow_fallback)):
                    raise ProviderUnavailableError(
                        "No local AI provider is available and cloud fallback is disabled.",
                        details={"mode": effective_mode},
                    )
                provider = self._pick_cloud(None)

        requires_consent = not is_local_kind(provider.kind)
        record = None
        if requires_consent:
            record = self.consent.active(provider.id, project_id)
            if record is None:
                raise ConsentRequiredError(
                    details={
                        "provider_id": provider.id,
                        "provider_label": provider.label,
                        "project_id": project_id,
                        "scope": CONSENT_SCOPE,
                        "purpose": purpose,
                        "data_summary": data_summary,
                    }
                )

        self._verify_capabilities(
            provider, pinned_model or provider.default_model, required_capabilities
        )

        return RoutePlan(
            task=task,
            mode=effective_mode,
            provider=provider,
            model=pinned_model or provider.default_model,
            requires_consent=requires_consent,
            consent_granted=record is not None,
            used_fallback=effective_mode == "hybrid" and not is_local_kind(provider.kind),
        )

    def resolve_cloud_fallback(
        self,
        task: TaskKind,
        *,
        project_id: str | None,
        prompt_chars: int,
    ) -> RoutePlan | None:
        """Cloud retry for a failed local run. Returns None unless explicitly allowed."""
        settings = self.repo.get_settings()
        if settings.local_only_locked or not settings.allow_cloud_fallback:
            return None
        if settings.mode not in ("hybrid", "cloud_only"):
            return None
        try:
            return self.resolve(
                task,
                mode="cloud_only",
                project_id=project_id,
                prompt_chars=prompt_chars,
            )
        except ConsentRequiredError:
            return None
        except (ProviderUnavailableError, ContextTooLargeError):
            return None

    def preview(
        self,
        task: TaskKind,
        *,
        mode: ExecutionMode | None = None,
        project_id: str | None = None,
        provider_id: str | None = None,
        prompt_chars: int = 0,
        required_capabilities: Sequence[str] = (),
    ) -> RoutePreview:
        settings = self.repo.get_settings()
        effective_mode: ExecutionMode = mode or settings.mode
        try:
            plan = self.resolve(
                task,
                mode=mode,
                project_id=project_id,
                provider_id=provider_id,
                prompt_chars=prompt_chars,
                required_capabilities=required_capabilities,
            )
        except ConsentRequiredError as exc:
            return RoutePreview(
                task=task,
                mode=effective_mode,
                provider_id=str(exc.details.get("provider_id") or "") or None,
                requires_consent=True,
                consent_granted=False,
                reason="consent_required",
            )
        except (ProviderUnavailableError, ContextTooLargeError, LocalOnlyEnforced) as exc:
            return RoutePreview(
                task=task,
                mode=effective_mode,
                provider_id=provider_id,
                reason=getattr(exc, "code", "unavailable"),
            )
        return RoutePreview(
            task=task,
            mode=plan.mode,
            provider_id=plan.provider.id,
            provider_kind=plan.provider.kind,
            model=plan.model,
            requires_consent=plan.requires_consent,
            consent_granted=plan.consent_granted,
            reason=None,
        )

    def _verify_capabilities(
        self,
        provider: AIProvider,
        model: str | None,
        required: Sequence[str],
    ) -> None:
        if not required:
            return
        if not model:
            raise ProviderUnavailableError(
                "A model must be selected before capabilities can be verified.",
                details={"provider_id": provider.id},
            )
        known = self.repo.get_model(provider.id, model)
        if known is None:
            raise ProviderUnavailableError(
                "This model's capabilities have not been verified yet. Refresh the model list.",
                details={"provider_id": provider.id, "model": model},
            )
        missing = [capability for capability in required if capability not in known.capabilities]
        if missing:
            raise ValidationFailed(
                "The selected model does not support the required capability.",
                details={"provider_id": provider.id, "model": model, "missing": missing},
            )

    # ----------------------------------------------------------------- helpers
    def _get_enabled(self, provider_id: str) -> AIProvider:
        provider = self.repo.find_provider(provider_id)
        if provider is None:
            raise ProviderUnavailableError(
                "AI provider not found.", details={"provider_id": provider_id}
            )
        if not provider.enabled:
            raise ProviderUnavailableError(
                "This AI provider is disabled.", details={"provider_id": provider_id}
            )
        return provider

    def _pick_local(self, pinned: str | None, *, required: bool = True) -> AIProvider | None:
        providers = self.repo.list_providers()
        local = [
            provider for provider in providers if provider.enabled and is_local_kind(provider.kind)
        ]
        if pinned:
            candidate = next((p for p in local if p.id == pinned), None)
            if candidate is not None:
                return candidate
            if required:
                raise ProviderUnavailableError(
                    "The pinned provider is not an enabled local provider.",
                    details={"provider_id": pinned},
                )
        if local:
            settings = self.repo.get_settings()
            preferred = next((p for p in local if p.id == settings.default_provider_id), local[0])
            return preferred
        if required:
            raise ProviderUnavailableError(
                "No local AI provider is configured. Choose a GGUF models folder in AI settings.",
                details={"mode": "local_only"},
            )
        return None

    def _pick_cloud(self, pinned: str | None) -> AIProvider:
        providers = self.repo.list_providers()
        cloud = [
            provider
            for provider in providers
            if provider.enabled
            and not is_local_kind(provider.kind)
            and (provider.has_credential or _is_loopback(provider.base_url))
        ]
        if pinned:
            candidate = next((p for p in cloud if p.id == pinned), None)
            if candidate is not None:
                return candidate
            raise ProviderUnavailableError(
                "The pinned provider is not an enabled cloud provider.",
                details={"provider_id": pinned},
            )
        if not cloud:
            raise ProviderUnavailableError(
                "No cloud AI provider is configured.",
                details={"mode": "cloud_only"},
            )
        settings = self.repo.get_settings()
        return next((p for p in cloud if p.id == settings.fallback_provider_id), cloud[0])
