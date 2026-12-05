"""End-to-end tests for the Phase 4 content API (packages, editing, gates)."""

from __future__ import annotations

from fastapi.testclient import TestClient
from tests.support.content_helpers import (
    add_day,
    add_objective,
    add_session,
    add_topic,
    build_plan,
    create_package,
    find_topic,
    new_plan,
    new_project,
    save_topic_content,
)


# --------------------------------------------------------------------- packages
def test_create_package_from_plan_inherits_defaults(api: TestClient) -> None:
    ids = build_plan(api, days=2, sessions_per_day=2, topics_per_session=2)

    package = create_package(api, ids["plan_id"])

    assert package["plan_id"] == ids["plan_id"]
    assert package["project_id"] == ids["project_id"]
    assert package["title"] == "Network Security"
    assert package["language"] == "en"
    assert package["training_level"] == "intermediate"
    assert package["target_audience"] == "IT operations staff"
    assert package["content_depth"] == "comprehensive"
    assert package["status"] == "draft"
    assert package["approval_status"] == "pending"
    assert len(package["days"]) == 2
    assert len(package["days"][0]["sessions"]) == 2
    assert len(package["days"][0]["sessions"][0]["topics"]) == 2
    assert package["counts"]["topics_total"] == 8
    assert package["counts"]["topics_with_content"] == 0
    assert package["counts"]["trainer_guides"] == 0


def test_duplicate_package_for_one_plan_is_rejected(api: TestClient) -> None:
    ids = build_plan(api)
    create_package(api, ids["plan_id"])

    response = api.post("/api/v1/content/packages", json={"plan_id": ids["plan_id"]})

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "conflict"


def test_package_requires_an_existing_plan(api: TestClient) -> None:
    response = api.post("/api/v1/content/packages", json={"plan_id": "0" * 32})
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_update_package_and_review_status_flow(api: TestClient) -> None:
    ids = build_plan(api)
    package = create_package(api, ids["plan_id"])

    updated = api.put(
        f"/api/v1/content/packages/{package['id']}",
        json={"title": "Security essentials", "content_depth": "detailed"},
    )
    assert updated.status_code == 200
    assert updated.json()["title"] == "Security essentials"
    assert updated.json()["content_depth"] == "detailed"

    review = api.post(f"/api/v1/content/packages/{package['id']}/submit-review")
    assert review.status_code == 200
    assert review.json()["status"] == "under_review"

    archived = api.post(f"/api/v1/content/packages/{package['id']}/archive")
    assert archived.json()["status"] == "archived"
    listing = api.get(f"/api/v1/content/packages?project_id={ids['project_id']}")
    assert listing.json()["total"] == 0
    listing = api.get(
        f"/api/v1/content/packages?project_id={ids['project_id']}&include_archived=true"
    )
    assert listing.json()["total"] == 1


def test_deleting_the_plan_cascades_the_package(api: TestClient) -> None:
    ids = build_plan(api)
    package = create_package(api, ids["plan_id"])
    save_topic_content(api, package["id"], ids["topic_ids"][0])

    assert api.delete(f"/api/v1/plans/{ids['plan_id']}").status_code == 204

    assert api.get(f"/api/v1/content/packages/{package['id']}").status_code == 404


# ---------------------------------------------------------------- topic editing
def test_manual_topic_edit_marks_the_record(api: TestClient) -> None:
    ids = build_plan(api)
    package = create_package(api, ids["plan_id"])

    content = save_topic_content(api, package["id"], ids["topic_ids"][0], introduction="Mine")

    assert content["introduction"] == "Mine"
    assert content["origin"] == "manual"
    assert content["manually_edited"] is True
    assert content["status"] == "edited"
    assert content["version"] == 1

    second = save_topic_content(api, package["id"], ids["topic_ids"][0], summary="Revised")
    assert second["version"] == 2

    detail = api.get(f"/api/v1/content/packages/{package['id']}").json()
    topic = detail["days"][0]["sessions"][0]["topics"][0]
    assert topic["has_content"] is True
    assert topic["manually_edited"] is True


def test_topic_content_requires_a_plan_topic(api: TestClient) -> None:
    ids = build_plan(api)
    package = create_package(api, ids["plan_id"])

    response = api.put(
        f"/api/v1/content/packages/{package['id']}/topics/{'0' * 32}",
        json={"title": "Ghost"},
    )
    assert response.status_code == 404


