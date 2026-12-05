"""End-to-end tests for the Phase 5 presentation API."""

from __future__ import annotations

import io
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image
from tests.support.content_helpers import build_plan, create_package
from tests.support.presentation_helpers import (
    build_deck,
    generate_presentation,
    generated_deck,
    new_presentation,
    plan_presentation,
)


def _png(size: tuple[int, int] = (320, 180)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", size, (31, 111, 235)).save(buffer, format="PNG")
    return buffer.getvalue()


# ------------------------------------------------------------------- lifecycle
def test_create_uses_plan_defaults(api: TestClient) -> None:
    ids = build_deck(api)
    presentation = new_presentation(api, ids)

    assert presentation["title"] == "Network Security"
    assert presentation["theme_key"] == "corporate"
    assert presentation["language"] == "en"
    assert presentation["direction"] == "ltr"
    assert presentation["status"] == "draft"
    assert presentation["slide_width_in"] == 13.333
    assert presentation["slide_height_in"] == 7.5
    assert presentation["slides"] == []
    assert presentation["theme"]["builtin"] is True


def test_create_requires_a_content_package(api: TestClient) -> None:
    ids = build_plan(api)
    response = api.post(
        "/api/v1/presentations",
        json={"project_id": ids["project_id"], "plan_id": ids["plan_id"]},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_failed"


def test_create_rejects_unknown_theme_and_mismatched_plan(api: TestClient) -> None:
    ids = build_deck(api)
    unknown = api.post(
        "/api/v1/presentations",
        json={
            "project_id": ids["project_id"],
            "plan_id": ids["plan_id"],
            "package_id": ids["package_id"],
            "theme_key": "does-not-exist",
        },
    )
    assert unknown.status_code == 422

    other = build_deck(api)
    mismatched = api.post(
        "/api/v1/presentations",
        json={
            "project_id": ids["project_id"],
            "plan_id": ids["plan_id"],
            "package_id": other["package_id"],
        },
    )
    assert mismatched.status_code == 422


def test_list_update_archive_and_delete(api: TestClient) -> None:
    ids = build_deck(api)
    presentation = new_presentation(api, ids)

    listing = api.get(f"/api/v1/presentations?project_id={ids['project_id']}")
    assert listing.status_code == 200
    assert listing.json()["total"] == 1

    updated = api.patch(
        f"/api/v1/presentations/{presentation['id']}",
        json={"title": "Security deck", "theme_key": "technical", "include_notes": False},
    )
    assert updated.status_code == 200
    assert updated.json()["title"] == "Security deck"
    assert updated.json()["theme_key"] == "technical"
    assert updated.json()["include_notes"] is False

    archived = api.post(f"/api/v1/presentations/{presentation['id']}/archive")
    assert archived.json()["status"] == "archived"
    assert api.get(f"/api/v1/presentations?project_id={ids['project_id']}").json()["total"] == 0
    assert (
        api.get(
            f"/api/v1/presentations?project_id={ids['project_id']}&include_archived=true"
        ).json()["total"]
        == 1
    )

    assert api.delete(f"/api/v1/presentations/{presentation['id']}").status_code == 204
    assert api.get(f"/api/v1/presentations/{presentation['id']}").status_code == 404


def test_deleting_the_project_cascades_the_presentation(api: TestClient) -> None:
    ids = build_deck(api)
    presentation = new_presentation(api, ids)
    assert api.delete(f"/api/v1/projects/{ids['project_id']}").status_code == 204
    assert api.get(f"/api/v1/presentations/{presentation['id']}").status_code == 404


def test_requests_require_the_application_token(client: TestClient) -> None:
    response = client.get("/api/v1/presentations?project_id=" + "a" * 32)
    assert response.status_code == 401


# ---------------------------------------------------------------------- themes
def test_themes_list_create_update_and_delete(api: TestClient) -> None:
    ids = build_deck(api)
    listing = api.get(f"/api/v1/presentations/themes?project_id={ids['project_id']}")
    assert listing.status_code == 200
    assert listing.json()["total"] == 10

    created = api.post(
        "/api/v1/presentations/themes",
        json={
            "project_id": ids["project_id"],
            "name": "Brand 2026",
            "description": "House colours",
            "tokens": {"primary": "#0055AA", "accent": "#FF8800"},
        },
    )
    assert created.status_code == 201
    theme = created.json()
    assert theme["key"] == "brand-2026"
    assert theme["tokens"]["primary"] == "#0055AA"
    assert theme["builtin"] is False

    duplicate = api.post(
        "/api/v1/presentations/themes",
        json={"project_id": ids["project_id"], "key": "brand-2026", "name": "Again"},
    )
    assert duplicate.status_code == 409

    updated = api.patch(f"/api/v1/presentations/themes/{theme['id']}", json={"name": "Brand 2027"})
    assert updated.json()["name"] == "Brand 2027"

    presentation = new_presentation(api, ids, theme_key="brand-2026")
    assert presentation["theme"]["key"] == "brand-2026"

    assert api.delete(f"/api/v1/presentations/themes/{theme['id']}").status_code == 204


def test_builtin_theme_is_read_only(api: TestClient) -> None:
    build_deck(api)
    response = api.patch("/api/v1/presentations/themes/builtin:corporate", json={"name": "Mine"})
    assert response.status_code == 404


# ------------------------------------------------------------------------ plan
def test_program_plan_covers_every_content_type(api: TestClient) -> None:
    ids = build_deck(api)
    presentation = new_presentation(api, ids)
    plan = plan_presentation(api, presentation["id"])

    layouts = [slide["layout"] for slide in plan["slides"]]
    for expected in (
        "title",
        "course_overview",
        "section_divider",
        "agenda",
        "objectives",
        "topic_intro",
        "concept",
        "process_flow",
        "two_column",
        "chart",
        "table",
        "exercise",
        "quiz",
        "takeaways",
        "references",
        "closing",
    ):
        assert expected in layouts, expected

    assert plan["coverage"]["topics"] == 2
    assert plan["coverage"]["topics_covered"] == 2
    assert plan["coverage"]["tables"] >= 1
    assert plan["coverage"]["charts"] >= 1
    assert plan["estimated_slide_count"] == len(plan["slides"])
    assert plan["direction"] == "ltr"


def test_plan_scope_day_session_and_topic(api: TestClient) -> None:
    ids = build_deck(api)
    presentation = new_presentation(api, ids)
    session_plan = plan_presentation(
        api, presentation["id"], scope="session", scope_id=ids["session_ids"][0]
    )
    assert session_plan["scope"] == "session"
    assert any(slide["layout"] == "section_divider" for slide in session_plan["slides"])
    assert session_plan["slides"][0]["layout"] != "title"

    topic_plan = plan_presentation(
        api, presentation["id"], scope="topic", scope_id=ids["topic_ids"][1]
    )
    assert topic_plan["scope"] == "topic"
    assert {
        slide["source_id"] for slide in topic_plan["slides"] if slide["source_kind"] == "topic"
    } == {ids["topic_ids"][1]}

    invalid = api.post(
        f"/api/v1/presentations/{presentation['id']}/plan",
        json={"scope": "day", "scope_id": "0" * 32},
    )
    assert invalid.status_code == 422


def test_plan_budget_never_silently_deletes_content(api: TestClient) -> None:
    ids = build_deck(api, topics_per_session=3)
    presentation = new_presentation(api, ids, target_slide_count=5)
    plan = plan_presentation(api, presentation["id"])

    assert plan["estimated_slide_count"] > 5
    assert any("cannot be met" in warning for warning in plan["warnings"])
    covered = {slide["source_id"] for slide in plan["slides"] if slide["source_kind"] == "topic"}
    assert covered == set(ids["topic_ids"])


def test_generate_persists_slides_elements_and_notes(api: TestClient) -> None:
    ids = build_deck(api)
    presentation = new_presentation(api, ids)
    plan_presentation(api, presentation["id"])
    detail = generate_presentation(api, presentation["id"])

    assert detail["status"] == "generated"
    assert len(detail["slides"]) == detail["slide_count"]
    assert detail["current_version"] == 1
    assert all(slide["elements"] for slide in detail["slides"])
    assert any(slide["notes"] for slide in detail["slides"])
    body_slides = [
        element
        for slide in detail["slides"]
        for element in slide["elements"]
        if element["kind"] == "text" and element["payload"]["role"] == "body"
    ]
    assert body_slides

    jobs = api.get(f"/api/v1/presentations/{presentation['id']}/jobs").json()
    assert jobs[0]["status"] == "completed"
    job = api.get(f"/api/v1/presentations/jobs/{jobs[0]['id']}").json()
    assert job["progress"] == 100
    assert api.post(f"/api/v1/presentations/jobs/{job['id']}/cancel").status_code == 409


def test_slide_editing_recomposes_and_versions_restore(api: TestClient) -> None:
    _, detail = generated_deck(api)
    slide = detail["slides"][3]

    edited = api.patch(
        f"/api/v1/presentations/slides/{slide['id']}",
        json={"title": "Edited title", "body": {"bullets": ["A new bullet"]}, "notes": "New note"},
    )
    assert edited.status_code == 200
    assert edited.json()["title"] == "Edited title"
    title_element = next(
        element
        for element in edited.json()["elements"]
        if element["kind"] == "text" and element["payload"]["role"] == "title"
    )
    assert title_element["payload"]["text"] == "Edited title"

    versions = api.get(f"/api/v1/presentations/{detail['id']}/versions").json()["items"]
    assert versions[0]["version"] > 1

    restored = api.post(
        f"/api/v1/presentations/{detail['id']}/versions/restore", json={"version": 1}
    )
    assert restored.status_code == 200
    assert restored.json()["slides"][3]["title"] == slide["title"]


def test_slide_add_duplicate_reorder_and_delete(api: TestClient) -> None:
    _, detail = generated_deck(api)
    presentation_id = detail["id"]
    original_count = len(detail["slides"])

    added = api.post(
        f"/api/v1/presentations/{presentation_id}/slides",
        json={"layout": "concept", "title": "Manual slide", "body": {"bullets": ["Manual"]}},
    )
    assert added.status_code == 201
    new_slide = added.json()
    assert (
        len(api.get(f"/api/v1/presentations/{presentation_id}").json()["slides"])
        == original_count + 1
    )

    duplicate = api.post(f"/api/v1/presentations/slides/{new_slide['id']}/duplicate")
    assert duplicate.status_code == 201
    assert duplicate.json()["title"] == "Manual slide"

    slides = api.get(f"/api/v1/presentations/{presentation_id}").json()["slides"]
    order = [slide["id"] for slide in reversed(slides)]
    reordered = api.post(
        f"/api/v1/presentations/{presentation_id}/slides/reorder", json={"slide_ids": order}
    )
    assert reordered.status_code == 200
    assert [slide["id"] for slide in reordered.json()] == order

    assert api.delete(f"/api/v1/presentations/slides/{new_slide['id']}").status_code == 204
    assert api.get(f"/api/v1/presentations/slides/{new_slide['id']}").status_code == 404


def test_assets_upload_attach_and_delete(api: TestClient) -> None:
    _, detail = generated_deck(api)
    presentation_id = detail["id"]

    upload = api.post(
        f"/api/v1/presentations/{presentation_id}/assets",
        files={"file": ("diagram.png", _png(), "image/png")},
    )
    assert upload.status_code == 201, upload.text
    asset = upload.json()
    assert asset["mime_type"] == "image/png"
    assert asset["width_px"] == 320
    assert asset["url"].endswith("/content")

    content = api.get(f"/api/v1/presentations/assets/{asset['id']}/content")
    assert content.status_code == 200
    assert content.content[:8] == b"\x89PNG\r\n\x1a\n"

    slide = next(slide for slide in detail["slides"] if slide["layout"] == "topic_intro")
    body = dict(slide["body"])
    body["image"] = {"asset_id": asset["id"], "caption": "Packet capture"}
    patched = api.patch(f"/api/v1/presentations/slides/{slide['id']}", json={"body": body})
    image_element = next(
        element for element in patched.json()["elements"] if element["kind"] == "image"
    )
    assert image_element["payload"]["path"]
    assert Path(image_element["payload"]["path"]).exists()

    invalid = api.post(
        f"/api/v1/presentations/{presentation_id}/assets",
        files={"file": ("vector.svg", b"<svg/>", "image/svg+xml")},
    )
    assert invalid.status_code == 422

    assert api.delete(f"/api/v1/presentations/assets/{asset['id']}").status_code == 204
    assert not Path(image_element["payload"]["path"]).exists()


def test_exports_pptx_and_pdf_are_downloadable(api: TestClient) -> None:
    _, detail = generated_deck(api)
    presentation_id = detail["id"]

    pptx = api.post(f"/api/v1/presentations/{presentation_id}/exports/pptx", json={})
    assert pptx.status_code == 201, pptx.text
    pptx_record = pptx.json()
    assert pptx_record["kind"] == "pptx"
    assert pptx_record["status"] == "completed"
    assert pptx_record["slide_count"] == len(detail["slides"])
    download = api.get(f"/api/v1/presentations/exports/{pptx_record['id']}/download")
    assert download.status_code == 200
    assert download.content[:2] == b"PK"

    pdf = api.post(f"/api/v1/presentations/{presentation_id}/exports/pdf", json={})
    assert pdf.status_code == 201, pdf.text
    pdf_record = pdf.json()
    assert pdf_record["kind"] == "pdf"
    pdf_download = api.get(f"/api/v1/presentations/exports/{pdf_record['id']}/download")
    assert pdf_download.content[:5] == b"%PDF-"

    exports = api.get(f"/api/v1/presentations/{presentation_id}/exports").json()
    assert exports["total"] == 2


def test_export_requires_generated_slides(api: TestClient) -> None:
    ids = build_deck(api)
    presentation = new_presentation(api, ids)
    response = api.post(f"/api/v1/presentations/{presentation['id']}/exports/pptx", json={})
    assert response.status_code == 422


def test_arabic_deck_is_right_to_left(api: TestClient) -> None:
    ids = build_deck(api, language="ar")
    presentation = new_presentation(api, ids, language="ar")
    assert presentation["direction"] == "rtl"
    plan = plan_presentation(api, presentation["id"])
    assert plan["direction"] == "rtl"
    detail = generate_presentation(api, presentation["id"])
    assert all(slide["direction"] == "rtl" for slide in detail["slides"])
    text = " ".join(
        element["payload"].get("text", "")
        for slide in detail["slides"]
        for element in slide["elements"]
        if element["kind"] == "text"
    )
    assert "أمن الشبكات" in text


def test_layout_catalogue_is_exposed(api: TestClient) -> None:
    response = api.get("/api/v1/presentations/layouts")
    assert response.status_code == 200
    assert len(response.json()) == 28
    assert {"key", "slots", "supports"} <= set(response.json()[0])


def test_presentation_can_be_built_without_any_content(api: TestClient) -> None:
    ids = build_plan(api)
    package = create_package(api, ids["plan_id"])
    presentation = new_presentation(
        api,
        {**ids, "package_id": package["id"]},
    )
    plan = plan_presentation(api, presentation["id"])
    assert plan["slides"]
    assert plan["coverage"]["topics_covered"] == 1
    assert any("not approved" in warning for warning in plan["warnings"])
