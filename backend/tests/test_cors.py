"""CORS preflight must allow every verb the renderer uses."""

from __future__ import annotations

import pytest
from app.core.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient

RENDERER_ORIGIN = "http://127.0.0.1:5173"


def _settings(tmp_path) -> Settings:
    return Settings(
        environment="test",
        data_dir=tmp_path / "data",
        log_to_file=False,
        log_level="WARNING",
        ai_secret_backend="memory",
        ai_retry_base_delay=0.0,
        cors_origins=[RENDERER_ORIGIN, "null"],
    )


@pytest.mark.parametrize("origin", [RENDERER_ORIGIN, "null"])
def test_preflight_allows_renderer_methods(tmp_path, origin: str) -> None:
    with TestClient(create_app(_settings(tmp_path))) as client:
        for method in ("GET", "POST", "PUT", "PATCH", "DELETE"):
            response = client.options(
                "/api/v1/ai/settings",
                headers={
                    "Origin": origin,
                    "Access-Control-Request-Method": method,
                    "Access-Control-Request-Headers": "content-type,x-app-token",
                },
            )
            assert response.status_code == 200, (method, response.text)
            assert response.headers["access-control-allow-origin"] == origin
            assert method in response.headers["access-control-allow-methods"], method