def test_sections_can_be_added_edited_reordered_and_deleted(api: TestClient) -> None:
    ids = build_plan(api)
    package = create_package(api, ids["plan_id"])
    content = save_topic_content(api, package["id"], ids["topic_ids"][0])

    first = api.post(
        f"/api/v1/content/topics/{content['id']}/sections",
        json={"heading": "Worked example", "body": "Step one"},
    )
    assert first.status_code == 201, first.text
    second = api.post(
        f"/api/v1/content/topics/{content['id']}/sections",
        json={"heading": "Checklist", "body": "Step two"},
    )
    assert second.status_code == 201

    edited = api.put(
        f"/api/v1/content/sections/{first.json()['id']}",
        json={"body": "Step one, revised"},
    )
    assert edited.json()["body"] == "Step one, revised"
    assert edited.json()["manually_edited"] is True

    reorder = api.post(
        f"/api/v1/content/topics/{content['id']}/sections/reorder",
        json=[second.json()["id"], first.json()["id"]],
    )
    assert reorder.status_code == 204
    stored = api.get(f"/api/v1/content/packages/{package['id']}/topics/{ids['topic_ids'][0]}")
    assert [section["heading"] for section in stored.json()["sections"]] == [
        "Checklist",
        "Worked example",
    ]

    assert api.delete(f"/api/v1/content/sections/{first.json()['id']}").status_code == 204
    stored = api.get(f"/api/v1/content/packages/{package['id']}/topics/{ids['topic_ids'][0]}")
    assert len(stored.json()["sections"]) == 1


# ------------------------------------------------------------------ objectives
def test_objectives_can_be_added_compared_and_approved(api: TestClient) -> None:
    ids = build_plan(api)
    package = create_package(api, ids["plan_id"])
    topic_id = ids["topic_ids"][0]

    created = api.post(
        f"/api/v1/content/packages/{package['id']}/objectives",
        json={
            "topic_id": topic_id,
            "description": "Apply a specified inspection method",
            "measurable_action": "Apply",
            "bloom_level": "apply",
            "assessment_method": "Practical check",
        },
    )
    assert created.status_code == 201, created.text
    objective = created.json()
    assert objective["status"] == "proposed"

    comparison = api.get(
        f"/api/v1/content/packages/{package['id']}/objectives/comparison?topic_id={topic_id}"
    )
    assert comparison.status_code == 200
    body = comparison.json()
    assert len(body["existing"]) == 1
    assert len(body["proposed"]) == 1
    assert body["existing"][0]["description"].startswith("Explain")

    approved = api.put(f"/api/v1/content/objectives/{objective['id']}", json={"status": "approved"})
    assert approved.json()["status"] == "approved"

    assert api.delete(f"/api/v1/content/objectives/{objective['id']}").status_code == 204


def test_vague_objective_is_flagged_by_quality(api: TestClient) -> None:
    ids = build_plan(api)
    package = create_package(api, ids["plan_id"])
    save_topic_content(api, package["id"], ids["topic_ids"][0])
    api.post(
        f"/api/v1/content/packages/{package['id']}/objectives",
        json={"topic_id": ids["topic_ids"][0], "description": "Understand the topic"},
    )

    report = api.post(f"/api/v1/content/packages/{package['id']}/validate").json()

    codes = {finding["code"] for finding in report["findings"]}
    assert "objective_not_measurable" in codes


# -------------------------------------------------------------------- examples
def test_examples_keep_their_classification(api: TestClient) -> None:
    ids = build_plan(api)
    package = create_package(api, ids["plan_id"])

    hypothetical = api.post(
        f"/api/v1/content/packages/{package['id']}/examples",
        json={
            "topic_id": ids["topic_ids"][0],
            "title": "Firewall rule review",
            "classification": "hypothetical",
            "scenario": "A small office network",
            "tasks": ["List the rules", "Spot the gap"],
            "expected_answer": "Rule 4 is too broad",
        },
    )
    assert hypothetical.status_code == 201, hypothetical.text
    assert hypothetical.json()["classification"] == "hypothetical"

    sourced = api.post(
        f"/api/v1/content/packages/{package['id']}/examples",
        json={
            "topic_id": ids["topic_ids"][0],
            "title": "Documented incident",
            "classification": "source_supported",
            "description": "Based on a published incident report.",
        },
    )
    assert sourced.json()["classification"] == "source_supported"

    invalid = api.post(
        f"/api/v1/content/packages/{package['id']}/examples",
        json={"topic_id": "0" * 32, "title": "Orphan"},
    )
    assert invalid.status_code == 404

    listed = api.get(f"/api/v1/content/packages/{package['id']}/examples").json()
    assert len(listed) == 2


