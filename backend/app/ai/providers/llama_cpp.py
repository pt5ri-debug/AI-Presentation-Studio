"""In-process GGUF inference through llama-cpp-python.

The model is loaded from a local ``.gguf`` file and never leaves the machine.
One model stays resident at a time so a 16 GB workstation can switch between
several files without exhausting memory.
"""

from __future__ import annotations

import asyncio
import contextlib
import importlib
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
    ProviderError,
    ProviderModelMissingError,
    ProviderResponseError,
    ProviderTimeoutError,
)
from app.ai.local_models import discover_gguf_models, resolve_model_path
from app.ai.providers.base import ModelInfo
from app.core.errors import ProviderUnavailableError

MAX_CACHED_MODELS = 1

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
            raise ProviderResponseError(
                "The GGUF model could not be loaded.",
                details={"model": path.name, "reason": str(exc)[:300]},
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

    def _completion_kwargs(self, request: GenerationRequest, *, stream: bool) -> dict[str, Any]:
        kwargs: dict[str, Any] = {
            "messages": self._messages(request),
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
            "stream": stream,
        }
        if request.json_schema is not None:
            kwargs["response_format"] = {"type": "json_object"}
        return kwargs

    def _generate_sync(self, request: GenerationRequest) -> tuple[str, TokenUsage]:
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
                response = llama.create_chat_completion(
                    **self._completion_kwargs(request, stream=False)
                )
            except ProviderError:
                raise
            except Exception as exc:  # noqa: BLE001 - native runtime errors vary
                raise ProviderResponseError(
                    "The local GGUF model could not generate a response.",
                    details={"model": model, "reason": str(exc)[:300]},
                ) from exc
        choices = response.get("choices") if isinstance(response, dict) else None
        message = choices[0].get("message") if isinstance(choices, list) and choices else None
        text = message.get("content") if isinstance(message, dict) else None
        if not isinstance(text, str):
            raise ProviderResponseError(
                details={"provider_id": self.provider_id, "reason": "missing_content"}
            )
        usage_raw = response.get("usage") if isinstance(response.get("usage"), dict) else {}
        prompt_tokens = _int(usage_raw.get("prompt_tokens"))
        completion_tokens = _int(usage_raw.get("completion_tokens"))
        return text, TokenUsage(
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=_int(usage_raw.get("total_tokens")) or prompt_tokens + completion_tokens,
        )

    async def generate(self, request: GenerationRequest) -> GenerationResult:
        started = time.perf_counter()
        model = self._model_for(request)
        try:
            text, usage = await asyncio.wait_for(
                asyncio.to_thread(self._generate_sync, request),
                timeout=self.timeout,
            )
        except TimeoutError as exc:
            raise ProviderTimeoutError(details={"provider_id": self.provider_id}) from exc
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

    def _stream_sync(self, request: GenerationRequest) -> Iterator[str]:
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
                chunks = llama.create_chat_completion(
                    **self._completion_kwargs(request, stream=True)
                )
                for chunk in chunks:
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
                raise ProviderResponseError(
                    "The local GGUF model could not stream a response.",
                    details={"model": model, "reason": str(exc)[:300]},
                ) from exc

    async def stream(self, request: GenerationRequest) -> AsyncIterator[str]:
        loop = asyncio.get_running_loop()
        queue: asyncio.Queue[object] = asyncio.Queue()
        sentinel = object()

        def publish(item: object) -> None:
            loop.call_soon_threadsafe(queue.put_nowait, item)

        def run() -> None:
            try:
                for chunk in self._stream_sync(request):
                    publish(chunk)
            except BaseException as exc:  # noqa: BLE001 - forwarded to the async caller
                publish(exc)
            finally:
                publish(sentinel)

        thread = threading.Thread(target=run, name="aps-llama-stream", daemon=True)
        thread.start()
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


def _int(value: object) -> int:
    return value if isinstance(value, int) and value >= 0 else 0
