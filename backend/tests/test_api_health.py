from __future__ import annotations

from app import __version__
from fastapi.testclient import TestClient


def test_liveness_needs_no_token(client: TestClient) -> None:
    response = client.get("/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readiness_reports_database_and_migrations(client: TestClient) -> None:
    response = client.get("/health/ready")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ready"
    assert body["database"] is True
    assert body["migrations"] == ["0001", "0002", "0003", "0004", "0005", "0006", "0007", "0008"]


def test_health_aggregate(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["version"] == __version__
    assert body["environment"] == "test"
    assert body["uptime_seconds"] >= 0


def test_security_headers_and_request_id(client: TestClient) -> None:
    response = client.get("/health/live", headers={"x-request-id": "trace-1"})
    assert response.headers["x-request-id"] == "trace-1"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "no-referrer"


def test_request_id_is_generated_when_absent(client: TestClient) -> None:
    response = client.get("/health/live")
    assert len(response.headers["x-request-id"]) == 32


def test_root_reports_api_identity(client: TestClient) -> None:
    body = client.get("/").json()
    assert body["name"] == "AI Presentation Studio API"
    assert body["version"] == __version__
