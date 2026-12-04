"""Project API: create, read, update, duplicate, delete, search and sort."""

from __future__ import annotations

import pytest
from app.core.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient

PAYLOAD = {
    "name": "Cybersecurity Fundamentals",
    "description": "Five day foundation course",
    "main_subject": "Network security",
    "presentation_language": "en",
    "interface_language": "en",
    "target_audience": "IT staff",
    "training_level": "intermediate",
    "training_days": 5,
    "location": "",
}

ARABIC_PAYLOAD = {
    **PAYLOAD,
    "name": "أساسيات الأمن السيبراني",
    "description": "برنامج تدريبي لمدة خمسة أيام",
    "main_subject": "أمن الشبكات",
    "presentation_language": "ar",
    "interface_language": "ar",
}


def _create(api: TestClient, payload: dict[str, object] | None = None) -> dict[str, object]:
    response = api.post("/api/v1/projects", json=payload or PAYLOAD)
    assert response.status_code == 201, response.text
    return response.json()


def test_create_project_defaults_and_identity(api: TestClient) -> None:
    body = _create(api)

    assert body["name"] == PAYLOAD["name"]
    assert body["training_days"] == 5
    assert body["status"] == "draft"
    assert body["schema_version"] == "2"
    assert body["last_opened_at"] is None
    assert len(str(body["id"])) == 32
    assert body["created_at"] == body["updated_at"]


def test_create_arabic_mixed_language_project(api: TestClient) -> None:
    body = _create(api, {**ARABIC_PAYLOAD, "presentation_language": "mixed"})

    assert body["name"] == "أساسيات الأمن السيبراني"
    assert body["presentation_language"] == "mixed"
    assert body["interface_language"] == "ar"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("name", "   "),
        ("name", ""),
        ("training_days", 0),
        ("training_days", 61),
        ("training_level", "guru"),
        ("presentation_language", "fr"),
        ("interface_language", "fr"),
    ],
)
def test_create_rejects_invalid_values(api: TestClient, field: str, value: object) -> None:
    response = api.post("/api/v1/projects", json={**PAYLOAD, field: value})

    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "validation_failed"
    assert error["details"]["errors"][0]["loc"] == ["body", field]


def test_create_rejects_unknown_fields(api: TestClient) -> None:
    response = api.post("/api/v1/projects", json={**PAYLOAD, "title": "legacy"})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_failed"


