"""OpenAI (and OpenAI-compatible) adapter.

Uses the Chat Completions endpoint. Capabilities are limited to what the
endpoint actually provides here: chat, streaming and JSON object output.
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
from app.ai.errors import ProviderResponseError, ProviderTimeoutError
from app.ai.providers.base import HTTPAdapter, ModelInfo

DEFAULT_BASE_URL = "https://api.openai.com/v1"
CAPABILITIES = ("chat", "streaming", "json")


class OpenAIAdapter(HTTPAdapter):
    kind = ProviderKind.OPENAI

    def __init__(
        self,
        *,
        provider_id: str = "openai-cloud",
        base_url: str = DEFAULT_BASE_URL,
        model: str | None = None,
        timeout: float = 120.0,
        api_key: str | None = None,
    ) -> None:
        super().__init__(
            provider_id=provider_id,
            base_url=base_url or DEFAULT_BASE_URL,
            model=model,
            timeout=timeout,
            api_key=api_key,
        )

    def _headers(self) -> dict[str, str]:
        headers = {"content-type": "application/json"}
        if self._api_key:
            headers["authorization"] = f"Bearer {self._api_key}"
        return headers

    # ------------------------------------------------------------- discovery
    async def list_models(self) -> list[str]:
        return [model.name for model in await self.describe_models()]

    async def describe_models(self) -> list[ModelInfo]:
        data = await self._request_json("GET", "/models")
        raw = data.get("data")
        if not isinstance(raw, list):
            raise ProviderResponseError(
                details={"provider_id": self.provider_id, "reason": "missing_data"}
            )
        models: list[ModelInfo] = []
        for item in raw:
            if not isinstance(item, dict):
                continue
            name = item.get("id")
            if isinstance(name, str) and name:
                models.append(ModelInfo(name=name, capabilities=CAPABILITIES))
        return models

    async def health(self) -> ProviderHealth:
        started = time.perf_counter()
        try:
            models = await self.list_models()
        except Exception as exc:  # noqa: BLE001 - health reports instead of raising
            from app.core.errors import AppError

            message = exc.message if isinstance(exc, AppError) else "Provider check failed."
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
    def _payload(self, request: GenerationRequest, *, stream: bool) -> dict[str, Any]:
        messages: list[dict[str, str]] = []
        if request.system_prompt:
            messages.append({"role": "system", "content": request.system_prompt})
        messages.append({"role": "user", "content": request.prompt})
        payload: dict[str, Any] = {
            "model": self._model_for(request),
            "messages": messages,
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
            "stream": stream,
        }
        if request.json_schema is not None:
            payload["response_format"] = {"type": "json_object"}
        if stream:
            payload["stream_options"] = {"include_usage": True}
        return payload

    async def generate(self, request: GenerationRequest) -> GenerationResult:
        started = time.perf_counter()
        data = await self._request_json(
            "POST",
            "/chat/completions",
            payload=self._payload(request, stream=False),
            model_missing_on_404=True,
        )
        choices = data.get("choices")
        text = None
        message: dict[str, Any] | None = None
        finish_reason: str | None = None
        if isinstance(choices, list) and choices:
            first = choices[0]
            if isinstance(first, dict):
                message = first.get("message") if isinstance(first.get("message"), dict) else None
                finish_reason = first.get("finish_reason")
                if message is not None and isinstance(message.get("content"), str):
                    text = message["content"]
        if text is None:
            reasoning = message.get("reasoning_content") if message else None
            if isinstance(reasoning, str) and reasoning.strip():
                raise ProviderResponseError(
                    "The provider returned reasoning but no final content. "
                    "Increase the output limit or choose a non-reasoning model.",
                    details={"provider_id": self.provider_id, "reason": "reasoning_only"},
                )
            if finish_reason == "length":
                raise ProviderResponseError(
                    "The provider reached the output limit before returning any content. "
                    "Increase the output limit or reduce the generation scope.",
                    details={"provider_id": self.provider_id, "reason": "length_without_content"},
                )
            raise ProviderResponseError(
                "The provider returned no text. " f"finish_reason={finish_reason or 'unknown'}.",
                details={"provider_id": self.provider_id, "reason": "missing_content"},
            )
        usage_raw = data.get("usage") if isinstance(data.get("usage"), dict) else {}
        usage = TokenUsage(
            prompt_tokens=_int(usage_raw.get("prompt_tokens")),
            completion_tokens=_int(usage_raw.get("completion_tokens")),
            total_tokens=_int(usage_raw.get("total_tokens")),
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
        url = f"{self.base_url}/chat/completions"
        try:
            async with (
                httpx.AsyncClient(timeout=self.timeout, trust_env=False) as client,
                client.stream("POST", url, json=payload, headers=self._headers()) as response,
            ):
                self._raise_for_status(response, model_missing_on_404=True)
                async for line in response.aiter_lines():
                    line = line.strip()
                    if not line or not line.startswith("data:"):
                        continue
                    body = line[len("data:") :].strip()
                    if body == "[DONE]":
                        break
                    try:
                        chunk = json.loads(body)
                    except json.JSONDecodeError as exc:
                        raise ProviderResponseError(
                            details={
                                "provider_id": self.provider_id,
                                "reason": "invalid_stream_chunk",
                            }
                        ) from exc
                    choices = chunk.get("choices") if isinstance(chunk, dict) else None
                    if not isinstance(choices, list) or not choices:
                        continue
                    delta = choices[0].get("delta") if isinstance(choices[0], dict) else None
                    content = delta.get("content") if isinstance(delta, dict) else None
                    if isinstance(content, str) and content:
                        yield content
        except (httpx.ConnectError, httpx.ConnectTimeout) as exc:  # pragma: no cover
            from app.ai.errors import ProviderConnectionError

            raise ProviderConnectionError(details={"provider_id": self.provider_id}) from exc
        except httpx.TimeoutException as exc:  # pragma: no cover
            raise ProviderTimeoutError(details={"provider_id": self.provider_id}) from exc
        except httpx.HTTPError as exc:  # pragma: no cover
            from app.ai.errors import ProviderConnectionError

            raise ProviderConnectionError(details={"provider_id": self.provider_id}) from exc


def _int(value: object) -> int:
    return value if isinstance(value, int) and value >= 0 else 0
