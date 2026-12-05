"""Shared HTTP plumbing and the adapter contract for AI providers.

Adapters are the only code that talks to the network. They translate provider
payloads into ``GenerationRequest``/``GenerationResult`` and translate transport
failures into the typed errors in ``app.ai.errors`` so the router and the job
manager can reason about them without knowing the vendor.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable

import httpx
from app.ai.contracts import (
    GenerationRequest,
    GenerationResult,
    ProviderHealth,
    ProviderKind,
)
from app.ai.errors import (
    ProviderAuthError,
    ProviderConnectionError,
    ProviderModelMissingError,
    ProviderRateLimitError,
    ProviderResponseError,
    ProviderTimeoutError,
)

DEFAULT_TIMEOUT_SECONDS = 120.0


@dataclass(frozen=True)
class ModelInfo:
    """Capabilities are only claimed when the provider reports them."""

    name: str
    family: str | None = None
    parameter_size: str | None = None
    quantization: str | None = None
    size_bytes: int | None = None
    context_window: int | None = None
    capabilities: tuple[str, ...] = field(default_factory=tuple)


@runtime_checkable
class ProviderAdapter(Protocol):
    provider_id: str
    kind: ProviderKind
    default_model: str | None

    async def generate(self, request: GenerationRequest) -> GenerationResult: ...

    def stream(self, request: GenerationRequest) -> AsyncIterator[str]: ...

    async def health(self) -> ProviderHealth: ...

    async def list_models(self) -> list[str]: ...

    async def describe_models(self) -> list[ModelInfo]: ...


def _retry_after(response: httpx.Response) -> float | None:
    raw = response.headers.get("retry-after")
    if not raw:
        return None
    try:
        return max(0.0, float(raw))
    except ValueError:
        return None


class HTTPAdapter:
    """Minimal JSON-over-HTTP client with uniform error mapping."""

    kind: ProviderKind
    default_model: str | None = None

    def __init__(
        self,
        *,
        provider_id: str,
        base_url: str,
        model: str | None,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        api_key: str | None = None,
    ) -> None:
        self.provider_id = provider_id
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.default_model = model
        self.timeout = timeout
        self._api_key = api_key

    # ------------------------------------------------------------- transport
    def _headers(self) -> dict[str, str]:
        return {}

    async def _request(
        self,
        method: str,
        path: str,
        *,
        payload: dict[str, Any] | None = None,
        model_missing_on_404: bool = False,
    ) -> httpx.Response:
        url = f"{self.base_url}{path}"
        # A connect timeout means the socket never opened, which is a connection
        # failure rather than a slow model: Windows reports a closed loopback
        # port as a connect timeout instead of ECONNREFUSED.
        try:
            async with httpx.AsyncClient(timeout=self.timeout, trust_env=False) as client:
                response = await client.request(method, url, json=payload, headers=self._headers())
        except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
            raise ProviderConnectionError(
                details={"provider_id": self.provider_id, "path": path}
            ) from exc
        except httpx.TimeoutException as exc:
            raise ProviderTimeoutError(
                details={"provider_id": self.provider_id, "path": path}
            ) from exc
        except httpx.HTTPError as exc:
            raise ProviderConnectionError(
                details={"provider_id": self.provider_id, "path": path}
            ) from exc
        self._raise_for_status(response, model_missing_on_404=model_missing_on_404)
        return response

    def _raise_for_status(self, response: httpx.Response, *, model_missing_on_404: bool) -> None:
        status = response.status_code
        if status < 400:
            return
        details: dict[str, object] = {"provider_id": self.provider_id, "status": status}
        if status in (401, 403):
            raise ProviderAuthError(details=details)
        if status == 404 and model_missing_on_404:
            raise ProviderModelMissingError(details=details)
        if status == 429:
            raise ProviderRateLimitError(retry_after=_retry_after(response))
        if status >= 500:
            raise ProviderConnectionError(details=details)
        raise ProviderResponseError(details=details)

    async def _request_json(
        self,
        method: str,
        path: str,
        *,
        payload: dict[str, Any] | None = None,
        model_missing_on_404: bool = False,
    ) -> dict[str, Any]:
        response = await self._request(
            method, path, payload=payload, model_missing_on_404=model_missing_on_404
        )
        try:
            data = response.json()
        except ValueError as exc:
            raise ProviderResponseError(
                details={"provider_id": self.provider_id, "reason": "invalid_json"}
            ) from exc
        if not isinstance(data, dict):
            raise ProviderResponseError(
                details={"provider_id": self.provider_id, "reason": "unexpected_payload"}
            )
        return data

    def _model_for(self, request: GenerationRequest) -> str:
        model = self.model or self.default_model
        if not model:
            raise ProviderModelMissingError(
                "No model is configured for this provider.",
                details={"provider_id": self.provider_id},
            )
        return model

    async def health(self) -> ProviderHealth:
        try:
            models = await self.list_models()
        except Exception as exc:  # noqa: BLE001 - health reports, never raises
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
            latency_ms=None,
        )
