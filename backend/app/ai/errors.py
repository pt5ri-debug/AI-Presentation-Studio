"""Transport-level provider failures.

Every class carries a stable ``category`` used for routing decisions, retries and
usage records, and a ``retryable`` flag the job manager honours. Messages are
safe to show: they never include credentials or response bodies verbatim.
"""

from __future__ import annotations

from app.core.errors import AppError


class ProviderError(AppError):
    category = "provider_error"
    status_code = 502
    retryable = False

    def __init__(self, message: str | None = None, *, details: dict[str, object] | None = None):
        super().__init__(message, details=details)


class ProviderTimeoutError(ProviderError):
    code = "provider_timeout"
    status_code = 504
    category = "timeout"
    retryable = True
    message = "The AI provider did not answer in time."


class ProviderConnectionError(ProviderError):
    code = "provider_unavailable"
    status_code = 503
    category = "unavailable"
    retryable = True
    message = "The AI provider is not reachable."


class ProviderAuthError(ProviderError):
    code = "provider_auth_failed"
    status_code = 502
    category = "auth"
    retryable = False
    message = "The AI provider rejected the credentials."


class ProviderRateLimitError(ProviderError):
    code = "provider_rate_limited"
    status_code = 502
    category = "rate_limit"
    retryable = True
    message = "The AI provider rate limit was reached."

    def __init__(self, message: str | None = None, *, retry_after: float | None = None):
        details: dict[str, object] = {}
        if retry_after is not None:
            details["retry_after_seconds"] = retry_after
        super().__init__(message, details=details)


class ProviderModelMissingError(ProviderError):
    code = "model_missing"
    status_code = 409
    category = "model_missing"
    retryable = False
    message = "The selected model is not available from this provider."


class ProviderResponseError(ProviderError):
    code = "provider_bad_response"
    status_code = 502
    category = "invalid_response"
    retryable = False
    message = "The AI provider returned a response that could not be read."


class ProviderBuildMismatchError(ProviderError):
    code = "provider_build_mismatch"
    status_code = 503
    category = "unavailable"
    retryable = False
    message = "The installed AI engine is not compatible with this computer's CPU."


class StructuredOutputError(ProviderError):
    code = "invalid_structured_output"
    status_code = 502
    category = "invalid_response"
    retryable = False
    message = "The AI response did not match the required structure."


class ContextTooLargeError(ProviderError):
    code = "context_too_large"
    status_code = 422
    category = "context_limit"
    retryable = False
    message = "The request is larger than the configured context limit."
