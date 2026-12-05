"""Phase 6 quality review, findings, approvals, reports and edit history."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient
from tests.support.presentation_helpers import generated_deck


def review(api: TestClient, presentation_id: str, **payload) -> dict:
    response = api.post(
        f"/api/v1/quality/presentations/{presentation_id}/reviews",
        json={"scope": "full", **payload},
    )
    assert response.status_code == 201, response.text
    return response.json()


def findings(api: TestClient, presentation_id: str, **params) -> dict:
    response = api.get(
        f"/api/v1/quality/presentations/{presentation_id}/findings",
        params=params,
    )
    assert response.status_code == 200, response.text
    return response.json()


def codes(api: TestClient, presentation_id: str) -> set[str]:
    return {item["code"] for item in findings(api, presentation_id, limit=1000)["items"]}


def open_codes(api: TestClient, presentation_id: str) -> set[str]:
    return {
        item["code"]
        for item in findings(api, presentation_id, limit=1000)["items"]
        if item["status"] in {"OPEN", "IN_PROGRESS"}
    }


def add_slide(api: TestClient, presentation_id: str, **payload) -> dict:
    response = api.post(
        f"/api/v1/presentations/{presentation_id}/slides",
        json=payload,
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_review_dashboard_and_findings(api: TestClient) -> None:
    _, deck = generated_deck(api)
    run = review(api, deck["id"])
    assert run["status"] == "completed"
    assert run["checks_total"] > 0

    dashboard = api.get(f"/api/v1/quality/presentations/{deck['id']}/dashboard")
    assert dashboard.status_code == 200, dashboard.text
    body = dashboard.json()
    assert body["presentation_id"] == deck["id"]
    assert body["total_slides"] == len(deck["slides"])
    assert body["latest_run_id"] == run["id"]
    assert body["category_statuses"]

    listing = findings(api, deck["id"])
    assert listing["total"] >= 1
    assert listing["items"][0]["severity"] in {"CRITICAL", "MAJOR", "MINOR", "SUGGESTION"}


def test_finding_status_and_events(api: TestClient) -> None:
    _, deck = generated_deck(api)
    review(api, deck["id"])
    finding = findings(api, deck["id"], limit=1)["items"][0]
    updated = api.patch(
        f"/api/v1/quality/findings/{finding['id']}",
        json={"status": "RESOLVED", "reviewer": "owner", "resolution_note": "Fixed"},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["status"] == "RESOLVED"
    events = api.get(f"/api/v1/quality/findings/{finding['id']}/events")
    assert events.status_code == 200
    assert events.json()


def test_approval_blocks_then_approves_and_edit_invalidates(api: TestClient) -> None:
    _, deck = generated_deck(api)
    review(api, deck["id"])
    readiness = api.get(f"/api/v1/quality/presentations/{deck['id']}/readiness").json()
    assert readiness["status"] in {"CORRECTIONS_REQUIRED", "READY_FOR_APPROVAL"}

    blocked = api.post(
        f"/api/v1/quality/presentations/{deck['id']}/approvals",
        json={"decision": "approve", "actor": "owner", "notes": "try"},
    )
    if readiness["blocking_finding_ids"]:
        assert blocked.status_code == 409

    for finding_id in readiness["blocking_finding_ids"]:
        resolved = api.patch(
            f"/api/v1/quality/findings/{finding_id}",
            json={
                "status": "RESOLVED",
                "reviewer": "owner",
                "resolution_note": "Reviewed and corrected",
            },
        )
        assert resolved.status_code == 200, resolved.text

    approved = api.post(
        f"/api/v1/quality/presentations/{deck['id']}/approvals",
        json={"decision": "approve", "actor": "owner", "notes": "Approved"},
    )
    assert approved.status_code == 200, approved.text
    assert (
        api.get(f"/api/v1/quality/presentations/{deck['id']}/readiness").json()["status"]
        == "APPROVED"
    )

    slide = deck["slides"][0]
    edited = api.patch(
        f"/api/v1/presentations/slides/{slide['id']}",
        json={"title": "Materially changed"},
    )
    assert edited.status_code == 200, edited.text
    readiness_after = api.get(f"/api/v1/quality/presentations/{deck['id']}/readiness").json()
    assert readiness_after["status"] == "CORRECTIONS_REQUIRED"
    approvals = api.get(f"/api/v1/quality/presentations/{deck['id']}/approvals").json()
    assert any(item["decision"] == "invalidated" for item in approvals["items"])


def test_approval_with_exception_records_justification(api: TestClient) -> None:
    _, deck = generated_deck(api)
    review(api, deck["id"])
    readiness = api.get(f"/api/v1/quality/presentations/{deck['id']}/readiness").json()
    blocking = [
        api.get(f"/api/v1/quality/findings/{finding_id}").json()
        for finding_id in readiness["blocking_finding_ids"]
    ]
    for finding in blocking:
        if finding["severity"] == "CRITICAL":
            api.patch(
                f"/api/v1/quality/findings/{finding['id']}",
                json={"status": "RESOLVED", "reviewer": "owner", "resolution_note": "Fixed"},
            )
    readiness = api.get(f"/api/v1/quality/presentations/{deck['id']}/readiness").json()
    majors = []
    for finding_id in readiness["blocking_finding_ids"]:
        current = api.get(f"/api/v1/quality/findings/{finding_id}").json()
        if current["severity"] == "MAJOR":
            majors.append(current)
    payload = {
        "decision": "approve",
        "actor": "owner",
        "notes": "Accepted with justification",
        "exceptions": [
            {"finding_id": finding["id"], "justification": "Accepted by the owner for this run."}
            for finding in majors
        ],
    }
    approved = api.post(f"/api/v1/quality/presentations/{deck['id']}/approvals", json=payload)
    assert approved.status_code == 200, approved.text
    if majors:
        assert approved.json()["exceptions"]
        for finding in majors:
            current = api.get(f"/api/v1/quality/findings/{finding['id']}").json()
            assert current["status"] == "ACCEPTED_WITH_JUSTIFICATION"


def test_language_glossary_and_arabic_direction(api: TestClient) -> None:
    ids, deck = generated_deck(api)
    glossary = api.post(
        "/api/v1/quality/glossary",
        json={
            "project_id": ids["project_id"],
            "source_term": "Encapsulation",
            "preferred_term": "Encapsulation (wrapping)",
            "language": "en",
        },
    )
    assert glossary.status_code == 201, glossary.text
    slide = add_slide(
        api,
        deck["id"],
        layout="concept",
        title="اختبار عربي",
        body={"bullets": ["Encapsulation wraps data.", "هذا نص عربي"]},
    )
    updated = api.patch(
        f"/api/v1/presentations/slides/{slide['id']}",
        json={"language": "ar", "direction": "ltr"},
    )
    assert updated.status_code == 200, updated.text
    review(api, deck["id"])
    found = codes(api, deck["id"])
    assert "terminology_inconsistent" in found
    assert "arabic_slide_not_rtl" in found
    assert "mixed_script_text" in found

    entry_id = glossary.json()["id"]
    changed = api.patch(
        f"/api/v1/quality/glossary/{entry_id}",
        json={"preferred_term": "Encapsulation"},
    )
    assert changed.status_code == 200
    assert changed.json()["preferred_term"] == "Encapsulation"
    assert api.delete(f"/api/v1/quality/glossary/{entry_id}").status_code == 204


def test_visual_data_notes_and_references_checks(api: TestClient) -> None:
    _, deck = generated_deck(api)
    image_slide = add_slide(
        api,
        deck["id"],
        layout="image_focus",
        title="Missing image",
        body={"image": {"asset_id": "a" * 32, "caption": "Missing"}},
    )
    chart_slide = add_slide(
        api,
        deck["id"],
        layout="chart",
        title="Empty chart",
        body={
            "chart": {
                "kind": "column",
                "categories": ["A"],
                "series": [{"name": "S", "values": [0]}],
                "unit": "",
                "show_labels": False,
            }
        },
    )
    table_slide = add_slide(
        api,
        deck["id"],
        layout="table",
        title="Broken table",
        body={"table": {"columns": ["", "Value"], "rows": [["", "1"]]}},
    )
    diagram_slide = add_slide(
        api,
        deck["id"],
        layout="process_flow",
        title="Broken diagram",
        body={
            "diagram": {
                "kind": "flow",
                "nodes": [
                    {"id": "n1", "label": "Start"},
                    {"id": "n2", "label": "End"},
                ],
                "edges": [],
            }
        },
    )
    notes_slide = add_slide(
        api,
        deck["id"],
        layout="exercise",
        title="Leaky exercise",
        body={"bullets": ["The answer is Transport layer"], "answer": "Transport layer"},
    )
    review(api, deck["id"])
    found = codes(api, deck["id"])
    for code in {
        "missing_image_asset",
        "chart_all_zero",
        "chart_unit_missing",
        "chart_labels_hidden",
        "table_header_missing",
        "table_empty_cells",
        "diagram_edges_missing",
        "activity_notes_missing",
        "answer_leak",
    }:
        assert code in found, code
    for slide in (image_slide, chart_slide, table_slide, diagram_slide, notes_slide):
        assert slide["id"]


def test_export_integrity_requirement(api: TestClient) -> None:
    _, deck = generated_deck(api)
    updated = api.put(
        f"/api/v1/quality/settings?project_id={deck['project_id']}",
        json={"rules": {"require_pptx": True}},
    )
    assert updated.status_code == 200, updated.text
    review(api, deck["id"])
    assert "pptx_export_missing" in codes(api, deck["id"])

    exported = api.post(f"/api/v1/presentations/{deck['id']}/exports/pptx")
    assert exported.status_code == 201, exported.text
    review(api, deck["id"])
    assert "pptx_export_missing" not in open_codes(api, deck["id"])


def test_report_generation_and_download(api: TestClient) -> None:
    _, deck = generated_deck(api)
    run = review(api, deck["id"])
    preview = api.get(f"/api/v1/quality/presentations/{deck['id']}/report")
    assert preview.status_code == 200, preview.text
    body = preview.json()
    assert body["review_run_id"] == run["id"]
    assert body["findings_summary"]["total"] >= 1

    generated = api.post(f"/api/v1/quality/presentations/{deck['id']}/reports?run_id={run['id']}")
    assert generated.status_code == 201, generated.text
    report = generated.json()
    assert report["byte_size"] > 500
    download = api.get(f"/api/v1/quality/reports/{report['id']}/download")
    assert download.status_code == 200
    assert download.content[:5] == b"%PDF-"


def test_edit_history_undo_redo_autosave_and_compare(api: TestClient) -> None:
    _, deck = generated_deck(api)
    slide = deck["slides"][0]
    original_version = deck["current_version"]
    edited = api.patch(
        f"/api/v1/presentations/slides/{slide['id']}?autosave=true",
        json={"title": "Autosaved title"},
    )
    assert edited.status_code == 200, edited.text
    events = api.get(f"/api/v1/quality/presentations/{deck['id']}/edits")
    assert events.status_code == 200
    assert events.json()["items"][0]["action"] == "autosave"

    undone = api.post(f"/api/v1/quality/presentations/{deck['id']}/undo")
    assert undone.status_code == 200, undone.text
    assert undone.json()["slides"][0]["title"] == slide["title"]

    redone = api.post(f"/api/v1/quality/presentations/{deck['id']}/redo")
    assert redone.status_code == 200, redone.text
    assert redone.json()["slides"][0]["title"] == "Autosaved title"

    comparison = api.get(
        f"/api/v1/quality/presentations/{deck['id']}/versions/compare"
        f"?from_version={original_version}&to_version={redone.json()['current_version']}"
    )
    assert comparison.status_code == 200, comparison.text
    assert comparison.json()["changed"]


def test_stale_results_are_not_presented_as_current(api: TestClient) -> None:
    _, deck = generated_deck(api)
    review(api, deck["id"])
    slide = deck["slides"][0]
    api.patch(
        f"/api/v1/presentations/slides/{slide['id']}",
        json={"title": "Changed after review"},
    )
    dashboard = api.get(f"/api/v1/quality/presentations/{deck['id']}/dashboard").json()
    assert dashboard["stale"] > 0
    assert dashboard["overall_status"] == "stale"

    rechecked = api.post(
        f"/api/v1/quality/presentations/{deck['id']}/reviews",
        json={"scope": "slide", "slide_ids": [slide["id"]]},
    )
    assert rechecked.status_code == 201, rechecked.text
    dashboard = api.get(f"/api/v1/quality/presentations/{deck['id']}/dashboard").json()
    assert dashboard["stale"] == 0


def test_quality_settings_validation(api: TestClient) -> None:
    settings = api.get("/api/v1/quality/settings")
    assert settings.status_code == 200
    assert settings.json()["rules"]["max_bullets"] >= 1
    updated = api.put(
        "/api/v1/quality/settings",
        json={"rules": {"max_bullets": 5, "require_notes": False}},
    )
    assert updated.status_code == 200
    assert updated.json()["rules"]["max_bullets"] == 5
    assert updated.json()["rules"]["require_notes"] is False


def test_quality_routes_require_auth(client: TestClient) -> None:
    response = client.get("/api/v1/quality/settings")
    assert response.status_code == 401


def test_quality_repository_uses_real_sqlite(app: FastAPI) -> None:
    with app.state.db.connection() as conn:
        rows = conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name LIKE 'quality_%'"
        ).fetchall()
    assert {row["name"] for row in rows} >= {
        "quality_settings",
        "quality_review_runs",
        "quality_findings",
        "quality_approvals",
        "quality_reports",
    }


def test_export_does_not_make_review_stale(api: TestClient) -> None:
    _, deck = generated_deck(api)
    review(api, deck["id"])
    before = api.get(f"/api/v1/presentations/{deck['id']}").json()["current_version"]

    exported = api.post(f"/api/v1/presentations/{deck['id']}/exports/pptx")
    assert exported.status_code == 201, exported.text
    after = api.get(f"/api/v1/presentations/{deck['id']}").json()["current_version"]
    assert after == before

    dashboard = api.get(f"/api/v1/quality/presentations/{deck['id']}/dashboard").json()
    assert dashboard["stale"] == 0
    assert dashboard["overall_status"] != "stale"
