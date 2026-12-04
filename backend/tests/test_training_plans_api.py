"""End-to-end tests for the training planner API and its integrity rules."""

from __future__ import annotations

from fastapi.testclient import TestClient

PLAN = {
    "title": "Network Security",
    "main_subject": "Network security",
    "target_audience": "IT operations staff",
    "total_training_days": 1,
    "daily_training_hours": 8,
}


def new_project(api: TestClient, name: str = "Demo") -> str:
    response = api.post("/api/v1/projects", json={"name": name, "training_days": 1})
    assert response.status_code == 201
    return response.json()["id"]


def new_plan(api: TestClient, project_id: str, **overrides) -> dict:
    response = api.post(f"/api/v1/projects/{project_id}/plans", json={**PLAN, **overrides})
    assert response.status_code == 201, response.text
    return response.json()


def add_day(api: TestClient, plan_id: str, **overrides) -> dict:
    payload = {"day_number": 1, "start_time": "09:00", "end_time": "17:00", **overrides}
    response = api.post(f"/api/v1/plans/{plan_id}/days", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def add_session(api: TestClient, day_id: str, **overrides) -> dict:
    payload = {"title": "Session", "start_time": "09:00", "end_time": "10:00", **overrides}
    response = api.post(f"/api/v1/days/{day_id}/sessions", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def add_topic(api: TestClient, session_id: str, **overrides) -> dict:
    payload = {"title": "Topic", "description": "Description", **overrides}
    response = api.post(f"/api/v1/sessions/{session_id}/topics", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def first_day(detail: dict) -> dict:
    return detail["days"][0]


def first_session(detail: dict) -> dict:
    return detail["days"][0]["sessions"][0]


def first_topic(detail: dict) -> dict:
    return detail["days"][0]["sessions"][0]["topics"][0]


def test_create_plan_is_scoped_to_its_project(api: TestClient):
    project_id = new_project(api)
    detail = new_plan(api, project_id)

    assert detail["project_id"] == project_id
    assert detail["status"] == "draft"
    assert detail["revision"] == 1
    assert detail["days"] == []
    assert detail["validation"]["level"] == "error"

    listing = api.get(f"/api/v1/projects/{project_id}/plans").json()
    assert listing["total"] == 1
    assert listing["items"][0]["id"] == detail["id"]
    assert listing["items"][0]["day_count"] == 0


def test_plan_requires_an_existing_project(api: TestClient):
    response = api.post("/api/v1/projects/" + "0" * 32 + "/plans", json=PLAN)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_update_plan_is_partial_and_bumps_the_revision(api: TestClient):
    detail = new_plan(api, new_project(api))
    response = api.put(
        f"/api/v1/plans/{detail['id']}",
        json={"title": "Renamed", "expected_revision": detail["revision"]},
    )
    assert response.status_code == 200
    updated = response.json()
    assert updated["title"] == "Renamed"
    assert updated["main_subject"] == PLAN["main_subject"]
    assert updated["revision"] == detail["revision"] + 1


def test_stale_revision_is_rejected(api: TestClient):
    detail = new_plan(api, new_project(api))
    response = api.put(
        f"/api/v1/plans/{detail['id']}",
        json={"title": "Stale", "expected_revision": detail["revision"] + 5},
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "conflict"


def test_duplicate_plan_copies_the_whole_tree(api: TestClient):
    detail = new_plan(api, new_project(api))
    with_day = add_day(api, detail["id"])
    day_id = first_day(with_day)["id"]
    with_session = add_session(api, day_id)
    session_id = first_session(with_session)["id"]
    with_topic = add_topic(api, session_id)
    topic_id = first_topic(with_topic)["id"]
    api.post(
        f"/api/v1/topics/{topic_id}/objectives",
        json={"description": "Explain it", "bloom_level": "apply"},
    )

    response = api.post(f"/api/v1/plans/{detail['id']}/duplicate")
    assert response.status_code == 201
    copy = response.json()
    assert copy["id"] != detail["id"]
    assert copy["title"].endswith("(copy)")
    assert copy["status"] == "draft"
    assert first_topic(copy)["title"] == "Topic"
    assert first_topic(copy)["objectives"][0]["description"] == "Explain it"
    assert first_topic(copy)["id"] != topic_id


def test_archive_hides_the_plan_and_restore_brings_it_back(api: TestClient):
    project_id = new_project(api)
    detail = new_plan(api, project_id)

    archived = api.post(f"/api/v1/plans/{detail['id']}/archive").json()
    assert archived["archived_at"] is not None
    assert api.get(f"/api/v1/projects/{project_id}/plans").json()["total"] == 0
    assert (
        api.get(f"/api/v1/projects/{project_id}/plans?include_archived=true").json()["total"] == 1
    )

    restored = api.post(f"/api/v1/plans/{detail['id']}/restore").json()
    assert restored["archived_at"] is None
    assert api.get(f"/api/v1/projects/{project_id}/plans").json()["total"] == 1


def test_deleting_a_plan_removes_its_children(api: TestClient):
    detail = new_plan(api, new_project(api))
    day_id = first_day(add_day(api, detail["id"]))["id"]
    session_id = first_session(add_session(api, day_id))["id"]
    add_topic(api, session_id)

    assert api.delete(f"/api/v1/plans/{detail['id']}").status_code == 204
    assert api.get(f"/api/v1/plans/{detail['id']}").status_code == 404


def test_deleting_a_project_cascades_to_plans(api: TestClient):
    project_id = new_project(api)
    detail = new_plan(api, project_id)
    assert api.delete(f"/api/v1/projects/{project_id}").status_code == 204
    assert api.get(f"/api/v1/plans/{detail['id']}").status_code == 404


def test_days_are_renumbered_when_added_and_reordered(api: TestClient):
    detail = new_plan(api, new_project(api))
    add_day(api, detail["id"])
    add_day(api, detail["id"], day_number=2)
    third = add_day(api, detail["id"], day_number=3)
    ids = [day["id"] for day in third["days"]]
    assert [day["day_number"] for day in third["days"]] == [1, 2, 3]

    reordered = api.post(
        f"/api/v1/plans/{detail['id']}/days/reorder",
        json={"ids": [ids[2], ids[0], ids[1]]},
    )
    assert reordered.status_code == 200
    assert [day["id"] for day in reordered.json()["days"]] == [ids[2], ids[0], ids[1]]
    assert [day["day_number"] for day in reordered.json()["days"]] == [1, 2, 3]


def test_reorder_requires_the_complete_sibling_list(api: TestClient):
    detail = new_plan(api, new_project(api))
    add_day(api, detail["id"])
    second = add_day(api, detail["id"], day_number=2)
    ids = [day["id"] for day in second["days"]]

    response = api.post(f"/api/v1/plans/{detail['id']}/days/reorder", json={"ids": [ids[0]]})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_failed"


def test_deleting_a_day_with_sessions_requires_confirmation(api: TestClient):
    detail = new_plan(api, new_project(api))
    day_id = first_day(add_day(api, detail["id"]))["id"]
    add_session(api, day_id)

    blocked = api.delete(f"/api/v1/days/{day_id}")
    assert blocked.status_code == 409
    assert blocked.json()["error"]["details"]["session_count"] == 1

    forced = api.delete(f"/api/v1/days/{day_id}?confirm=true")
    assert forced.status_code == 200
    assert forced.json()["days"] == []


def test_duplicate_day_copies_sessions_and_topics(api: TestClient):
    detail = new_plan(api, new_project(api))
    day_id = first_day(add_day(api, detail["id"]))["id"]
    session_id = first_session(add_session(api, day_id))["id"]
    add_topic(api, session_id)

    response = api.post(f"/api/v1/days/{day_id}/duplicate")
    assert response.status_code == 201
    duplicated = response.json()
    assert len(duplicated["days"]) == 2
    assert len(duplicated["days"][1]["sessions"]) == 1
    assert duplicated["days"][1]["sessions"][0]["topics"][0]["title"] == "Topic"
    assert [day["day_number"] for day in duplicated["days"]] == [1, 2]


def test_day_update_rejects_an_inverted_window(api: TestClient):
    detail = new_plan(api, new_project(api))
    day_id = first_day(add_day(api, detail["id"]))["id"]

    response = api.put(f"/api/v1/days/{day_id}", json={"end_time": "08:00"})
    assert response.status_code == 422


def test_sessions_cannot_overlap(api: TestClient):
    detail = new_plan(api, new_project(api))
    day_id = first_day(add_day(api, detail["id"]))["id"]
    add_session(api, day_id, start_time="09:00", end_time="11:00")

    response = api.post(
        f"/api/v1/days/{day_id}/sessions",
        json={"title": "Clash", "start_time": "10:30", "end_time": "12:00"},
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "conflict"
    assert response.json()["error"]["details"]["conflicting_start"] == "09:00"


def test_sessions_must_fit_inside_working_hours(api: TestClient):
    detail = new_plan(api, new_project(api))
    day_id = first_day(add_day(api, detail["id"]))["id"]

    response = api.post(
        f"/api/v1/days/{day_id}/sessions",
        json={"title": "Late", "start_time": "17:00", "end_time": "18:00"},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_failed"


def test_session_update_rejects_an_inverted_range(api: TestClient):
    detail = new_plan(api, new_project(api))
    day_id = first_day(add_day(api, detail["id"]))["id"]
    session_id = first_session(add_session(api, day_id))["id"]

    response = api.put(
        f"/api/v1/sessions/{session_id}",
        json={"start_time": "11:00", "end_time": "10:00"},
    )
    assert response.status_code == 422


def test_session_reorder_and_move_between_days(api: TestClient):
    detail = new_plan(api, new_project(api))
    first = add_day(api, detail["id"])
    day_one = first_day(first)["id"]
    second = add_day(api, detail["id"], day_number=2)
    day_two = [day["id"] for day in second["days"]][1]

    add_session(api, day_one, title="A", start_time="09:00", end_time="10:00")
    two = add_session(api, day_one, title="B", start_time="10:00", end_time="11:00")
    sessions = two["days"][0]["sessions"]
    assert [s["title"] for s in sessions] == ["A", "B"]

    reordered = api.post(
        f"/api/v1/days/{day_one}/sessions/reorder",
        json={"ids": [sessions[1]["id"], sessions[0]["id"]]},
    )
    assert [s["title"] for s in reordered.json()["days"][0]["sessions"]] == ["B", "A"]

    moved = api.post(
        f"/api/v1/sessions/{sessions[0]['id']}/move",
        json={"day_id": day_two, "position": 0},
    )
    assert moved.status_code == 200
    payload = moved.json()
    assert [s["title"] for s in payload["days"][0]["sessions"]] == ["B"]
    assert [s["title"] for s in payload["days"][1]["sessions"]] == ["A"]


def test_session_delete_requires_confirmation_when_topics_exist(api: TestClient):
    detail = new_plan(api, new_project(api))
    day_id = first_day(add_day(api, detail["id"]))["id"]
    session_id = first_session(add_session(api, day_id))["id"]
    add_topic(api, session_id)

    blocked = api.delete(f"/api/v1/sessions/{session_id}")
    assert blocked.status_code == 409
    assert blocked.json()["error"]["details"]["topic_count"] == 1

    forced = api.delete(f"/api/v1/sessions/{session_id}?confirm=true")
    assert forced.status_code == 200
    assert forced.json()["days"][0]["sessions"] == []


def test_topics_support_unlimited_hierarchy(api: TestClient):
    detail = new_plan(api, new_project(api))
    day_id = first_day(add_day(api, detail["id"]))["id"]
    session_id = first_session(add_session(api, day_id))["id"]

    parent_id = first_topic(add_topic(api, session_id, title="Root"))["id"]
    child = add_topic(api, session_id, title="Child", parent_id=parent_id)
    child_id = child["days"][0]["sessions"][0]["topics"][0]["children"][0]["id"]
    grandchild = add_topic(api, session_id, title="Grandchild", parent_id=child_id)

    tree = grandchild["days"][0]["sessions"][0]["topics"]
    assert tree[0]["title"] == "Root"
    assert tree[0]["children"][0]["title"] == "Child"
    assert tree[0]["children"][0]["children"][0]["title"] == "Grandchild"
    assert (
        grandchild["days"][0]["sessions"][0]["topics"][0]["children"][0]["children"][0]["position"]
        == 0
    )


def test_a_topic_cannot_become_its_own_descendant(api: TestClient):
    detail = new_plan(api, new_project(api))
    day_id = first_day(add_day(api, detail["id"]))["id"]
    session_id = first_session(add_session(api, day_id))["id"]
    parent_id = first_topic(add_topic(api, session_id, title="Root"))["id"]
    child = add_topic(api, session_id, title="Child", parent_id=parent_id)
    child_id = child["days"][0]["sessions"][0]["topics"][0]["children"][0]["id"]

    response = api.put(f"/api/v1/topics/{parent_id}", json={"parent_id": child_id})
    assert response.status_code == 422
    assert "subtree" in response.json()["error"]["message"]


def test_topic_reorder_and_move_between_sessions(api: TestClient):
    detail = new_plan(api, new_project(api))
    day_id = first_day(add_day(api, detail["id"]))["id"]
    first_session_id = first_session(
        add_session(api, day_id, start_time="09:00", end_time="10:00")
    )["id"]
    second = add_session(api, day_id, title="Second", start_time="10:00", end_time="11:00")
    second_session_id = second["days"][0]["sessions"][1]["id"]

    add_topic(api, first_session_id, title="Alpha")
    with_beta = add_topic(api, first_session_id, title="Beta")
    topics = with_beta["days"][0]["sessions"][0]["topics"]
    assert [t["title"] for t in topics] == ["Alpha", "Beta"]

    reordered = api.post(
        f"/api/v1/sessions/{first_session_id}/topics/reorder",
        json={"ids": [topics[1]["id"], topics[0]["id"]]},
    )
    assert [t["title"] for t in reordered.json()["days"][0]["sessions"][0]["topics"]] == [
        "Beta",
        "Alpha",
    ]

    moved = api.post(
        f"/api/v1/topics/{topics[0]['id']}/move",
        json={"session_id": second_session_id, "parent_id": None, "position": 0},
    )
    assert moved.status_code == 200
    payload = moved.json()
    assert payload["days"][0]["sessions"][0]["topics"] == [
        t for t in payload["days"][0]["sessions"][0]["topics"] if t["title"] == "Beta"
    ]
    assert payload["days"][0]["sessions"][1]["topics"][0]["title"] == "Alpha"


def test_duplicate_topic_copies_the_subtree_and_objectives(api: TestClient):
    detail = new_plan(api, new_project(api))
    day_id = first_day(add_day(api, detail["id"]))["id"]
    session_id = first_session(add_session(api, day_id))["id"]
    parent_id = first_topic(add_topic(api, session_id, title="Root"))["id"]
    add_topic(api, session_id, title="Child", parent_id=parent_id)
    api.post(
        f"/api/v1/topics/{parent_id}/objectives",
        json={"description": "Root objective", "bloom_level": "analyze"},
    )

    response = api.post(f"/api/v1/topics/{parent_id}/duplicate")
    assert response.status_code == 201
    topics = response.json()["days"][0]["sessions"][0]["topics"]
    assert [t["title"] for t in topics] == ["Root", "Root"]
    assert topics[1]["id"] != parent_id
    assert topics[1]["children"][0]["title"] == "Child"
    assert topics[1]["objectives"][0]["description"] == "Root objective"


def test_topic_delete_requires_confirmation_for_children(api: TestClient):
    detail = new_plan(api, new_project(api))
    day_id = first_day(add_day(api, detail["id"]))["id"]
    session_id = first_session(add_session(api, day_id))["id"]
    parent_id = first_topic(add_topic(api, session_id, title="Root"))["id"]
    add_topic(api, session_id, title="Child", parent_id=parent_id)

    blocked = api.delete(f"/api/v1/topics/{parent_id}")
    assert blocked.status_code == 409
    assert blocked.json()["error"]["details"]["child_topic_count"] == 1

    forced = api.delete(f"/api/v1/topics/{parent_id}?confirm=true")
    assert forced.status_code == 200
    assert forced.json()["days"][0]["sessions"][0]["topics"] == []


def test_learning_objectives_crud_and_bloom_validation(api: TestClient):
    detail = new_plan(api, new_project(api))
    day_id = first_day(add_day(api, detail["id"]))["id"]
    session_id = first_session(add_session(api, day_id))["id"]
    topic_id = first_topic(add_topic(api, session_id))["id"]

    created = api.post(
        f"/api/v1/topics/{topic_id}/objectives",
        json={
            "description": "Configure a firewall rule",
            "measurable_outcome": "Creates a working rule",
            "bloom_level": "apply",
            "assessment_method": "lab",
            "priority": "high",
        },
    )
    assert created.status_code == 201
    objective = created.json()["days"][0]["sessions"][0]["topics"][0]["objectives"][0]
    assert objective["bloom_level"] == "apply"

    updated = api.put(
        f"/api/v1/objectives/{objective['id']}",
        json={"bloom_level": "evaluate", "position": 0},
    )
    assert (
        updated.json()["days"][0]["sessions"][0]["topics"][0]["objectives"][0]["bloom_level"]
        == "evaluate"
    )

    invalid = api.post(
        f"/api/v1/topics/{topic_id}/objectives",
        json={"description": "Bad level", "bloom_level": "remembering"},
    )
    assert invalid.status_code == 422

    deleted = api.delete(f"/api/v1/objectives/{objective['id']}")
    assert deleted.status_code == 200
    assert deleted.json()["days"][0]["sessions"][0]["topics"][0]["objectives"] == []


def test_session_activities_crud(api: TestClient):
    detail = new_plan(api, new_project(api))
    day_id = first_day(add_day(api, detail["id"]))["id"]
    session_id = first_session(add_session(api, day_id))["id"]

    created = api.post(
        f"/api/v1/sessions/{session_id}/activities",
        json={"title": "Packet capture lab", "kind": "practical", "duration_minutes": 30},
    )
    assert created.status_code == 201
    activity = created.json()["days"][0]["sessions"][0]["activities"][0]
    assert activity["kind"] == "practical"

    updated = api.put(f"/api/v1/activities/{activity['id']}", json={"duration_minutes": 45})
    assert updated.json()["days"][0]["sessions"][0]["activities"][0]["duration_minutes"] == 45

    removed = api.delete(f"/api/v1/activities/{activity['id']}")
    assert removed.json()["days"][0]["sessions"][0]["activities"] == []


def test_time_allocation_endpoint_separates_breaks(api: TestClient):
    detail = new_plan(api, new_project(api))
    day_id = first_day(add_day(api, detail["id"]))["id"]
    add_session(api, day_id, title="Lecture", start_time="09:00", end_time="10:30")
    add_session(
        api, day_id, title="Break", start_time="10:30", end_time="10:45", session_type="break"
    )
    add_session(
        api, day_id, title="Lab", start_time="10:45", end_time="12:00", session_type="workshop"
    )

    allocation = api.get(f"/api/v1/plans/{detail['id']}/time-allocation").json()
    assert allocation["instructional_minutes"] == 90 + 75
    assert allocation["break_minutes"] == 15
    assert allocation["total_working_minutes"] == 480
    assert allocation["unallocated_minutes"] == 480 - 180
    assert allocation["utilization_percent"] == 34.4
    assert allocation["days"][0]["break_minutes"] == 15


def test_validation_endpoint_reports_warnings_and_targets(api: TestClient):
    detail = new_plan(api, new_project(api))
    day_id = first_day(add_day(api, detail["id"]))["id"]
    session_id = first_session(add_session(api, day_id))["id"]
    add_topic(api, session_id, title="No objectives", description="")

    report = api.get(f"/api/v1/plans/{detail['id']}/validation").json()
    assert report["level"] == "warning"
    codes = {issue["code"] for issue in report["issues"]}
    assert {"missing_objective", "topic_missing_description"} <= codes
    assert all(issue["target_id"] for issue in report["issues"] if issue["target_type"] == "topic")


def test_incomplete_plans_can_be_saved_as_drafts(api: TestClient):
    detail = new_plan(api, new_project(api))
    assert detail["validation"]["level"] == "error"
    saved = api.put(
        f"/api/v1/plans/{detail['id']}",
        json={"description": "Work in progress", "status": "draft"},
    )
    assert saved.status_code == 200
    assert saved.json()["description"] == "Work in progress"


def test_approval_is_blocked_while_errors_remain(api: TestClient):
    detail = new_plan(api, new_project(api))
    response = api.post(f"/api/v1/plans/{detail['id']}/approve")
    assert response.status_code == 409
    body = response.json()["error"]
    assert body["code"] == "conflict"
    assert body["details"]["error_count"] >= 1
    assert any(issue["code"] == "no_training_days" for issue in body["details"]["issues"])


def test_a_valid_plan_can_be_submitted_and_approved(api: TestClient):
    detail = new_plan(api, new_project(api))
    day_id = first_day(add_day(api, detail["id"], start_time="09:00", end_time="10:00"))["id"]
    session_id = first_session(add_session(api, day_id, start_time="09:00", end_time="10:00"))["id"]
    topic_id = first_topic(
        add_topic(
            api, session_id, title="Firewall rules", description="Rule syntax", estimated_minutes=60
        )
    )["id"]
    api.post(
        f"/api/v1/topics/{topic_id}/objectives",
        json={
            "description": "Write a rule that blocks telnet",
            "measurable_outcome": "Rule passes the lab check",
            "bloom_level": "apply",
            "assessment_method": "lab",
        },
    )

    submitted = api.put(f"/api/v1/plans/{detail['id']}", json={"status": "under_review"})
    assert submitted.json()["status"] == "under_review"
    assert submitted.json()["validation"]["level"] == "valid"

    approved = api.post(f"/api/v1/plans/{detail['id']}/approve")
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"


def test_every_structural_change_records_a_revision(api: TestClient):
    detail = new_plan(api, new_project(api))
    day_id = first_day(add_day(api, detail["id"]))["id"]
    session_id = first_session(add_session(api, day_id))["id"]
    add_topic(api, session_id)

    revisions = api.get(f"/api/v1/plans/{detail['id']}/revisions").json()
    summaries = [item["change_summary"] for item in revisions["items"]]
    assert revisions["total"] >= 4
    assert "Plan created" in summaries
    assert "Training day added" in summaries
    assert "Session added" in summaries
    assert "Topic added" in summaries
    assert revisions["items"][0]["revision"] > revisions["items"][-1]["revision"]


def test_arabic_content_round_trips_intact(api: TestClient):
    detail = new_plan(
        api,
        new_project(api, name="دورة الأمن السيبراني"),
        title="خطة تدريب الأمن السيبراني",
        training_language="ar",
        description="وصف الخطة",
    )
    day = add_day(
        api,
        detail["id"],
        objectives="أهداف اليوم الأول",
        summary="ملخص اليوم",
    )
    day_id = first_day(day)["id"]
    session_id = first_session(add_session(api, day_id, title="الجلسة الافتتاحية"))["id"]
    topic = add_topic(
        api, session_id, title="مقدمة في أمن الشبكات", description="شرح المفاهيم الأساسية"
    )
    topic_id = first_topic(topic)["id"]
    api.post(
        f"/api/v1/topics/{topic_id}/objectives",
        json={"description": "يشرح الطالب مفهوم جدار الحماية", "bloom_level": "understand"},
    )

    fetched = api.get(f"/api/v1/plans/{detail['id']}").json()
    assert fetched["title"] == "خطة تدريب الأمن السيبراني"
    assert fetched["training_language"] == "ar"
    assert fetched["days"][0]["objectives"] == "أهداف اليوم الأول"
    assert fetched["days"][0]["sessions"][0]["title"] == "الجلسة الافتتاحية"
    assert fetched["days"][0]["sessions"][0]["topics"][0]["title"] == "مقدمة في أمن الشبكات"
    assert (
        fetched["days"][0]["sessions"][0]["topics"][0]["objectives"][0]["description"]
        == "يشرح الطالب مفهوم جدار الحماية"
    )


def test_phase_two_migration_is_applied(app):
    versions = app.state.db.schema_versions()
    assert "0001" in versions
    assert "0002" in versions
    assert "0003" in versions


def test_deleting_a_topic_with_objectives_requires_confirmation(api: TestClient):
    detail = new_plan(api, new_project(api))
    day_id = first_day(add_day(api, detail["id"]))["id"]
    session_id = first_session(add_session(api, day_id))["id"]
    topic_id = first_topic(add_topic(api, session_id))["id"]
    api.post(f"/api/v1/topics/{topic_id}/objectives", json={"description": "Objective"})

    blocked = api.delete(f"/api/v1/topics/{topic_id}")
    assert blocked.status_code == 409
    assert blocked.json()["error"]["details"]["objective_count"] == 1


def test_sessions_cannot_move_between_plans(api: TestClient):
    project_id = new_project(api)
    first_plan = new_plan(api, project_id, title="Plan A")
    second_plan = new_plan(api, project_id, title="Plan B")
    first_day_id = first_day(add_day(api, first_plan["id"]))["id"]
    second_day_id = first_day(add_day(api, second_plan["id"]))["id"]
    session_id = first_session(add_session(api, first_day_id))["id"]

    response = api.post(
        f"/api/v1/sessions/{session_id}/move",
        json={"day_id": second_day_id, "position": 0},
    )
    assert response.status_code == 422
    assert "same plan" in response.json()["error"]["message"]