# ------------------------------------------------------------------ activities
def test_activity_crud_and_time_check(api: TestClient) -> None:
    ids = build_plan(api)
    package = create_package(api, ids["plan_id"])
    session_id = ids["session_ids"][0]

    created = api.post(
        f"/api/v1/content/packages/{package['id']}/activities",
        json={
            "session_id": session_id,
            "kind": "group_activity",
            "title": "Threat modelling workshop",
            "format": "group",
            "group_size": "4 trainees",
            "duration_minutes": 120,
            "materials": ["Flip chart"],
            "objective_ids": [ids["topic_ids"][0]],
        },
    )
    assert created.status_code == 201, created.text
    activity = created.json()

    check = api.get(
        f"/api/v1/content/packages/{package['id']}/sessions/{session_id}/time-check"
    ).json()
    assert check["session_minutes"] == 90
    assert check["activity_minutes"] == 120
    assert check["overallocated"] is True
    assert check["overallocated_minutes"] == 30

    updated = api.put(f"/api/v1/content/activities/{activity['id']}", json={"duration_minutes": 60})
    assert updated.status_code == 200
    check = api.get(
        f"/api/v1/content/packages/{package['id']}/sessions/{session_id}/time-check"
    ).json()
    assert check["overallocated"] is False

    assert api.delete(f"/api/v1/content/activities/{activity['id']}").status_code == 204


def test_group_activity_requires_a_group_size(api: TestClient) -> None:
    ids = build_plan(api)
    package = create_package(api, ids["plan_id"])

    response = api.post(
        f"/api/v1/content/packages/{package['id']}/activities",
        json={
            "session_id": ids["session_ids"][0],
            "title": "Group task",
            "format": "group",
            "duration_minutes": 10,
        },
    )
    assert response.status_code == 422


# ---------------------------------------------------------------- assessments
def test_multiple_choice_needs_exactly_one_correct_option(api: TestClient) -> None:
    ids = build_plan(api)
    package = create_package(api, ids["plan_id"])
    url = f"/api/v1/content/packages/{package['id']}/questions"

    two_correct = api.post(
        url,
        json={
            "session_id": ids["session_ids"][0],
            "kind": "multiple_choice",
            "text": "Which layer routes packets?",
            "options": [
                {"text": "Layer 2", "is_correct": True},
                {"text": "Layer 3", "is_correct": True},
            ],
        },
    )
    assert two_correct.status_code == 422

    one_correct = api.post(
        url,
        json={
            "session_id": ids["session_ids"][0],
            "kind": "multiple_choice",
            "text": "Which layer routes packets?",
            "options": [
                {"text": "Layer 2", "is_correct": False},
                {"text": "Layer 3", "is_correct": True},
            ],
            "learner_visible": True,
        },
    )
    assert one_correct.status_code == 201, one_correct.text
    assert sum(1 for option in one_correct.json()["options"] if option["is_correct"]) == 1


def test_true_false_needs_exactly_two_options(api: TestClient) -> None:
    ids = build_plan(api)
    package = create_package(api, ids["plan_id"])
    url = f"/api/v1/content/packages/{package['id']}/questions"

    bad = api.post(
        url,
        json={
            "kind": "true_false",
            "text": "TLS encrypts traffic.",
            "options": [{"text": "True", "is_correct": True}],
        },
    )
    assert bad.status_code == 422

    good = api.post(
        url,
        json={
            "kind": "true_false",
            "text": "TLS encrypts traffic.",
            "options": [
                {"text": "True", "is_correct": True},
                {"text": "False", "is_correct": False},
            ],
        },
    )
    assert good.status_code == 201


