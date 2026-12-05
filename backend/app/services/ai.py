"""Application service for the AI engine.

Routes stay thin: they validate with schemas, call one method here and return the
result. This layer owns provider lifecycle, settings rules, consent bookkeeping
and job submission; it never formats HTML or touches the filesystem.
"""

from __future__ import annotations

import asyncio
import contextlib
import re
from pathlib import Path

from app.ai.consent import ConsentManager
from app.ai.contracts import LOCAL_GENERATION_TIMEOUT_SECONDS, ProviderKind
from app.ai.jobs import JobManager
from app.ai.local_models import discover_gguf_models, resolve_model_path
from app.ai.orchestrator import AIOrchestrator
from app.ai.prompts import PromptManager
from app.ai.providers.base import ModelInfo
from app.ai.providers.llama_cpp import engine_status, loaded_model_names
from app.ai.registry import DEFAULT_BASE_URLS, SUPPORTED_KINDS, ProviderManager
from app.ai.router import AIRouter
from app.ai.secrets import SecretStore
from app.ai.usage import UsageRecorder
from app.core.errors import (
    ConflictError,
    LocalOnlyEnforced,
    NotFoundError,
    ProviderUnavailableError,
    ValidationFailed,
)
from app.domain.repositories.ai import AIRepository
from app.domain.schemas.ai import (
    AIModelList,
    AIProvider,
    AIProviderCreate,
    AIProviderList,
    AIProviderUpdate,
    AISettings,
    AISettingsUpdate,
    AITask,
    AITaskCreate,
    AITaskList,
    ConsentRecord,
    ConsentRecordList,
    ConsentRequest,
    LocalModelStatus,
    PromptTemplate,
    PromptTemplateList,
    PromptTemplateUpdate,
    ProviderTestResult,
    RoutePreview,
    RoutingRule,
    RoutingRuleList,
    RoutingRuleUpdate,
    UsageReport,
    is_local_kind,
)

DEFAULT_LOCAL_PROVIDER_ID = "llama-cpp-local"
_SLUG = re.compile(r"[^a-z0-9]+")


