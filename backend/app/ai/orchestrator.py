"""AI orchestrator: the only place that turns a task into a provider call.

Responsibilities, in order: resolve the route (privacy first), build the prompt
from a pinned template version, call the adapter with a timeout, validate
structured output with at most one repair, record usage, and persist the outcome.
"""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Awaitable, Callable
from typing import Any

from app.ai.consent import ConsentManager
from app.ai.contracts import (
    LOCAL_GENERATION_TIMEOUT_SECONDS,
    GenerationRequest,
    GenerationResult,
    ProviderKind,
)
from app.ai.errors import (
    ProviderError,
    ProviderResponseError,
    ProviderTimeoutError,
    StructuredOutputError,
)
from app.ai.jobs import JobManager
from app.ai.prompts import PromptManager
from app.ai.registry import ProviderManager
from app.ai.router import AIRouter, RoutePlan
from app.ai.usage import UsageRecorder, now_iso
from app.ai.validator import build_repair_prompt, parse_structured
from app.core.errors import NotFoundError, ProviderUnavailableError, ValidationFailed
from app.domain.repositories.ai import AIRepository
from app.domain.schemas.ai import AITask, AITaskCreate, RoutePreview

logger = logging.getLogger(__name__)

ACTIVE_STATUSES = ("pending", "running")
MAX_PROMPT_CHARS_FOR_SUMMARY = 40


