from __future__ import annotations

from fastapi.testclient import TestClient

PAYLOAD = {
    "title": "Cybersecurity Fundamentals",
    "description": "Five day foundation course",
    "language": "en",
    "target_audience": "IT staff",
    "duration_days": 5,
}


def test_create_project(api: TestClient) -> None:
    response = api.post("/api/v1/projects", json=PAYLOAD)
    assert response.status_code == 201
    body = response.json()
    assert body["title"] == PAYLOAD["title"]
    assert body["duration_days"] == 5
    assert body["status"] == "draft"
    assert body["schema_version"] == "1"
    assert len(body["id"]) == 32
    assert body["created_at"] == body["updated_at"]


def test_create_arabic_project(api: TestClient) -> None:
    payload = {**PAYLOAD, "title": "أساسيات الأمن السيبراني", "language": "ar"}
    body = api.post("/api/v1/projects", json=payload).json()
    assert body["language"] == "ar"
    assert body["title"] == "أساسيات الأمن السيبراني"


def test_create_rejects_blank_title(api: TestClient) -> None:
    response = api.post("/api/v1/projects", json={**PAYLOAD, "title": "   "})
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "validation_failed"
    assert error["details"]["errors"][0]["loc"] == ["body", "title"]


def test_create_rejects_unknown_fields(api: TestClient) -> None:
    response = api.post("/api/v1/projects", json={**PAYLOAD, "api_key": "leak"})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_failed"


def test_create_rejects_out_of_range_duration(api: TestClient) -> None:
    response = api.post("/api/v1/projects", json={**PAYLOAD, "duration_days": 90})
    assert response.status_code == 422


def test_list_projects_with_pagination(api: TestClient) -> None:
    for index in range(3):
        api.post("/api/v1/projects", json={**PAYLOAD, "title": f"Course {index}"})

    body = api.get("/api/v1/projects", params={"limit": 2, "offset": 0}).json()
    assert body["total"] == 3
    assert body["limit"] == 2
    assert body["offset"] == 0
    assert len(body["items"]) == 2

    page_two = api.get("/api/v1/projects", params={"limit": 2, "offset": 2}).json()
    assert len(page_two["items"]) == 1


def test_list_rejects_invalid_limit(api: TestClient) -> None:
    response = api.get("/api/v1/projects", params={"limit": 500})
    assert response.status_code == 422


def test_get_project_by_id(api: TestClient) -> None:
    created = api.post("/api/v1/projects", json=PAYLOAD).json()
    fetched = api.get(f"/api/v1/projects/{created['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["id"] == created["id"]


def test_get_missing_project_returns_404(api: TestClient) -> None:
    response = api.get("/api/v1/projects/missing")
    assert response.status_code == 404
    body = response.json()["error"]
    assert body["code"] == "not_found"
    assert body["details"]["project_id"] == "missing"


def test_delete_project(api: TestClient) -> None:
    created = api.post("/api/v1/projects", json=PAYLOAD).json()
    assert api.delete(f"/api/v1/projects/{created['id']}").status_code == 204
    assert api.get(f"/api/v1/projects/{created['id']}").status_code == 404


def test_delete_missing_project_returns_404(api: TestClient) -> None:
    assert api.delete("/api/v1/projects/missing").status_code == 404


def test_projects_are_isolated_per_data_dir(client: TestClient, auth_headers, tmp_path) -> None:
    client.headers.update(auth_headers)
    client.post("/api/v1/projects", json=PAYLOAD)

    from app.core.config import Settings
    from app.main import create_app

    other_app = create_app(
        Settings(
            environment="test",
            data_dir=tmp_path / "other-data",
            log_to_file=False,
            log_level="WARNING",
        )
    )
    with TestClient(other_app) as other_client:
        other_client.headers.update({"x-app-token": other_app.state.app_token})
        assert other_client.get("/api/v1/projects").json()["total"] == 0
