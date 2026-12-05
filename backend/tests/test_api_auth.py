from __future__ import annotations

from app.core.security import TOKEN_HEADER
from fastapi.testclient import TestClient


def test_meta_requires_token(client: TestClient) -> None:
    response = client.get("/api/v1/meta")
    assert response.status_code == 401
    body = response.json()
    assert body["error"]["code"] == "unauthorized"
    assert body["error"]["request_id"]


def test_wrong_token_is_rejected(client: TestClient) -> None:
    response = client.get("/api/v1/meta", headers={TOKEN_HEADER: "wrong-token"})
    assert response.status_code == 401


def test_empty_token_is_rejected(client: TestClient) -> None:
    response = client.get("/api/v1/meta", headers={TOKEN_HEADER: ""})
    assert response.status_code == 401


def test_meta_returns_capabilities(api: TestClient) -> None:
    response = api.get("/api/v1/meta")
    assert response.status_code == 200
    body = response.json()
    assert body["api_version"] == "v1"
    assert body["supported_languages"] == ["en", "ar"]
    assert "content" in body["ai_tasks"]
    assert "llama_cpp" in body["ai_provider_kinds"]


def test_unknown_route_returns_envelope(api: TestClient) -> None:
    response = api.get("/api/v1/does-not-exist")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"