class AIOrchestrator:
    def __init__(
        self,
        repo: AIRepository,
        providers: ProviderManager,
        router: AIRouter,
        prompts: PromptManager,
        consent: ConsentManager,
        usage: UsageRecorder,
        jobs: JobManager,
        *,
        retry_base_delay: float = 0.5,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self.repo = repo
        self.providers = providers
        self.router = router
        self.prompts = prompts
        self.consent = consent
        self.usage = usage
        self.jobs = jobs
        self.retry_base_delay = retry_base_delay
        self._sleep = sleep
        self.jobs.bind(self.execute)

    # ------------------------------------------------------------------ submit
    def submit(self, payload: AITaskCreate) -> AITask:
        if payload.idempotency_key:
            existing = self.repo.find_task_by_idempotency(payload.idempotency_key)
            if existing is not None:
                return existing

        prompt, system_prompt, template = self._build_prompt(payload)
        plan = self.router.resolve(
            payload.task,
            mode=payload.mode,
            project_id=payload.project_id,
            provider_id=payload.provider_id,
            model=payload.model,
            prompt_chars=len(prompt),
            required_capabilities=payload.required_capabilities,
            purpose=f"Generate '{payload.task}' content with a cloud provider",
            data_summary=self._data_summary(payload, prompt),
        )

        request_payload = {
            "task": str(payload.task),
            "prompt": prompt,
            "system_prompt": system_prompt,
            "locale": payload.locale,
            "temperature": payload.temperature,
            "max_tokens": payload.max_tokens,
            "json_schema": payload.json_schema,
            "provider_id": plan.provider.id,
            "model": plan.model,
        }
        timeout_seconds = payload.timeout_seconds
        if timeout_seconds is None:
            timeout_seconds = plan.provider.timeout_seconds
            if plan.provider.kind is ProviderKind.LLAMA_CPP:
                timeout_seconds = max(timeout_seconds, LOCAL_GENERATION_TIMEOUT_SECONDS)
        return self.jobs.create(
            {
                "project_id": payload.project_id,
                "task": str(payload.task),
                "mode": str(plan.mode),
                "provider_id": plan.provider.id,
                "model": plan.model,
                "prompt_template_id": template.id if template else None,
                "prompt_version": template.active_version if template else None,
                "idempotency_key": payload.idempotency_key,
                "request_json": json.dumps(request_payload, ensure_ascii=False),
                "timeout_seconds": timeout_seconds,
                "max_attempts": max(1, plan.provider.max_retries + 1),
            }
        )

    def preview(self, payload: AITaskCreate) -> RoutePreview:
        prompt, _, _ = self._build_prompt(payload)
        return self.router.preview(
            payload.task,
            mode=payload.mode,
            project_id=payload.project_id,
            provider_id=payload.provider_id,
            prompt_chars=len(prompt),
            required_capabilities=payload.required_capabilities,
        )

    # ---------------------------------------------------------------- execution
    async def execute(self, task_id: str) -> None:
        task = self.repo.get_task(task_id)
        if task.status not in ACTIVE_STATUSES:
            return
        request = json.loads(_request_json(self.repo, task_id))
        try:
            plan = self._plan_for_task(task, request)
        except Exception as exc:  # noqa: BLE001 - routing refusals must be recorded
            self._fail(task, _error_for(exc))
            return
        started_at = now_iso()
        self.repo.update_task(
            task_id,
            {"status": "running", "started_at": started_at, "attempts": 1},
        )

        last_error: ProviderError | None = None
        for attempt in range(1, task.max_attempts + 1):
            outcome = await self._attempt(task, request, plan, attempt)
            if outcome.status == "completed":
                self._complete(task, plan, outcome.result)
                return
            last_error = outcome.error
            retryable = outcome.retryable
            if plan.provider.is_local and outcome.error_category == "timeout":
                # A local timeout already consumed the full generation budget;
                # repeating it would make the user wait twice as long.
                retryable = False
            if not (retryable and attempt < task.max_attempts):
                break
            await self._sleep(self.retry_base_delay * (2 ** (attempt - 1)))

        fallback = self.router.resolve_cloud_fallback(
            task.task,
            project_id=task.project_id,
            prompt_chars=len(str(request.get("prompt", ""))),
        )
        if fallback is not None and last_error is not None and last_error.retryable:
            outcome = await self._attempt(task, request, fallback, task.max_attempts + 1)
            if outcome.status == "completed":
                self._complete(task, fallback, outcome.result, used_fallback=True)
                return
            last_error = outcome.error or last_error

        self._fail(task, last_error)

    async def _attempt(
        self,
        task: AITask,
        request: dict[str, Any],
        plan: RoutePlan,
        attempt: int,
    ) -> _Outcome:
        run_started = now_iso()
        self.repo.add_run(
            task_id=task.id,
            attempt=attempt,
            provider_id=plan.provider.id,
            model=plan.model,
            status="running",
            started_at=run_started,
        )
        generation = GenerationRequest(
            task=task.task,
            prompt=str(request.get("prompt", "")),
            system_prompt=request.get("system_prompt"),
            locale=request.get("locale", "en"),
            temperature=float(request.get("temperature", 0.3)),
            max_tokens=int(request.get("max_tokens", 2048)),
            json_schema=request.get("json_schema"),
        )
        adapter = self.providers.adapter(plan.provider, model=plan.model)
        try:
            result = await asyncio.wait_for(
                adapter.generate(generation), timeout=task.timeout_seconds
            )
            result = await self._validate_or_repair(task, generation, adapter, result)
        except TimeoutError:
            return self._record_failure(
                task,
                plan,
                attempt,
                run_started,
                ProviderTimeoutError(
                    "The AI provider did not finish within "
                    f"{_format_duration(task.timeout_seconds)}. "
                    "Try a smaller model or a smaller generation scope.",
                    details={"provider_id": plan.provider.id},
                ),
            )
        except ProviderError as exc:
            return self._record_failure(task, plan, attempt, run_started, exc)
        except asyncio.CancelledError:
            self.repo.update_run(task.id, attempt, status="cancelled", finished_at=now_iso())
            raise
        except Exception:  # noqa: BLE001 - unknown adapter failure
            logger.exception("adapter failure", extra={"event": "ai_adapter_error"})
            return self._record_failure(
                task,
                plan,
                attempt,
                run_started,
                ProviderResponseError(
                    "The provider response could not be processed.",
                    details={"provider_id": plan.provider.id},
                ),
            )

        finished = now_iso()
        self.repo.update_run(
            task.id,
            attempt,
            status="completed",
            finished_at=finished,
            latency_ms=result.latency_ms,
        )
        self.usage.record(
            task_id=task.id,
            project_id=task.project_id,
            provider=plan.provider,
            model=result.model or plan.model,
            task=str(task.task),
            started_at=run_started,
            finished_at=finished,
            usage=result.usage,
            success=True,
        )
        return _Outcome(status="completed", result=result)

    async def _validate_or_repair(
        self,
        task: AITask,
        generation: GenerationRequest,
        adapter: Any,
        result: GenerationResult,
    ) -> GenerationResult:
        if generation.json_schema is None:
            return result
        try:
            parse_structured(result.text, generation.json_schema)
            return result
        except StructuredOutputError as first_error:
            repair_prompt = build_repair_prompt(result.text, first_error)
            repaired = await asyncio.wait_for(
                adapter.generate(generation.model_copy(update={"prompt": repair_prompt})),
                timeout=task.timeout_seconds,
            )
            parse_structured(repaired.text, generation.json_schema)
            return repaired

    def _record_failure(
        self,
        task: AITask,
        plan: RoutePlan,
        attempt: int,
        started_at: str,
        error: ProviderError,
    ) -> _Outcome:
        finished = now_iso()
        category = error.category
        message = error.message
        status = "timed_out" if category == "timeout" else "failed"
        self.repo.update_run(
            task.id,
            attempt,
            status=status,
            finished_at=finished,
            error_category=category,
            error_message=message,
        )
        self.usage.record(
            task_id=task.id,
            project_id=task.project_id,
            provider=plan.provider,
            model=plan.model,
            task=str(task.task),
            started_at=started_at,
            finished_at=finished,
            usage=None,
            success=False,
            error_category=category,
        )
        return _Outcome(
            status=status,
            error=error,
            error_category=category,
            error_message=message,
            retryable=error.retryable,
        )

    # ------------------------------------------------------------------ finish
    def _complete(
        self,
        task: AITask,
        plan: RoutePlan,
        result: GenerationResult,
        *,
        used_fallback: bool = False,
    ) -> None:
        structured = None
        request = json.loads(_request_json(self.repo, task.id))
        if request.get("json_schema") is not None:
            structured = parse_structured(result.text, request["json_schema"])
        self.repo.update_task(
            task.id,
            {
                "status": "completed",
                "provider_id": plan.provider.id,
                "model": result.model or plan.model,
                "result_text": result.text,
                "result_json": json.dumps(structured, ensure_ascii=False)
                if structured is not None
                else None,
                "finished_at": now_iso(),
                "error_code": None,
                "error_message": None,
            },
        )
        if used_fallback:
            logger.info(
                "cloud fallback used",
                extra={"event": "ai_cloud_fallback", "task_id": task.id},
            )

    def _fail(self, task: AITask, error: ProviderError | None) -> None:
        current = self.repo.find_task(task.id)
        if current is None or current.status not in ACTIVE_STATUSES:
            return
        category = error.category if error else "provider_error"
        self.repo.update_task(
            task.id,
            {
                "status": "timed_out" if category == "timeout" else "failed",
                "error_code": error.code if error else "provider_error",
                "error_message": error.message if error else "The AI task failed.",
                "finished_at": now_iso(),
            },
        )

    # ----------------------------------------------------------------- helpers
    def _plan_for_task(self, task: AITask, request: dict[str, Any]) -> RoutePlan:
        return self.router.resolve(
            task.task,
            mode=task.mode,
            project_id=task.project_id,
            provider_id=task.provider_id,
            model=task.model,
            prompt_chars=len(str(request.get("prompt", ""))),
        )

    def _build_prompt(self, payload: AITaskCreate) -> tuple[str, str | None, Any]:
        template = None
        if payload.template_key:
            template = self.prompts.repo.find_prompt_by_key(payload.template_key, payload.locale)
            if template is None:
                raise NotFoundError(
                    "Prompt template not found.",
                    details={"template_key": payload.template_key, "locale": payload.locale},
                )
        elif payload.prompt is None:
            template = self.prompts.resolve_for_task(payload.task, payload.locale)

        if template is not None:
            variables = dict(payload.template_variables)
            if payload.prompt:
                variables.setdefault("topic", payload.prompt)
                variables.setdefault("content", payload.prompt)
            if "content" not in variables and "topic" in variables:
                variables["content"] = variables["topic"]
            if "topic" not in variables and "content" in variables:
                variables["topic"] = variables["content"]
            try:
                prompt = self.prompts.render(template, variables)
            except ValueError as exc:
                raise ValidationFailed(str(exc), details={"template_key": template.key}) from exc
            return prompt, template.version.system_prompt, template

        if not payload.prompt:
            raise ValidationFailed(
                "A prompt or a template is required.", details={"field": "prompt"}
            )
        return payload.prompt, None, None

    @staticmethod
    def _data_summary(payload: AITaskCreate, prompt: str) -> str:
        scope = (
            f"the selected project ({payload.project_id})"
            if payload.project_id
            else "no project (standalone request)"
        )
        return (
            f"Prompt text for task '{payload.task}' ({len(prompt)} characters) "
            f"generated for {scope}. No files are uploaded."
        )


class _Outcome:
    __slots__ = ("status", "result", "error", "error_category", "error_message", "retryable")

    def __init__(
        self,
        *,
        status: str,
        result: GenerationResult | None = None,
        error: ProviderError | None = None,
        error_category: str | None = None,
        error_message: str | None = None,
        retryable: bool = False,
    ) -> None:
        self.status = status
        self.result = result
        self.error = error
        self.error_category = error_category
        self.error_message = error_message
        self.retryable = retryable


def _format_duration(seconds: float) -> str:
    if seconds >= 60:
        return f"{int(seconds // 60)} minutes"
    return f"{seconds:g} seconds"


def _request_json(repo: AIRepository, task_id: str) -> str:
    with repo.db.connection() as conn:
        row = conn.execute("SELECT request_json FROM ai_tasks WHERE id = ?", (task_id,)).fetchone()
    if row is None:
        raise ProviderUnavailableError("AI task not found.", details={"task_id": task_id})
    return row["request_json"]


def _error_for(exc: Exception) -> ProviderError:
    """Map a routing refusal onto a provider error so the job records a reason."""
    if isinstance(exc, ProviderError):
        return exc
    from app.core.errors import AppError

    if isinstance(exc, AppError):
        error = ProviderError(exc.message, details={"code": exc.code})
        error.code = exc.code
        return error
    return ProviderError("The AI task could not start.")
