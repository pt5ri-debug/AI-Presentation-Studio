"""Application error taxonomy and normalized API error envelope."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ErrorBody(BaseModel):
    code: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)
    request_id: str | None = None


class ErrorResponse(BaseModel):
    error: ErrorBody


class AppError(Exception):
    """Base class for expected, user-facing failures."""

    code = "internal_error"
    status_code = 500
    message = "An unexpected error occurred."

    def __init__(
        self,
        message: str | None = None,
        *,
        details: dict[str, Any] | None = None,
        code: str | None = None,
        status_code: int | None = None,
    ) -> None:
        self.message = message or type(self).message
        self.details = details or {}
        if code:
            self.code = code
        if status_code:
            self.status_code = status_code
        super().__init__(self.message)

    def to_body(self, request_id: str | None = None) -> ErrorBody:
        return ErrorBody(
            code=self.code,
            message=self.message,
            details=self.details,
            request_id=request_id,
        )


class ValidationFailed(AppError):
    code = "validation_failed"
    status_code = 422
    message = "The request payload is invalid."


class NotFoundError(AppError):
    code = "not_found"
    status_code = 404
    message = "The requested resource was not found."


class ConflictError(AppError):
    code = "conflict"
    status_code = 409
    message = "The resource already exists or is in a conflicting state."


class UnauthorizedError(AppError):
    code = "unauthorized"
    status_code = 401
    message = "A valid application token is required."


class ProviderUnavailableError(AppError):
    code = "provider_unavailable"
    status_code = 503
    message = "The requested AI provider is unavailable."


class StorageError(AppError):
    code = "storage_error"
    status_code = 500
    message = "Local storage operation failed."


class ConsentRequiredError(AppError):
    """Cloud transmission needs an explicit, recorded consent decision."""

    code = "consent_required"
    status_code = 403
    message = "Cloud processing requires explicit consent for this provider."


class SecretStoreUnavailable(AppError):
    """No secure credential store is available on this machine."""

    code = "secret_store_unavailable"
    status_code = 503
    message = "Secure credential storage is not available on this system."


class LocalOnlyEnforced(AppError):
    """The user locked the application to local AI."""

    code = "local_only_enforced"
    status_code = 409
    message = "The application is locked to local AI, so cloud processing is disabled."
