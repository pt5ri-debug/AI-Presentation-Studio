"""Credential storage for AI providers.

API keys never touch SQLite, the renderer bundle, logs or `.env` files. They are
written to the operating system credential store through ``keyring`` (Windows
Credential Manager on Windows) and referenced by an opaque name.

If no secure backend exists the store refuses to persist rather than falling back
to a plaintext file. Tests inject ``MemorySecretStore``.
"""

from __future__ import annotations

import logging
from typing import Protocol, runtime_checkable

from app.core.errors import SecretStoreUnavailable

logger = logging.getLogger(__name__)

SERVICE_NAME = "ai-presentation-studio"


@runtime_checkable
class SecretStore(Protocol):
    def set_secret(self, ref: str, value: str) -> None: ...

    def get_secret(self, ref: str) -> str | None: ...

    def delete_secret(self, ref: str) -> None: ...

    def is_available(self) -> bool: ...


class KeyringSecretStore:
    """OS credential store backed by ``keyring`` (DPAPI/Credential Manager on Windows)."""

    def __init__(self, service: str = SERVICE_NAME) -> None:
        self.service = service

    def _backend(self):
        try:
            import keyring
            from keyring.errors import KeyringError
        except ImportError as exc:  # pragma: no cover - keyring is a declared dependency
            raise SecretStoreUnavailable("The credential store library is not installed.") from exc

        backend = keyring.get_keyring()
        # The fail/null backends silently discard writes; treat them as unavailable.
        name = f"{type(backend).__module__}.{type(backend).__name__}".lower()
        if "fail" in name or "null" in name:
            raise SecretStoreUnavailable(
                "No operating-system credential store is available.",
                details={"backend": type(backend).__name__},
            )
        return backend, KeyringError

    def set_secret(self, ref: str, value: str) -> None:
        backend, keyring_error = self._backend()
        try:
            backend.set_password(self.service, ref, value)
        except keyring_error as exc:
            logger.warning("credential write failed", extra={"event": "secret_write_failed"})
            raise SecretStoreUnavailable(
                "The operating-system credential store rejected the write."
            ) from exc

    def get_secret(self, ref: str) -> str | None:
        backend, keyring_error = self._backend()
        try:
            return backend.get_password(self.service, ref)
        except keyring_error as exc:  # pragma: no cover - backend specific
            logger.warning("credential read failed", extra={"event": "secret_read_failed"})
            raise SecretStoreUnavailable(
                "The operating-system credential store could not be read."
            ) from exc

    def delete_secret(self, ref: str) -> None:
        backend, keyring_error = self._backend()
        try:
            backend.delete_password(self.service, ref)
        except keyring_error:
            # Deleting an absent secret is not an error for our callers.
            return

    def is_available(self) -> bool:
        try:
            self._backend()
        except SecretStoreUnavailable:
            return False
        return True


class MemorySecretStore:
    """Process-local store for tests and ephemeral runs. Never persisted."""

    def __init__(self) -> None:
        self._values: dict[str, str] = {}

    def set_secret(self, ref: str, value: str) -> None:
        self._values[ref] = value

    def get_secret(self, ref: str) -> str | None:
        return self._values.get(ref)

    def delete_secret(self, ref: str) -> None:
        self._values.pop(ref, None)

    def is_available(self) -> bool:
        return True


def default_secret_store() -> SecretStore:
    return KeyringSecretStore()
