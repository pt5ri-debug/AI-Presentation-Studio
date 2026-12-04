"""Credential store behaviour.

The keyring-backed store is exercised through the real ``keyring`` package with an
in-memory backend injected, so the wrapper logic is tested without depending on a
desktop keychain.
"""

from __future__ import annotations

import pytest
from app.ai.secrets import KeyringSecretStore, MemorySecretStore
from app.core.errors import SecretStoreUnavailable


class _FakeBackend:
    """Minimal stand-in for a working OS keychain."""

    def __init__(self) -> None:
        self.values: dict[tuple[str, str], str] = {}

    def set_password(self, service: str, username: str, password: str) -> None:
        self.values[(service, username)] = password

    def get_password(self, service: str, username: str) -> str | None:
        return self.values.get((service, username))

    def delete_password(self, service: str, username: str) -> None:
        self.values.pop((service, username), None)


def test_memory_store_roundtrip() -> None:
    store = MemorySecretStore()

    store.set_secret("provider-1", "secret-value")
    assert store.get_secret("provider-1") == "secret-value"

    store.delete_secret("provider-1")
    assert store.get_secret("provider-1") is None
    assert store.is_available() is True


def test_keyring_store_roundtrip_with_injected_backend(monkeypatch: pytest.MonkeyPatch) -> None:
    import keyring

    backend = _FakeBackend()
    monkeypatch.setattr(keyring, "get_keyring", lambda: backend)
    store = KeyringSecretStore(service="aps-test")

    store.set_secret("openai", "sk-value")
    assert store.get_secret("openai") == "sk-value"
    assert backend.values[("aps-test", "openai")] == "sk-value"

    store.delete_secret("openai")
    assert store.get_secret("openai") is None
    # Deleting twice must not raise.
    store.delete_secret("openai")


def test_failed_backend_is_reported_as_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    import keyring
    from keyring.backends.fail import Keyring

    monkeypatch.setattr(keyring, "get_keyring", lambda: Keyring())
    store = KeyringSecretStore()

    assert store.is_available() is False
    with pytest.raises(SecretStoreUnavailable):
        store.set_secret("openai", "sk-value")


def test_plaintext_fallback_does_not_exist() -> None:
    """There is deliberately no file backend: unsupported platforms refuse to store."""
    import app.ai.secrets as module

    assert not hasattr(module, "FileSecretStore")
