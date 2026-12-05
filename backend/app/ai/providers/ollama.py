"""Ollama adapter — the local, on-device provider.

Talks to the user's own Ollama service (default ``http://127.0.0.1:11434``).
Nothing here downloads models: a missing model is reported so the user can pull
it deliberately.
"""

from __future__ import annotations

import json
import time
from collections.abc import AsyncIterator
from typing import Any

import httpx
from app.ai.contracts import (
    GenerationRequest,
    GenerationResult,
    ProviderHealth,
    ProviderKind,
    TokenUsage,
)
from app.ai.errors import ProviderModelMissingError, ProviderResponseError
from app.ai.providers.base import HTTPAdapter, ModelInfo

DEFAULT_BASE_URL = "http://127.0.0.1:11434"
# Ollama reports these for every model it serves; anything else stays unclaimed.
BASE_CAPABILITIES = ("chat", "streaming")


class OllamaAdapter(HTTPAdapter):
    kind = ProviderKind.OLLAMA

    def __init__(
        self,
        *,
        provider_id: str = "ollama-local",
        base_url: str = DEFAULT_BASE_URL,
        model: str | None = None,
        timeout: float = 120.0,
    ) -> None:
        super().__init__(
            provider_id=provider_id,
            base_url=base_url or DEFAULT_BASE_URL,
            model=model,
            timeout=timeout,
        )

    # ------------------------------------------------------------- discovery
    async def version(self) -> str | None:
        data = await self._request_json("GET", "/api/version")
        version = data.get("version")
        return str(version) if isinstance(version, str) else None

    async def list_models(self) -> list[str]:
        return [model.name for model in await self.describe_models()]

    async def describe_models(self) -> list[ModelInfo]:
        data = await self._request_json("GET", "/api/tags")
        raw_models = data.get("models")
        if not isinstance(raw_models, list):
            raise ProviderResponseError(
                details={"provider_id": self.provider_id, "reason": "missing_models"}
            )
        models: list[ModelInfo] = []
        for item in raw_models:
            if not isinstance(item, dict):
                continue
            name = item.get("name") or item.get("model")
            if not isinstance(name, str) or not name:
                continue
            details = item.get("details") if isinstance(item.get("details"), dict) else {}
            size = item.get("size")
            models.append(
                ModelInfo(
                    name=name,
                    family=_str(details.get("family")),
                    parameter_size=_str(details.get("parameter_size")),
                    quantization=_str(details.get("quantization_level")),
                    size_bytes=size if isinstance(size, int) else None,
                    context_window=None,
                    capabilities=BASE_CAPABILITIES,
                )
            )
        return models

    async def health(self) -> ProviderHealth:
        started = time.perf_counter()
        try:
            models = await self.list_models()
        except Exception as exc:  # noqa: BLE001 - health reports instead of raising
            from app.core.errors import AppError

            message = exc.message if isinstance(exc, AppError) else "Ollama check failed."
            return ProviderHealth(
                provider_id=self.provider_id,
                available=False,
                model=self.default_model,
                error=message,
            )
        return ProviderHealth(
            provider_id=self.provider_id,
            available=True,
            model=self.default_model,
            model_count=len(models),
            latency_ms=int((time.perf_counter() - started) * 1000),
        )

    # ------------------------------------------------------------- inference
    def _messages(self, request: GenerationRequest) -> list[dict[str, str]]:
        messages: list[dict[str, str]] = []
        if request.system_prompt:
            messages.append({"role": "system", "content": request.system_prompt})
        messages.append({"role": "user", "content": request.prompt})
        return messages

    def _payload(self, request: GenerationRequest, *, stream: bool) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": self._model_for(request),
            "messages": self._messages(request),
            "stream": stream,
            "options": {
                "temperature": request.temperature,
                "num_predict": request.max_tokens,
            },
        }
        if request.json_schema is not None:
            payload["format"] = "json"
        return payload

    async def generate(self, request: GenerationRequest) -> GenerationResult:
        started = time.perf_counter()
        data = await self._request_json(
            "POST",
            "/api/chat",
            payload=self._payload(request, stream=False),
            model_missing_on_404=True,
        )
        message = data.get("message")
        text = message.get("content") if isinstance(message, dict) else None
        if not isinstance(text, str):
            raise ProviderResponseError(
                details={"provider_id": self.provider_id, "reason": "missing_content"}
            )
        prompt_tokens = data.get("prompt_eval_count")
        completion_tokens = data.get("eval_count")
        usage = TokenUsage(
            prompt_tokens=prompt_tokens if isinstance(prompt_tokens, int) else 0,
            completion_tokens=completion_tokens if isinstance(completion_tokens, int) else 0,
            total_tokens=(prompt_tokens if isinstance(prompt_tokens, int) else 0)
            + (completion_tokens if isinstance(completion_tokens, int) else 0),
        )
        return GenerationResult(
            text=text,
            provider_id=self.provider_id,
            model=str(data.get("model") or self._model_for(request)),
            latency_ms=int((time.perf_counter() - started) * 1000),
            usage=usage,
        )

    async def stream(self, request: GenerationRequest) -> AsyncIterator[str]:
        payload = self._payload(request, stream=True)
        url = f"{self.base_url}/api/chat"
        try:
            async with (
                httpx.AsyncClient(timeout=self.timeout, trust_env=False) as client,
                client.stream("POST", url, json=payload, headers=self._headers()) as response,
            ):
                self._raise_for_status(response, model_missing_on_404=True)
                async for line in response.aiter_lines():
                    if not line.strip():
                        continue
                    try:
                        chunk = json.loads(line)
                    except json.JSONDecodeError as exc:
                        raise ProviderResponseError(
                            details={
                                "provider_id": self.provider_id,
                                "reason": "invalid_stream_chunk",
                            }
                        ) from exc
                    if isinstance(chunk, dict) and chunk.get("error"):
                        raise ProviderModelMissingError(
                            str(chunk["error"]),
                            details={"provider_id": self.provider_id},
                        )
                    message = chunk.get("message") if isinstance(chunk, dict) else None
                    content = message.get("content") if isinstance(message, dict) else None
                    if isinstance(content, str) and content:
                        yield content
                    if isinstance(chunk, dict) and chunk.get("done"):
                        break
        except (httpx.ConnectError, httpx.ConnectTimeout) as exc:  # pragma: no cover
            from app.ai.errors import ProviderConnectionError

            raise ProviderConnectionError(details={"provider_id": self.provider_id}) from exc
        except httpx.TimeoutException as exc:  # pragma: no cover - exercised via stream tests
            from app.ai.errors import ProviderTimeoutError

            raise ProviderTimeoutError(details={"provider_id": self.provider_id}) from exc
        except httpx.HTTPError as exc:  # pragma: no cover
            from app.ai.errors import ProviderConnectionError

            raise ProviderConnectionError(details={"provider_id": self.provider_id}) from exc


def _str(value: object) -> str | None:
    return value if isinstance(value, str) and value else None