class AIService:
    def __init__(
        self,
        repo: AIRepository,
        secrets: SecretStore,
        *,
        retry_base_delay: float = 0.5,
    ) -> None:
        self.repo = repo
        self.secrets = secrets
        self.providers = ProviderManager(repo, secrets)
        self.consent = ConsentManager(repo)
        self.router = AIRouter(repo, self.consent)
        self.prompts = PromptManager(repo)
        self.usage = UsageRecorder(repo)
        self.jobs = JobManager(repo)
        self.orchestrator = AIOrchestrator(
            repo,
            self.providers,
            self.router,
            self.prompts,
            self.consent,
            self.usage,
            self.jobs,
            retry_base_delay=retry_base_delay,
        )

    # ------------------------------------------------------------- lifecycle
    def startup(self) -> None:
        """Recover interrupted jobs, seed prompts and the default local provider."""
        self.jobs.recover()
        self.prompts.ensure_defaults()
        self._ensure_local_provider()

    async def shutdown(self) -> None:
        await self.jobs.shutdown()
        self.providers.shutdown()

    def _ensure_local_provider(self) -> None:
        providers = self.repo.list_providers()
        if any(is_local_kind(provider.kind) for provider in providers):
            return
        self.repo.create_provider(
            provider_id=DEFAULT_LOCAL_PROVIDER_ID,
            kind=str(ProviderKind.LLAMA_CPP),
            label="GGUF models (llama.cpp)",
            base_url=None,
            default_model=None,
            timeout_seconds=3600.0,
            max_retries=0,
            enabled=True,
            credential_ref=None,
        )
        settings = self.repo.get_settings()
        if settings.default_provider_id is None:
            self.repo.update_settings({"default_provider_id": DEFAULT_LOCAL_PROVIDER_ID})

    # ------------------------------------------------------------- providers
    def list_providers(self) -> AIProviderList:
        return AIProviderList(items=self.repo.list_providers())

    def get_provider(self, provider_id: str) -> AIProvider:
        return self.repo.get_provider(provider_id)

    def create_provider(self, payload: AIProviderCreate) -> AIProvider:
        if not self.providers.supports(payload.kind):
            raise ValidationFailed(
                "This provider kind is not supported yet.",
                details={"kind": str(payload.kind), "supported": sorted(map(str, SUPPORTED_KINDS))},
            )
        provider_id = payload.id or _slug(payload.label)
        if self.repo.find_provider(provider_id) is not None:
            raise ConflictError(
                "A provider with this id already exists.", details={"provider_id": provider_id}
            )
        needs_key = not is_local_kind(payload.kind)
        credential_ref = provider_id if needs_key else None
        if payload.api_key:
            if not self.secrets.is_available():
                from app.core.errors import SecretStoreUnavailable

                raise SecretStoreUnavailable()
            self.secrets.set_secret(provider_id, payload.api_key)

        timeout_seconds = payload.timeout_seconds
        if is_local_kind(payload.kind):
            timeout_seconds = max(timeout_seconds, LOCAL_GENERATION_TIMEOUT_SECONDS)
        return self.repo.create_provider(
            provider_id=provider_id,
            kind=str(payload.kind),
            label=payload.label,
            base_url=payload.base_url or DEFAULT_BASE_URLS.get(payload.kind),
            default_model=payload.default_model,
            timeout_seconds=timeout_seconds,
            max_retries=payload.max_retries,
            enabled=payload.enabled,
            credential_ref=credential_ref if payload.api_key else None,
        )

    def update_provider(self, provider_id: str, payload: AIProviderUpdate) -> AIProvider:
        provider = self.repo.get_provider(provider_id)
        if payload.default_model is not None and provider.kind is ProviderKind.LLAMA_CPP:
            settings = self.repo.get_settings()
            resolve_model_path(settings.local_models_dir, payload.default_model)
        fields: dict[str, object] = {}
        if payload.label is not None:
            fields["label"] = payload.label
        if payload.base_url is not None:
            fields["base_url"] = payload.base_url
        if payload.default_model is not None:
            fields["default_model"] = payload.default_model
        if payload.timeout_seconds is not None:
            fields["timeout_seconds"] = payload.timeout_seconds
        if payload.max_retries is not None:
            fields["max_retries"] = payload.max_retries
        if payload.enabled is not None:
            fields["enabled"] = payload.enabled
        if payload.api_key is not None:
            if not self.secrets.is_available():
                from app.core.errors import SecretStoreUnavailable

                raise SecretStoreUnavailable()
            self.secrets.set_secret(provider_id, payload.api_key)
            fields["credential_ref"] = provider_id
            fields["has_credential"] = True
        return self.repo.update_provider(provider_id, fields)

    def delete_provider(self, provider_id: str) -> None:
        self.repo.delete_provider(provider_id)
        self.secrets.delete_secret(provider_id)

    async def test_provider(self, provider_id: str) -> ProviderTestResult:
        provider = self.repo.get_provider(provider_id)
        adapter = self.providers.adapter(provider)
        health = await adapter.health()
        if not health.available:
            self.repo.update_provider(
                provider_id,
                {
                    "last_status": "unavailable",
                    "last_status_message": health.error,
                    "last_checked_at": _now(),
                },
            )
            return ProviderTestResult(
                provider_id=provider_id,
                ok=False,
                status="unavailable",
                message=health.error,
            )
        models = await adapter.describe_models()
        self.repo.replace_models(provider_id, [_model_row(item) for item in models])
        self.repo.update_provider(
            provider_id,
            {
                "last_status": "ready",
                "last_status_message": None,
                "last_checked_at": _now(),
            },
        )
        return ProviderTestResult(
            provider_id=provider_id,
            ok=True,
            status="ready",
            latency_ms=health.latency_ms,
            model_count=len(models),
        )

    def list_models(self, provider_id: str | None = None) -> AIModelList:
        return AIModelList(items=self.repo.list_models(provider_id))

    # ----------------------------------------------------------------- local
    def local_status(self) -> LocalModelStatus:
        provider = self._local_provider()
        settings = self.repo.get_settings()
        available, _version = engine_status()
        models = self.repo.list_models(provider.id)
        message: str | None = None
        if not available:
            message = "llama-cpp-python is not installed."
        elif not settings.local_models_dir:
            message = "Choose a folder that contains .gguf model files."
        elif not models:
            message = "Press Scan models to discover .gguf files in this folder."
        return LocalModelStatus(
            engine_available=available,
            models_dir=settings.local_models_dir,
            model_count=len(models),
            models=[model.name for model in models],
            selected_model=provider.default_model,
            loaded_models=loaded_model_names(),
            context_window=settings.local_context_window,
            gpu_layers=settings.local_gpu_layers,
            threads=settings.local_threads,
            message=message,
        )

    async def refresh_models(self, provider_id: str | None = None) -> AIModelList:
        provider = self.repo.get_provider(provider_id) if provider_id else self._local_provider()
        if provider.kind is ProviderKind.LLAMA_CPP:
            return await asyncio.to_thread(self._refresh_local_models, provider)
        adapter = self.providers.adapter(provider)
        models = await adapter.describe_models()
        self.repo.replace_models(provider.id, [_model_row(item) for item in models])
        self.repo.update_provider(provider.id, {"last_status": "ready", "last_checked_at": _now()})
        return AIModelList(items=self.repo.list_models(provider.id))

    def _refresh_local_models(self, provider: AIProvider | None = None) -> AIModelList:
        provider = provider or self._local_provider()
        settings = self.repo.get_settings()
        models = discover_gguf_models(
            settings.local_models_dir,
            context_window=settings.local_context_window,
        )
        self.repo.replace_models(provider.id, [_model_row(item) for item in models])
        names = {model.name for model in models}
        fields: dict[str, object] = {"last_status": "ready", "last_checked_at": _now()}
        if provider.default_model not in names:
            fields["default_model"] = models[0].name if models else None
        self.repo.update_provider(provider.id, fields)
        return AIModelList(items=self.repo.list_models(provider.id))

    def _local_provider(self) -> AIProvider:
        providers = self.repo.list_providers()
        settings = self.repo.get_settings()
        preferred = next(
            (
                provider
                for provider in providers
                if provider.id == settings.default_provider_id and is_local_kind(provider.kind)
            ),
            None,
        )
        if preferred is not None:
            return preferred
        local = [provider for provider in providers if is_local_kind(provider.kind)]
        if not local:
            raise ProviderUnavailableError("No local AI provider is configured.")
        return local[0]

    # -------------------------------------------------------------- settings
    def get_settings(self) -> AISettings:
        return self.repo.get_settings()

    def update_settings(self, payload: AISettingsUpdate) -> AISettings:
        current = self.repo.get_settings()
        target_mode = payload.mode or current.mode
        locked = (
            payload.local_only_locked
            if payload.local_only_locked is not None
            else (current.local_only_locked)
        )
        if locked and target_mode != "local_only":
            raise LocalOnlyEnforced()
        if payload.default_provider_id is not None:
            self._require_provider(payload.default_provider_id)
        if payload.fallback_provider_id is not None:
            self._require_provider(payload.fallback_provider_id)
        fields = payload.model_dump(exclude_none=True)
        if payload.local_models_dir is not None:
            raw = payload.local_models_dir.strip()
            if raw:
                # Saving a folder must not touch the filesystem: a large or
                # network folder is validated and scanned by the explicit scan.
                fields["local_models_dir"] = str(Path(raw).expanduser().absolute())
            else:
                fields["local_models_dir"] = None
        settings = self.repo.update_settings(fields)
        if "local_models_dir" in fields:
            self._clear_local_models()
        return settings

    def _clear_local_models(self) -> None:
        with contextlib.suppress(ProviderUnavailableError):
            provider = self._local_provider()
            self.repo.replace_models(provider.id, [])
            self.repo.update_provider(
                provider.id,
                {
                    "default_model": None,
                    "last_status": "unknown",
                    "last_status_message": None,
                },
            )

    def _require_provider(self, provider_id: str) -> AIProvider:
        provider = self.repo.find_provider(provider_id)
        if provider is None:
            raise NotFoundError("AI provider not found.", details={"provider_id": provider_id})
        return provider

    # --------------------------------------------------------------- routing
    def list_rules(self) -> RoutingRuleList:
        return RoutingRuleList(items=self.repo.list_rules())

    def upsert_rule(self, task: str, payload: RoutingRuleUpdate) -> RoutingRule:
        if payload.provider_id is not None:
            self._require_provider(payload.provider_id)
        return self.repo.upsert_rule(
            task=task,
            mode=str(payload.mode),
            provider_id=payload.provider_id,
            model=payload.model,
            allow_fallback=payload.allow_fallback,
            max_context_chars=payload.max_context_chars,
            enabled=payload.enabled,
        )

    # --------------------------------------------------------------- prompts
    def list_prompts(self) -> PromptTemplateList:
        return PromptTemplateList(items=self.prompts.list())

    def update_prompt(self, prompt_id: str, payload: PromptTemplateUpdate) -> PromptTemplate:
        try:
            return self.prompts.update(
                prompt_id,
                system_prompt=payload.system_prompt,
                user_template=payload.user_template,
                notes=payload.notes,
            )
        except ValueError as exc:
            raise ValidationFailed(str(exc), details={"prompt_id": prompt_id}) from exc

    # --------------------------------------------------------------- consent
    def list_consent(self) -> ConsentRecordList:
        return ConsentRecordList(items=self.consent.list())

    def grant_consent(self, payload: ConsentRequest) -> ConsentRecord:
        try:
            return self.consent.grant(payload)
        except ValueError as exc:
            raise ValidationFailed(str(exc), details={"provider_id": payload.provider_id}) from exc

    def revoke_consent(self, consent_id: str) -> ConsentRecord:
        return self.consent.revoke(consent_id)

    # ----------------------------------------------------------------- tasks
    async def create_task(self, payload: AITaskCreate) -> AITask:
        return self.orchestrator.submit(payload)

    def preview_route(self, payload: AITaskCreate) -> RoutePreview:
        return self.orchestrator.preview(payload)

    def get_task(self, task_id: str) -> AITask:
        return self.repo.get_task(task_id)

    def list_tasks(
        self, *, status: str | None = None, project_id: str | None = None, limit: int = 50
    ) -> AITaskList:
        items, total = self.repo.list_tasks(status=status, project_id=project_id, limit=limit)
        return AITaskList(items=items, total=total)

    async def cancel_task(self, task_id: str) -> AITask:
        return self.jobs.cancel(task_id)

    # ----------------------------------------------------------------- usage
    def usage_report(self, limit: int = 100) -> UsageReport:
        return self.usage.report(limit)


def _slug(label: str) -> str:
    slug = _SLUG.sub("-", label.strip().lower()).strip("-")
    return slug or "provider"


def _model_row(info: ModelInfo) -> dict[str, object]:
    return {
        "name": info.name,
        "family": info.family,
        "parameter_size": info.parameter_size,
        "quantization": info.quantization,
        "size_bytes": info.size_bytes,
        "context_window": info.context_window,
        "capabilities": list(info.capabilities),
    }


def _now() -> str:
    from app.ai.usage import now_iso

    return now_iso()