def test_get_project_and_missing_project(api: TestClient) -> None:
    created = _create(api)

    fetched = api.get(f"/api/v1/projects/{created['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["name"] == PAYLOAD["name"]

    missing = api.get("/api/v1/projects/" + "0" * 32)
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "not_found"


def test_malformed_project_id_is_rejected(api: TestClient) -> None:
    response = api.get("/api/v1/projects/not-an-id")

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_failed"


def test_update_replaces_fields_and_bumps_updated_at(api: TestClient) -> None:
    created = _create(api)
    updated_payload = {
        **PAYLOAD,
        "name": "Advanced Cybersecurity",
        "training_days": 10,
        "training_level": "advanced",
    }

    response = api.put(f"/api/v1/projects/{created['id']}", json=updated_payload)

    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Advanced Cybersecurity"
    assert body["training_days"] == 10
    assert body["training_level"] == "advanced"
    assert body["created_at"] == created["created_at"]
    assert body["id"] == created["id"]


def test_partial_update_keeps_unsupplied_fields(api: TestClient) -> None:
    created = _create(api)

    response = api.put(f"/api/v1/projects/{created['id']}", json={"name": "Renamed only"})

    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Renamed only"
    for field in ("description", "main_subject", "target_audience", "training_days"):
        assert body[field] == created[field]
    assert body["training_level"] == created["training_level"]


def test_update_rejects_an_empty_name(api: TestClient) -> None:
    created = _create(api)

    response = api.put(f"/api/v1/projects/{created['id']}", json={"name": "   "})

    assert response.status_code == 422


def test_update_missing_project_returns_404(api: TestClient) -> None:
    response = api.put("/api/v1/projects/" + "1" * 32, json=PAYLOAD)

    assert response.status_code == 404


def test_duplicate_copies_content_with_a_new_identity(api: TestClient) -> None:
    created = _create(api)

    response = api.post(f"/api/v1/projects/{created['id']}/duplicate")

    assert response.status_code == 201
    copy = response.json()
    assert copy["id"] != created["id"]
    assert copy["name"] == f"{PAYLOAD['name']} (copy)"
    assert copy["description"] == created["description"]
    assert copy["training_days"] == created["training_days"]
    assert copy["last_opened_at"] is None


def test_duplicate_missing_project_returns_404(api: TestClient) -> None:
    response = api.post("/api/v1/projects/" + "2" * 32 + "/duplicate")

    assert response.status_code == 404


def test_open_project_records_last_opened_at(api: TestClient) -> None:
    created = _create(api)
    assert created["last_opened_at"] is None

    opened = api.post(f"/api/v1/projects/{created['id']}/open")

    assert opened.status_code == 200
    assert opened.json()["last_opened_at"] is not None


def test_delete_removes_the_project(api: TestClient) -> None:
    created = _create(api)

    assert api.delete(f"/api/v1/projects/{created['id']}").status_code == 204
    assert api.get(f"/api/v1/projects/{created['id']}").status_code == 404
    assert api.delete(f"/api/v1/projects/{created['id']}").status_code == 404


def test_list_paginates_and_counts(api: TestClient) -> None:
    for index in range(3):
        _create(api, {**PAYLOAD, "name": f"Project {index}"})

    body = api.get("/api/v1/projects", params={"limit": 2, "offset": 0}).json()
    assert body["total"] == 3
    assert len(body["items"]) == 2
    assert body["limit"] == 2

    second = api.get("/api/v1/projects", params={"limit": 2, "offset": 2}).json()
    assert len(second["items"]) == 1


def test_search_matches_name_description_and_subject(api: TestClient) -> None:
    _create(api, {**PAYLOAD, "name": "Data Engineering"})
    _create(api, {**PAYLOAD, "name": "Cloud Native", "description": "Kubernetes deep dive"})
    _create(api, ARABIC_PAYLOAD)

    by_name = api.get("/api/v1/projects", params={"search": "cloud"}).json()
    assert [item["name"] for item in by_name["items"]] == ["Cloud Native"]

    by_description = api.get("/api/v1/projects", params={"search": "kubernetes"}).json()
    assert [item["name"] for item in by_description["items"]] == ["Cloud Native"]

    by_subject = api.get("/api/v1/projects", params={"search": "أمن"}).json()
    assert [item["name"] for item in by_subject["items"]] == ["أساسيات الأمن السيبراني"]

    empty = api.get("/api/v1/projects", params={"search": "nothing-here"}).json()
    assert empty["total"] == 0
    assert empty["items"] == []


def test_search_treats_wildcards_literally(api: TestClient) -> None:
    _create(api, {**PAYLOAD, "name": "100% Coverage"})
    _create(api, {**PAYLOAD, "name": "Plain Project"})

    body = api.get("/api/v1/projects", params={"search": "%"}).json()

    assert [item["name"] for item in body["items"]] == ["100% Coverage"]


def test_sort_by_name_and_recent(api: TestClient) -> None:
    first = _create(api, {**PAYLOAD, "name": "Alpha"})
    _create(api, {**PAYLOAD, "name": "Beta"})

    by_name = api.get("/api/v1/projects", params={"sort": "name"}).json()
    assert [item["name"] for item in by_name["items"]] == ["Alpha", "Beta"]

    api.post(f"/api/v1/projects/{first['id']}/open")
    recent = api.get("/api/v1/projects", params={"sort": "recent"}).json()
    assert recent["items"][0]["id"] == first["id"]


def test_list_rejects_invalid_sort(api: TestClient) -> None:
    response = api.get("/api/v1/projects", params={"sort": "sideways"})

    assert response.status_code == 422


def test_projects_survive_an_application_restart(settings: Settings) -> None:
    with TestClient(create_app(settings)) as first_run:
        first_run.headers["x-app-token"] = first_run.app.state.app_token
        created = _create(first_run)

    with TestClient(create_app(settings)) as second_run:
        second_run.headers["x-app-token"] = second_run.app.state.app_token
        listing = second_run.get("/api/v1/projects").json()
        assert listing["total"] == 1
        assert listing["items"][0]["id"] == created["id"]
        assert listing["items"][0]["name"] == PAYLOAD["name"]
