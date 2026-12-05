"""Smoke test against a real ``python run.py`` process over real HTTP.

The other API tests use ``TestClient``, which bypasses uvicorn, the CLI entry
point and the on-disk token handshake the desktop shell relies on. This module
boots the same process the Electron main process boots and exercises it with
plain HTTP, so a broken entry point cannot pass the suite.
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
TOKEN_HEADER = "x-app-token"
STARTUP_TIMEOUT_SECONDS = 30.0


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _lower_headers(headers: Any) -> dict[str, str]:
    return {name.lower(): value for name, value in headers.items()}


def _request(
    url: str, *, token: str | None = None, method: str = "GET", payload: Any = None
) -> tuple[int, dict[str, str], Any]:
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if token is not None:
        headers[TOKEN_HEADER] = token
    request = urllib.request.Request(  # noqa: S310 - loopback http only
        url, data=data, headers=headers, method=method
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:  # noqa: S310
            body = response.read().decode("utf-8")
            return (
                response.status,
                _lower_headers(response.headers),
                (json.loads(body) if body else None),
            )
    except urllib.error.HTTPError as error:
        body = error.read().decode("utf-8")
        return error.code, _lower_headers(error.headers), json.loads(body) if body else None


def _wait_until_healthy(base_url: str, process: subprocess.Popen[str]) -> None:
    deadline = time.monotonic() + STARTUP_TIMEOUT_SECONDS
    while time.monotonic() < deadline:
        if process.poll() is not None:
            output = process.stdout.read() if process.stdout else ""
            raise AssertionError(f"backend exited early with {process.returncode}:\n{output}")
        try:
            status, _, _ = _request(f"{base_url}/health/live")
            if status == 200:
                return
        except (urllib.error.URLError, ConnectionError, OSError):
            pass
        time.sleep(0.1)
    raise AssertionError("backend did not become healthy in time")


@pytest.fixture(scope="module")
def server(tmp_path_factory: pytest.TempPathFactory) -> Iterator[dict[str, Any]]:
    data_dir = tmp_path_factory.mktemp("smoke-data")
    port = _free_port()
    environment = {
        **os.environ,
        "APS_HOST": "127.0.0.1",
        "APS_PORT": str(port),
        "APS_DATA_DIR": str(data_dir),
        "APS_ENVIRONMENT": "test",
        "APS_LOG_TO_FILE": "false",
        "PYTHONUNBUFFERED": "1",
    }
    process = subprocess.Popen(  # noqa: S603 - fixed argv, no shell
        [sys.executable, "run.py"],
        cwd=BACKEND_DIR,
        env=environment,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    base_url = f"http://127.0.0.1:{port}"
    try:
        _wait_until_healthy(base_url, process)
        token = (data_dir / "app_token").read_text(encoding="utf-8").strip()
        yield {"base_url": base_url, "token": token, "data_dir": data_dir}
    finally:
        process.terminate()
        try:
            process.wait(timeout=15)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=15)


def test_health_is_public_and_reports_migrations(server: dict[str, Any]) -> None:
    base_url = server["base_url"]
    status, headers, body = _request(f"{base_url}/health")

    assert status == 200
    assert body["status"] == "ready"
    assert body["database"] is True
    assert body["migrations"] == ["0001", "0002", "0003", "0004", "0005", "0006", "0007", "0008"]
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["x-frame-options"] == "DENY"
    assert headers["x-request-id"]


def test_token_file_is_written_with_owner_only_permissions(server: dict[str, Any]) -> None:
    token_path = Path(server["data_dir"]) / "app_token"
    assert token_path.read_text(encoding="utf-8").strip() == server["token"]
    if os.name != "nt":
        assert token_path.stat().st_mode & 0o777 == 0o600


def test_api_rejects_requests_without_the_app_token(server: dict[str, Any]) -> None:
    base_url = server["base_url"]
    status, _, body = _request(f"{base_url}/api/v1/projects")

    assert status == 401
    assert body["error"]["code"] == "unauthorized"
    assert body["error"]["request_id"]


def test_project_lifecycle_over_http(server: dict[str, Any]) -> None:
    base_url = server["base_url"]
    token = server["token"]

    status, _, created = _request(
        f"{base_url}/api/v1/projects",
        token=token,
        method="POST",
        payload={
            "name": "أساسيات الأمن السيبراني",
            "description": "Five day training programme",
            "main_subject": "أمن الشبكات",
            "presentation_language": "ar",
            "interface_language": "ar",
            "target_audience": "IT staff",
            "training_level": "beginner",
            "training_days": 5,
        },
    )
    assert status == 201
    assert created["presentation_language"] == "ar"
    assert created["training_days"] == 5
    project_id = created["id"]

    status, _, listing = _request(f"{base_url}/api/v1/projects", token=token)
    assert status == 200
    assert listing["total"] == 1
    assert listing["items"][0]["id"] == project_id

    status, _, fetched = _request(f"{base_url}/api/v1/projects/{project_id}", token=token)
    assert status == 200
    assert fetched["name"] == created["name"]

    status, _, updated = _request(
        f"{base_url}/api/v1/projects/{project_id}",
        token=token,
        method="PUT",
        payload={
            "name": "أساسيات الأمن السيبراني — محدث",
            "description": created["description"],
            "main_subject": created["main_subject"],
            "presentation_language": "ar",
            "interface_language": "ar",
            "target_audience": created["target_audience"],
            "training_level": "beginner",
            "training_days": 6,
            "location": "",
        },
    )
    assert status == 200
    assert updated["name"].endswith("محدث")
    assert updated["training_days"] == 6

    status, _, duplicate = _request(
        f"{base_url}/api/v1/projects/{project_id}/duplicate", token=token, method="POST"
    )
    assert status == 201
    assert duplicate["id"] != project_id

    status, _, _ = _request(
        f"{base_url}/api/v1/projects/{project_id}", token=token, method="DELETE"
    )
    assert status == 204

    status, _, missing = _request(f"{base_url}/api/v1/projects/{project_id}", token=token)
    assert status == 404
    assert missing["error"]["code"] == "not_found"


def test_invalid_payload_returns_structured_validation_error(server: dict[str, Any]) -> None:
    base_url = server["base_url"]
    status, _, body = _request(
        f"{base_url}/api/v1/projects",
        token=server["token"],
        method="POST",
        payload={"name": "", "training_days": 0},
    )

    assert status == 422
    assert body["error"]["code"] == "validation_failed"
    assert body["error"]["details"]["errors"]
