"""Shared pytest fixtures: every test gets an isolated data directory."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from app.ai.providers.llama_cpp import shutdown_models
from app.core.config import Settings
from app.core.security import TOKEN_HEADER
from app.main import create_app
from fastapi import FastAPI
from fastapi.testclient import TestClient
from tests.support.ai_stub import StubServer
from tests.support.llama_stub import NativeLlama


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(
        environment="test",
        data_dir=tmp_path / "data",
        log_to_file=False,
        log_level="WARNING",
        ai_secret_backend="memory",
        ai_retry_base_delay=0.0,
    )


@pytest.fixture
def app(settings: Settings) -> FastAPI:
    return create_app(settings)


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def auth_headers(app: FastAPI) -> dict[str, str]:
    return {TOKEN_HEADER: app.state.app_token}


@pytest.fixture
def api(client: TestClient, auth_headers: dict[str, str]) -> TestClient:
    """Test client with the local application token applied."""
    client.headers.update(auth_headers)
    return client


@pytest.fixture
def stub_server() -> Iterator[StubServer]:
    server = StubServer()
    try:
        yield server
    finally:
        server.close()


@pytest.fixture
def native_llama(tmp_path, monkeypatch) -> Iterator[NativeLlama]:
    native = NativeLlama(tmp_path / "gguf-models")
    native.add_model()
    native.install(monkeypatch)
    try:
        yield native
    finally:
        shutdown_models()