def test_updating_a_question_replaces_its_options(api: TestClient) -> None:
    ids = build_plan(api)
    package = create_package(api, ids["plan_id"])
    question = api.post(
        f"/api/v1/content/packages/{package['id']}/questions",
        json={
            "kind": "multiple_choice",
            "text": "Pick one",
            "options": [
                {"text": "A", "is_correct": True},
                {"text": "B", "is_correct": False},
            ],
        },
    ).json()

    updated = api.put(
        f"/api/v1/content/questions/{question['id']}",
        json={
            "text": "Pick one, revised",
            "options": [
                {"text": "A", "is_correct": False},
                {"text": "B", "is_correct": False},
                {"text": "C", "is_correct": True},
            ],
        },
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["text"] == "Pick one, revised"
    assert [option["text"] for option in updated.json()["options"]] == ["A", "B", "C"]
    assert updated.json()["options"][2]["is_correct"] is True


def test_learner_export_removes_answer_keys(api: TestClient) -> None:
    ids = build_plan(api)
    package = create_package(api, ids["plan_id"])
    session_id = ids["session_ids"][0]
    api.post(
        f"/api/v1/content/packages/{package['id']}/questions",
        json={
            "session_id": session_id,
            "kind": "multiple_choice",
            "text": "Which layer routes packets?",
            "correct_answer": "Layer 3",
            "explanation": "Layer 3 is the network layer.",
            "options": [
                {"text": "Layer 2", "is_correct": False},
                {"text": "Layer 3", "is_correct": True},
            ],
            "learner_visible": True,
        },
    )
    api.post(
        f"/api/v1/content/packages/{package['id']}/questions",
        json={
            "session_id": session_id,
            "kind": "short_answer",
            "text": "Trainer-only probe",
            "correct_answer": "secret",
            "learner_visible": False,
        },
    )
    api.put(
        f"/api/v1/content/packages/{package['id']}/sessions/{session_id}/learner-material",
        json={"notes": "Learner notes"},
    )

    export = api.get(
        f"/api/v1/content/packages/{package['id']}/sessions/{session_id}/learner-export"
    )
    assert export.status_code == 200, export.text
    body = export.json()
    assert body["excluded_question_count"] == 1
    assert len(body["questions"]) == 1
    question = body["questions"][0]
    assert question["correct_answer"] == ""
    assert question["explanation"] == ""
    assert all(option["is_correct"] is False for option in question["options"])
    assert body["material"]["include_answers"] is False


def test_learner_export_refuses_trainer_only_material(api: TestClient) -> None:
    ids = build_plan(api)
    package = create_package(api, ids["plan_id"])
    session_id = ids["session_ids"][0]
    api.put(
        f"/api/v1/content/packages/{package['id']}/sessions/{session_id}/learner-material",
        json={"notes": "Trainer notes", "visibility": "trainer"},
    )

    response = api.get(
        f"/api/v1/content/packages/{package['id']}/sessions/{session_id}/learner-export"
    )
    assert response.status_code == 409


# ---------------------------------------------------------------- trainer guide
def test_trainer_guide_roundtrip_and_time_fit(api: TestClient) -> None:
    ids = build_plan(api)
    package = create_package(api, ids["plan_id"])
    session_id = ids["session_ids"][0]

    saved = api.put(
        f"/api/v1/content/packages/{package['id']}/sessions/{session_id}/trainer-guide",
        json={
            "preparation": "Print the lab sheet.",
            "opening": "Welcome the group.",
            "sequence": [
                {"minutes": 20, "activity": "Warm up"},
                {"minutes": 40, "activity": "Demonstration"},
            ],
            "closing": "Summarise the key points.",
        },
    )
    assert saved.status_code == 200, saved.text
    guide = saved.json()
    assert guide["planned_minutes"] == 90
    assert guide["sequence_minutes"] == 60
    assert guide["fits_session"] is True
    assert guide["manually_edited"] is True

    fetched = api.get(
        f"/api/v1/content/packages/{package['id']}/sessions/{session_id}/trainer-guide"
    )
    assert fetched.json()["preparation"] == "Print the lab sheet."

    overrun = api.put(
        f"/api/v1/content/packages/{package['id']}/sessions/{session_id}/trainer-guide",
        json={"sequence": [{"minutes": 200, "activity": "Too long"}]},
    )
    assert overrun.json()["fits_session"] is False
    report = api.post(f"/api/v1/content/packages/{package['id']}/validate").json()
    assert "guide_time_overrun" in {finding["code"] for finding in report["findings"]}


# ----------------------------------------------------------------- references
def test_references_crud_and_unverified_count(api: TestClient) -> None:
    ids = build_plan(api)
    package = create_package(api, ids["plan_id"])

    created = api.post(
        f"/api/v1/content/packages/{package['id']}/references",
        json={
            "title": "RFC 1122",
            "author": "IETF",
            "url": "https://www.rfc-editor.org/rfc/rfc1122",
            "source_type": "standard",
            "verification_status": "verified",
            "topic_id": ids["topic_ids"][0],
        },
    )
    assert created.status_code == 201, created.text
    reference = created.json()

    api.post(
        f"/api/v1/content/packages/{package['id']}/references",
        json={"title": "Model suggestion", "verification_status": "ai_generated"},
    )
    listing = api.get(f"/api/v1/content/packages/{package['id']}/references").json()
    assert listing["total"] == 2
    assert listing["unverified_count"] == 1

    edited = api.put(
        f"/api/v1/content/references/{reference['id']}",
        json={"verification_status": "user_provided", "notes": "Checked by the owner"},
    )
    assert edited.json()["verification_status"] == "user_provided"
    assert api.delete(f"/api/v1/content/references/{reference['id']}").status_code == 204


# -------------------------------------------------------------------- quality
def test_quality_report_has_levels_and_passed_checks(api: TestClient) -> None:
    ids = build_plan(api)
    package = create_package(api, ids["plan_id"])
    save_topic_content(api, package["id"], ids["topic_ids"][0])

    report = api.post(f"/api/v1/content/packages/{package['id']}/validate").json()

    levels = {finding["level"] for finding in report["findings"]}
    assert {"warning", "suggestion", "passed"} <= levels
    assert report["error_count"] == 0
    assert report["blocking"] is False
    for finding in report["findings"]:
        assert finding["code"]
        assert finding["message"]
        assert "reason" in finding and "suggestion" in finding


def test_approval_is_blocked_until_errors_are_resolved(api: TestClient) -> None:
    ids = build_plan(api)
    package = create_package(api, ids["plan_id"])
    save_topic_content(
        api, package["id"], ids["topic_ids"][0], detailed_explanation="", introduction=""
    )

    blocked = api.post(
        f"/api/v1/content/packages/{package['id']}/approve", json={"decision": "approved"}
    )
    assert blocked.status_code == 409
    details = blocked.json()["error"]["details"]
    assert details["error_count"] >= 1
    assert details["findings"][0]["level"] == "error"

    resolved = api.post(
        f"/api/v1/content/packages/{package['id']}/approve",
        json={"decision": "approved", "resolve_errors": True, "notes": "Owner override"},
    )
    assert resolved.status_code == 200, resolved.text
    assert resolved.json()["decision"] == "approved"

    detail = api.get(f"/api/v1/content/packages/{package['id']}").json()
    assert detail["status"] == "approved"
    assert detail["approval_status"] == "approved"
    approvals = api.get(f"/api/v1/content/packages/{package['id']}/approvals").json()
    assert approvals[0]["notes"] == "Owner override"


# ------------------------------------------------------------------- versions
def test_versions_compare_and_restore(api: TestClient) -> None:
    ids = build_plan(api)
    package = create_package(api, ids["plan_id"])
    topic_id = ids["topic_ids"][0]

    save_topic_content(api, package["id"], topic_id, introduction="Version A")
    save_topic_content(api, package["id"], topic_id, introduction="Version B")

    versions = api.get(f"/api/v1/content/packages/{package['id']}/versions").json()
    assert versions["total"] >= 3
    latest = versions["items"][0]
    assert latest["version"] == versions["items"][0]["version"]

    compare = api.get(
        f"/api/v1/content/packages/{package['id']}/versions/compare"
        f"?from_version={versions['items'][-1]['version']}&to_version={latest['version']}"
    )
    assert compare.status_code == 200
    assert isinstance(compare.json()["changed"], list)

    restored = api.post(
        f"/api/v1/content/packages/{package['id']}/versions/{latest['version']}/restore"
    )
    assert restored.status_code == 200, restored.text
    content = api.get(f"/api/v1/content/packages/{package['id']}/topics/{topic_id}").json()
    assert content["introduction"] == "Version A"

    after = api.get(f"/api/v1/content/packages/{package['id']}/versions").json()
    assert after["items"][0]["scope"] == "restore"


# ------------------------------------------------------------------- comments
def test_review_comments_roundtrip(api: TestClient) -> None:
    ids = build_plan(api)
    package = create_package(api, ids["plan_id"])

    created = api.post(
        f"/api/v1/content/packages/{package['id']}/comments",
        json={"body": "Please expand the example.", "target_type": "topic"},
    )
    assert created.status_code == 201, created.text
    comment = created.json()
    assert comment["resolved"] is False

    resolved = api.post(f"/api/v1/content/comments/{comment['id']}/resolve")
    assert resolved.json()["resolved"] is True

    listed = api.get(f"/api/v1/content/packages/{package['id']}/comments").json()
    assert listed[0]["body"] == "Please expand the example."


# ------------------------------------------------------------ plan integration
def test_content_endpoints_require_a_plan_topic(api: TestClient) -> None:
    project_id = new_project(api)
    plan = new_plan(api, project_id)
    day = add_day(api, plan["id"])["days"][0]
    session = add_session(api, day["id"])["days"][0]["sessions"][0]
    detail = add_topic(api, session["id"], title="Real topic")
    topic = find_topic(detail, "Real topic")
    add_objective(api, topic["id"])
    api.post(f"/api/v1/plans/{plan['id']}/approve")

    package = create_package(api, plan["id"])
    response = api.put(
        f"/api/v1/content/packages/{package['id']}/topics/{'f' * 32}",
        json={"title": "Ghost topic"},
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"
