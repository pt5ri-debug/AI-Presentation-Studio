"""In-process GGUF inference through llama-cpp-python.

The model is loaded from a local ``.gguf`` file and never leaves the machine.
One model stays resident at a time so a 16 GB workstation can switch between
several files without exhausting memory.
"""

from __future__ import annotations

import asyncio
import contextlib
import importlib
import logging
import threading
import time
from collections import OrderedDict
from collections.abc import AsyncIterator, Iterator
from pathlib import Path
from typing import Any

from app.ai.contracts import (
    GenerationRequest,
    GenerationResult,
    ProviderHealth,
    ProviderKind,
    TokenUsage,
)
from app.ai.errors import (
    ContextTooLargeError,
    ProviderBuildMismatchError,
    ProviderError,
    ProviderModelMissingError,
    ProviderResponseError,
    ProviderTimeoutError,
)
from app.ai.local_models import discover_gguf_models, resolve_model_path
from app.ai.providers.base import ModelInfo
from app.core.errors import ProviderUnavailableError

logger = logging.getLogger(__name__)

MAX_CACHED_MODELS = 1
# Conservative prompt estimate: chat templates add tokens around each message.
CHARS_PER_TOKEN = 3
MESSAGE_OVERHEAD_TOKENS = 8
CONTEXT_SAFETY_TOKENS = 128
MIN_OUTPUT_TOKENS = 256
CONTEXT_TOO_LARGE_MESSAGE = (
    "The prompt is too large for the configured context window. "
    "Generate a smaller scope, shorten the plan, or increase the context window."
)

_MODEL_CACHE: OrderedDict[tuple[str, int, int, int], Any] = OrderedDict()
_CACHE_LOCK = threading.RLock()
_LOAD_LOCK = threading.Lock()
_GENERATION_LOCK = threading.Lock()


def engine_status() -> tuple[bool, str | None]:
    """Return whether llama-cpp-python can be imported, plus its version."""
    try:
        module = importlib.import_module("llama_cpp")
    except Exception as exc:  # noqa: BLE001 - missing native wheel is expected
        return False, str(exc)
    version = getattr(module, "__version__", None)
    return True, version if isinstance(version, str) else None


def loaded_model_names() -> list[str]:
    with _CACHE_LOCK:
        return [Path(key[0]).name for key in _MODEL_CACHE]


def shutdown_models() -> None:
    with _CACHE_LOCK:
        for llama in _MODEL_CACHE.values():
            _close(llama)
        _MODEL_CACHE.clear()


def _close(llama: Any) -> None:
    close = getattr(llama, "close", None)
    if callable(close):
        with contextlib.suppress(Exception):
            close()


def _cache_key(
    path: Path, context_window: int, gpu_layers: int, threads: int
) -> tuple[str, int, int, int]:
    return (str(path), context_window, gpu_layers, threads)


def _load_model(
    path: Path,
    *,
    context_window: int,
    gpu_layers: int,
    threads: int,
) -> Any:
    key = _cache_key(path, context_window, gpu_layers, threads)
    with _LOAD_LOCK:
        with _CACHE_LOCK:
            cached = _MODEL_CACHE.get(key)
            if cached is not None:
                _MODEL_CACHE.move_to_end(key)
                return cached

        try:
            module = importlib.import_module("llama_cpp")
        except Exception as exc:  # noqa: BLE001 - actionable install error
            raise ProviderUnavailableError(
                "llama-cpp-python is not installed. Run `npm run backend:install-llama`.",
                details={"reason": str(exc)},
            ) from exc

        kwargs: dict[str, Any] = {
            "model_path": str(path),
            "n_ctx": context_window,
            "n_gpu_layers": gpu_layers,
            "verbose": False,
        }
        if threads > 0:
            kwargs["n_threads"] = threads
        try:
            llama = module.Llama(**kwargs)
        except Exception as exc:  # noqa: BLE001 - native loader errors vary
            if _is_illegal_instruction(exc):
                raise ProviderBuildMismatchError(
                    "The installed llama-cpp-python build uses CPU instructions "
                    "this computer does not support (Windows error 0xc000001d). "
                    "Run `npm run backend:install-llama` to install the portable build.",
                    details={"model": path.name, "reason": "illegal_instruction"},
                ) from exc
            reason = str(exc)[:300]
            raise ProviderResponseError(
                f"The GGUF model could not be loaded: {reason}",
                details={"model": path.name, "reason": reason},
            ) from exc

        with _CACHE_LOCK:
            while len(_MODEL_CACHE) >= MAX_CACHED_MODELS:
                _, evicted = _MODEL_CACHE.popitem(last=False)
                _close(evicted)
            _MODEL_CACHE[key] = llama
        return llama


class LlamaCppAdapter:
    kind = ProviderKind.LLAMA_CPP

    def __init__(
        self,
        *,
        provider_id: str = "llama-cpp-local",
        models_dir: str | Path | None,
        model: str | None = None,
        context_window: int = 8192,
        gpu_layers: int = 0,
        threads: int = 0,
        timeout: float = 120.0,
    ) -> None:
        self.provider_id = provider_id
        self.models_dir = Path(models_dir).expanduser() if models_dir else None
        self.model = model
        self.default_model = model
        self.context_window = context_window
        self.gpu_layers = gpu_layers
        self.threads = threads
        self.timeout = timeout

    # ------------------------------------------------------------- discovery
    async def list_models(self) -> list[str]:
        return [model.name for model in await self.describe_models()]

    async def describe_models(self) -> list[ModelInfo]:
        return await asyncio.to_thread(
            discover_gguf_models,
            self.models_dir,
            context_window=self.context_window,
        )

    async def health(self) -> ProviderHealth:
        started = time.perf_counter()
        available, version = engine_status()
        if not available:
            return ProviderHealth(
                provider_id=self.provider_id,
                available=False,
                model=self.default_model,
                error="llama-cpp-python is not installed.",
            )
        try:
            models = await self.describe_models()
        except Exception as exc:  # noqa: BLE001 - health reports instead of raising
            from app.core.errors import AppError

            message = exc.message if isinstance(exc, AppError) else "GGUF model scan failed."
            return ProviderHealth(
                provider_id=self.provider_id,
                available=False,
                model=self.default_model,
                error=message,
            )
        if self.default_model:
            try:
                await asyncio.to_thread(resolve_model_path, self.models_dir, self.default_model)
            except ProviderModelMissingError as exc:
                return ProviderHealth(
                    provider_id=self.provider_id,
                    available=False,
                    model=self.default_model,
                    error=exc.message,
                )
        return ProviderHealth(
            provider_id=self.provider_id,
            available=True,
            model=self.default_model,
            model_count=len(models),
            latency_ms=int((time.perf_counter() - started) * 1000),
        )

    # ------------------------------------------------------------- inference
    def _model_for(self, request: GenerationRequest) -> str:
        model = self.model or self.default_model
        if not model:
            raise ProviderModelMissingError(
                "Choose a GGUF model before generating content.",
                details={"provider_id": self.provider_id},
            )
        return model

    def _messages(self, request: GenerationRequest) -> list[dict[str, str]]:
        messages: list[dict[str, str]] = []
        if request.system_prompt:
            messages.append({"role": "system", "content": request.system_prompt})
        messages.append({"role": "user", "content": request.prompt})
        return messages

    def _output_budget(self, messages: list[dict[str, str]]) -> int:
        """Cap completion tokens so prompt + output fit inside ``n_ctx``."""
        prompt_tokens = sum(
            max(1, len(message["content"]) // CHARS_PER_TOKEN) + MESSAGE_OVERHEAD_TOKENS
            for message in messages
        )
        available = self.context_window - prompt_tokens - CONTEXT_SAFETY_TOKENS
        if available < MIN_OUTPUT_TOKENS:
            raise ContextTooLargeError(
                CONTEXT_TOO_LARGE_MESSAGE,
                details={
                    "context_window": self.context_window,
                    "estimated_prompt_tokens": prompt_tokens,
                },
            )
        return available

    def _completion_kwargs(self, request: GenerationRequest, *, stream: bool) -> dict[str, Any]:
        messages = self._messages(request)
        kwargs: dict[str, Any] = {
            "messages": messages,
            "temperature": request.temperature,
            "max_tokens": min(request.max_tokens, self._output_budget(messages)),
            "stream": stream,
        }
        if request.json_schema is not None:
            kwargs["response_format"] = {"type": "json_object"}
        return kwargs

    def _chat_completion(self, llama: Any, request: GenerationRequest, *, stream: bool) -> Any:
        kwargs = self._completion_kwargs(request, stream=stream)
        try:
            return llama.create_chat_completion(**kwargs)
        except ProviderError:
            raise
        except Exception as exc:  # noqa: BLE001 - old runtimes reject response_format
            reason = str(exc)
            if "response_format" in kwargs and _mentions_response_format(reason):
                kwargs.pop("response_format")
                return llama.create_chat_completion(**kwargs)
            raise

    def _plain_prompt(self, request: GenerationRequest) -> str:
        parts: list[str] = []
        if request.system_prompt:
            parts.append(request.system_prompt)
        parts.append(request.prompt)
        if request.json_schema is not None:
            parts.append("Return only one valid JSON object. Do not add prose or markdown fences.")
        parts.append("Assistant:")
        return "\n\n".join(parts)

    def _consume_chat(
        self, chunks: Any, cancel_event: threading.Event
    ) -> tuple[str, str, str | None, dict[str, Any] | None]:
        if isinstance(chunks, dict):
            choices = chunks.get("choices")
            choice = choices[0] if isinstance(choices, list) and choices else None
            message = choice.get("message") if isinstance(choice, dict) else None
            text = (
                message.get("content")
                if isinstance(message, dict)
                else choice.get("text")
                if isinstance(choice, dict)
                else None
            )
            reasoning = message.get("reasoning_content") if isinstance(message, dict) else None
            finish_reason = choice.get("finish_reason") if isinstance(choice, dict) else None
            usage = chunks.get("usage") if isinstance(chunks.get("usage"), dict) else None
            return (
                text if isinstance(text, str) else "",
                reasoning if isinstance(reasoning, str) else "",
                finish_reason if isinstance(finish_reason, str) else None,
                usage,
            )

        parts: list[str] = []
        reasoning_parts: list[str] = []
        finish_reason: str | None = None
        usage: dict[str, Any] | None = None
        try:
            for chunk in chunks:
                if cancel_event.is_set():
                    break
                if not isinstance(chunk, dict):
                    continue
                if isinstance(chunk.get("usage"), dict):
                    usage = chunk["usage"]
                choices = chunk.get("choices")
                choice = choices[0] if isinstance(choices, list) and choices else None
                if not isinstance(choice, dict):
                    continue
                delta = choice.get("delta")
                if isinstance(delta, dict):
                    content = delta.get("content")
                    if isinstance(content, str):
                        parts.append(content)
                    reasoning = delta.get("reasoning_content")
                    if isinstance(reasoning, str):
                        reasoning_parts.append(reasoning)
                reason = choice.get("finish_reason")
                if isinstance(reason, str):
                    finish_reason = reason
        finally:
            close = getattr(chunks, "close", None)
            if callable(close):
                with contextlib.suppress(Exception):
                    close()
        return "".join(parts), "".join(reasoning_parts), finish_reason, usage

    def _chat_stream(
        self, llama: Any, request: GenerationRequest, cancel_event: threading.Event
    ) -> tuple[str, str, str | None, dict[str, Any] | None]:
        kwargs = self._completion_kwargs(request, stream=True)
        try:
            return self._consume_chat(llama.create_chat_completion(**kwargs), cancel_event)
        except Exception as exc:  # noqa: BLE001 - old runtimes reject response_format
            if "response_format" in kwargs and _mentions_response_format(str(exc)):
                kwargs.pop("response_format")
                return self._consume_chat(llama.create_chat_completion(**kwargs), cancel_event)
            raise

    def _plain_stream(
        self, llama: Any, request: GenerationRequest, cancel_event: threading.Event
    ) -> tuple[str, str, str | None, dict[str, Any] | None]:
        prompt = self._plain_prompt(request)
        messages = [{"role": "user", "content": prompt}]
        chunks = llama.create_completion(
            prompt=prompt,
            temperature=request.temperature,
            max_tokens=min(request.max_tokens, self._output_budget(messages)),
            stream=True,
        )
        if isinstance(chunks, dict):
            return self._consume_chat(chunks, cancel_event)

        parts: list[str] = []
        finish_reason: str | None = None
        usage: dict[str, Any] | None = None
        try:
            for chunk in chunks:
                if cancel_event.is_set():
                    break
                if not isinstance(chunk, dict):
                    continue
                if isinstance(chunk.get("usage"), dict):
                    usage = chunk["usage"]
                choices = chunk.get("choices")
                choice = choices[0] if isinstance(choices, list) and choices else None
                if not isinstance(choice, dict):
                    continue
                text = choice.get("text")
                if isinstance(text, str):
                    parts.append(text)
                reason = choice.get("finish_reason")
                if isinstance(reason, str):
                    finish_reason = reason
        finally:
            close = getattr(chunks, "close", None)
            if callable(close):
                with contextlib.suppress(Exception):
                    close()
        return "".join(parts), "", finish_reason, usage

    def _usage_from(self, raw: dict[str, Any] | None) -> TokenUsage:
        if isinstance(raw, dict):
            prompt_tokens = _int(raw.get("prompt_tokens"))
            completion_tokens = _int(raw.get("completion_tokens"))
            total_tokens = _int(raw.get("total_tokens"))
            if prompt_tokens or completion_tokens or total_tokens:
                return TokenUsage(
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    total_tokens=total_tokens or prompt_tokens + completion_tokens,
                )
        return TokenUsage()

    def _generate_sync(
        self, request: GenerationRequest, cancel_event: threading.Event
    ) -> tuple[str, TokenUsage]:
        model = self._model_for(request)
        path = resolve_model_path(self.models_dir, model)
        with _GENERATION_LOCK:
            llama = _load_model(
                path,
                context_window=self.context_window,
                gpu_layers=self.gpu_layers,
                threads=self.threads,
            )
            try:
                text, reasoning, finish_reason, usage = self._chat_stream(
                    llama, request, cancel_event
                )
                _ensure_text(text, reasoning, finish_reason, self.provider_id)
            except Exception as exc:  # noqa: BLE001 - retry models without chat support
                if _should_fallback_to_plain(exc):
                    try:
                        text, reasoning, finish_reason, usage = self._plain_stream(
                            llama, request, cancel_event
                        )
                        _ensure_text(text, reasoning, finish_reason, self.provider_id)
                        return text, self._usage_from(usage)
                    except Exception as fallback_error:  # noqa: BLE001 - keep original error
                        logger.debug("plain completion fallback failed", exc_info=fallback_error)
                if isinstance(exc, ProviderError):
                    raise
                reason = str(exc)[:300]
                if _mentions_context_limit(reason):
                    raise ContextTooLargeError(
                        CONTEXT_TOO_LARGE_MESSAGE,
                        details={"model": model, "reason": reason},
                    ) from exc
                raise ProviderResponseError(
                    f"The local GGUF model could not generate a response: {reason}",
                    details={"model": model, "reason": reason},
                ) from exc
        return text, self._usage_from(usage)

    async def generate(self, request: GenerationRequest) -> GenerationResult:
        started = time.perf_counter()
        model = self._model_for(request)
        cancel_event = threading.Event()
        try:
            text, usage = await asyncio.wait_for(
                asyncio.to_thread(self._generate_sync, request, cancel_event),
                timeout=self.timeout,
            )
        except TimeoutError as exc:
            cancel_event.set()
            raise ProviderTimeoutError(
                "The local model did not finish within "
                f"{_duration(self.timeout)}. Try a smaller model or a smaller scope.",
                details={"provider_id": self.provider_id, "timeout_seconds": self.timeout},
            ) from exc
        except asyncio.CancelledError:
            cancel_event.set()
            raise
        except ProviderError:
            raise
        except Exception as exc:  # noqa: BLE001 - unknown native failure
            raise ProviderResponseError(
                "The local GGUF model failed.",
                details={"model": model, "reason": str(exc)[:300]},
            ) from exc
        return GenerationResult(
            text=text,
            provider_id=self.provider_id,
            model=model,
            latency_ms=int((time.perf_counter() - started) * 1000),
            usage=usage,
        )

    def _stream_sync(
        self, request: GenerationRequest, cancel_event: threading.Event
    ) -> Iterator[str]:
        model = self._model_for(request)
        path = resolve_model_path(self.models_dir, model)
        with _GENERATION_LOCK:
            llama = _load_model(
                path,
                context_window=self.context_window,
                gpu_layers=self.gpu_layers,
                threads=self.threads,
            )
            try:
                chunks = self._chat_completion(llama, request, stream=True)
                for chunk in chunks:
                    if cancel_event.is_set():
                        break
                    choices = chunk.get("choices") if isinstance(chunk, dict) else None
                    delta = (
                        choices[0].get("delta") if isinstance(choices, list) and choices else None
                    )
                    content = delta.get("content") if isinstance(delta, dict) else None
                    if isinstance(content, str) and content:
                        yield content
            except ProviderError:
                raise
            except Exception as exc:  # noqa: BLE001 - native runtime errors vary
                reason = str(exc)[:300]
                if _mentions_context_limit(reason):
                    raise ContextTooLargeError(
                        CONTEXT_TOO_LARGE_MESSAGE,
                        details={"model": model, "reason": reason},
                    ) from exc
                raise ProviderResponseError(
                    f"The local GGUF model could not stream a response: {reason}",
                    details={"model": model, "reason": reason},
                ) from exc

    async def stream(self, request: GenerationRequest) -> AsyncIterator[str]:
        loop = asyncio.get_running_loop()
        queue: asyncio.Queue[object] = asyncio.Queue()
        sentinel = object()
        cancel_event = threading.Event()

        def publish(item: object) -> None:
            loop.call_soon_threadsafe(queue.put_nowait, item)

        def run() -> None:
            try:
                for chunk in self._stream_sync(request, cancel_event):
                    publish(chunk)
            except BaseException as exc:  # noqa: BLE001 - forwarded to the async caller
                publish(exc)
            finally:
                publish(sentinel)

        thread = threading.Thread(target=run, name="aps-llama-stream", daemon=True)
        thread.start()
        try:
            while True:
                item = await queue.get()
                if item is sentinel:
                    break
                if isinstance(item, BaseException):
                    if isinstance(item, ProviderError):
                        raise item
                    raise ProviderResponseError(
                        "The local GGUF model failed.",
                        details={"provider_id": self.provider_id},
                    ) from item
                if isinstance(item, str):
                    yield item
        finally:
            cancel_event.set()


def _duration(seconds: float) -> str:
    if seconds >= 60:
        return f"{int(seconds // 60)} minutes"
    return f"{seconds:g} seconds"


def _is_illegal_instruction(error: Exception) -> bool:
    code = getattr(error, "winerror", None)
    if isinstance(code, int) and code & 0xFFFFFFFF == 0xC000001D:
        return True
    return "0xc000001d" in str(error).lower()


def _mentions_response_format(reason: str) -> bool:
    lowered = reason.lower()
    return any(token in lowered for token in ("response_format", "grammar", "json schema"))


def _mentions_context_limit(reason: str) -> bool:
    lowered = reason.lower()
    return any(
        token in lowered
        for token in (
            "exceed context window",
            "exceeds the available context",
            "not enough space left in context",
        )
    )


def _should_fallback_to_plain(error: Exception) -> bool:
    if isinstance(error, ContextTooLargeError):
        return False
    if isinstance(error, ProviderResponseError):
        return error.details.get("reason") in {
            "missing_content",
            "reasoning_only",
            "length_without_content",
        }
    lowered = str(error).lower()
    return any(
        token in lowered
        for token in ("chat template", "chat format", "does not support chat", "no chat template")
    )


def _ensure_text(
    text: str,
    reasoning: str,
    finish_reason: str | None,
    provider_id: str,
) -> None:
    if text.strip():
        return
    if reasoning.strip():
        raise ProviderResponseError(
            "The model returned reasoning but no final content. "
            "Increase the context window or output limit, or choose a non-reasoning model.",
            details={"provider_id": provider_id, "reason": "reasoning_only"},
        )
    if finish_reason == "length":
        raise ProviderResponseError(
            "The model reached the output limit before returning any content. "
            "Increase the context window or reduce the generation scope.",
            details={"provider_id": provider_id, "reason": "length_without_content"},
        )
    raise ProviderResponseError(
        "The local model returned no text. " f"finish_reason={finish_reason or 'unknown'}.",
        details={"provider_id": provider_id, "reason": "missing_content"},
    )


def _int(value: object) -> int:
    return value if isinstance(value, int) and value >= 0 else 0
