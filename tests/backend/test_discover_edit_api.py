"""Stories: USR-05 (every write refused without the app's own Origin), D3, DIS-13 to DIS-18 and
A2 (the edit routes and their plain refusals), FND-11 (review over HTTP) and S-F6 (a refusal changes
nothing). The gateway is a fake and the loopback guard is in front of every route. Everything is
synthetic; no test here reaches the network."""

from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from discover.stores import DiscoverStore
from tests.backend.test_discover_api import FOREIGN, ORIGIN, S1_PDF, Api, fixture
from tests.backend.test_discover_service import make_reference, seed_analysis


@pytest.fixture
def api(tmp_path: Path) -> Api:
    return Api(tmp_path)


def analysed(api: Api) -> str:
    initiative_id = api.create()
    api.upload(initiative_id, fixture(S1_PDF))
    seed_analysis(
        SimpleNamespace(  # type: ignore[arg-type]
            id=initiative_id, store=DiscoverStore(api.repository), repository=api.repository
        )
    )
    return initiative_id


def post(api: Api, initiative_id: str, tail: str, body: Any, method: str = "POST") -> Any:
    return api.client.request(method, api.url(initiative_id, tail), json=body, headers=ORIGIN)


STEP_FIELDS = {
    "id",
    "label",
    "lane",
    "lane_id",
    "stage",
    "stage_id",
    "variant",
    "basis",
    "confidence",
    "confidence_source",
    "provenance_text",
    "verification",
    "review",
    "flags",
    "original_label",
    "edit_reason",
    "added_by_person",
    "added_reason",
    "control_point",
    "evidence",
    "flow_from",
    "flow_to",
    "capability_paths",
    "outside_the_map",
    "roles",
    "checks",
    "comments",
    "history",
    "page_checks",
}


def test_DIS15_the_details_of_a_step_come_back_with_the_contract_s_fields(api: Api) -> None:
    initiative_id = analysed(api)
    response = api.client.get(api.url(initiative_id, "/steps/ST-01"))
    assert response.status_code == 200, response.text
    details = response.json()
    assert set(details) >= STEP_FIELDS
    assert set(details["control_point"]) == {"value", "set_by_person", "reason", "path_names"}
    assert set(details["evidence"][0]) == {
        "unit_id",
        "source_id",
        "source_file",
        "page",
        "quote",
        "line_index",
        "relation_from_arrow",
        "mode",
        "verification",
    }
    assert details["roles"] is None and details["variant"] == "Not named in source"
    assert set(details["flow_to"][0]) >= {"step_id", "label", "kind", "added_by_you"}


def test_DIS15_a_step_that_does_not_exist_is_a_404_in_plain_words(api: Api) -> None:
    initiative_id = analysed(api)
    response = api.client.get(api.url(initiative_id, "/steps/ST-99"))
    assert response.status_code == 404 and "no step ST-99" in response.json()["detail"]
    assert api.client.get(api.url("ini-0000ffff", "/steps/ST-01")).status_code == 404


def test_FND11_review_edit_and_comment_over_http_answer_with_the_details_and_the_state_follows(
    api: Api,
) -> None:
    initiative_id = analysed(api)
    accepted = post(api, initiative_id, "/steps/ST-02/review", {"action": "accept"})
    assert accepted.status_code == 200 and accepted.json()["review"] == "accepted"
    assert api.state(initiative_id)["findings"]["needs_review"] == 1
    edited = post(
        api, initiative_id, "/steps/ST-01", {"label": "A new label", "reason": "Typo"}, "PATCH"
    )
    assert edited.status_code == 200 and edited.json()["original_label"] == "Step ST-01"
    commented = post(api, initiative_id, "/steps/ST-01/comments", {"text": "A note"})
    assert commented.status_code == 200 and commented.json()["comments"][0]["text"] == "A note"
    rejected = post(api, initiative_id, "/steps/ST-03/review", {"action": "reject", "note": "n"})
    assert rejected.json()["review"] == "rejected"
    restored = post(api, initiative_id, "/steps/ST-03/review", {"action": "restore"})
    assert restored.json()["review"] == "not_reviewed"
    reset = post(api, initiative_id, "/steps/ST-02/review", {"action": "reset"})
    assert reset.json()["review"] == "not_reviewed"


def test_FND11_a_refusal_is_plain_text_with_the_right_status_and_changes_nothing(api: Api) -> None:
    initiative_id = analysed(api)
    before = api.repository.change_marker(initiative_id)
    cases: list[tuple[int, str, str, Any, str, str]] = [
        (
            422,
            "/steps/ST-01",
            "PATCH",
            {"label": "x", "reason": " "},
            "PATCH",
            "reason is required",
        ),
        (409, "/steps/ST-04/review", "POST", {"action": "accept"}, "POST", "verifier rejected"),
        (409, "/steps/ST-01/review", "POST", {"action": "reset"}, "POST", "has not been reviewed"),
        (404, "/steps/ST-99/review", "POST", {"action": "accept"}, "POST", "no step ST-99"),
        (422, "/steps/ST-01/comments", "POST", {"text": " "}, "POST", "cannot be empty"),
        (
            422,
            "/steps",
            "POST",
            {"label": "", "lane": "LN-01", "stage": "STG-01", "reason": "r"},
            "POST",
            "needs a description",
        ),
        (
            422,
            "/steps",
            "POST",
            {"label": "x", "lane": "LN-01", "stage": "STG-01", "reason": ""},
            "POST",
            "needs the reason",
        ),
    ]
    for status, tail, method, body, _verb, words in cases:
        response = post(api, initiative_id, tail, body, method)
        assert response.status_code == status, (tail, response.text)
        assert words in response.json()["detail"], (tail, response.text)
    unknown_field = post(api, initiative_id, "/steps/ST-01/review", {"action": "accept", "x": 1})
    assert unknown_field.status_code == 422
    bad_action = post(api, initiative_id, "/steps/ST-01/review", {"action": "delete"})
    assert bad_action.status_code == 422
    assert api.repository.change_marker(initiative_id) == before


def test_DIS13_add_step_answers_201_with_the_new_step_and_refuses_a_flow_that_runs_backward(
    api: Api,
) -> None:
    initiative_id = analysed(api)
    body = {
        "label": "Record the condition",
        "lane": "LN-02",
        "stage": "STG-02",
        "comes_after": "ST-01",
        "flows_into": "ST-03",
        "reason": "Not in the documents",
    }
    response = post(api, initiative_id, "/steps", body)
    assert response.status_code == 201, response.text
    details = response.json()
    assert details["id"] == "ST-05" and details["provenance_text"].startswith("Added by you")
    assert [c["step_id"] for c in details["flow_from"]] == ["ST-01"]
    refused = post(
        api, initiative_id, "/steps", {**body, "stage": "STG-01", "comes_after": "ST-02"}
    )
    assert refused.status_code == 422
    assert refused.json()["detail"].startswith(
        "Flows run left to right. The previous step must be in the same or an earlier stage."
    )
    steps = api.state(initiative_id)["findings"]["steps"]
    assert [s["id"] for s in steps] == ["ST-01", "ST-02", "ST-03", "ST-04", "ST-05"]
    card = steps[-1]
    assert card["source_line"] == "Added by you, not in source" and card["added_by_person"] is True


def test_DIS14_connect_and_remove_answer_with_the_flows_and_say_why_when_refused(api: Api) -> None:
    initiative_id = analysed(api)
    flows = post(api, initiative_id, "/flows", {"from_step": "ST-01", "to_step": "ST-03"})
    assert flows.status_code == 200
    assert {(f["from_id"], f["to_id"], f["kind"]) for f in flows.json()} >= {
        ("ST-01", "ST-03", "added")
    }
    duplicate = post(api, initiative_id, "/flows", {"from_step": "ST-01", "to_step": "ST-03"})
    assert duplicate.status_code == 409 and "already connected" in duplicate.json()["detail"]
    backward = post(api, initiative_id, "/flows", {"from_step": "ST-02", "to_step": "ST-01"})
    assert backward.status_code == 422 and backward.json()["detail"].startswith("Flows run left")
    no_reason = post(
        api, initiative_id, "/flows/remove", {"from_step": "ST-01", "to_step": "ST-02"}
    )
    assert no_reason.status_code == 422 and "needs a reason" in no_reason.json()["detail"]
    removed = post(
        api,
        initiative_id,
        "/flows/remove",
        {"from_step": "ST-01", "to_step": "ST-02", "reason": "Not in the procedure"},
    )
    assert removed.status_code == 200
    gone = [f for f in removed.json() if (f["from_id"], f["to_id"]) == ("ST-01", "ST-02")]
    assert [f["removed"] for f in gone] == [True]
    own = post(api, initiative_id, "/flows/remove", {"from_step": "ST-01", "to_step": "ST-03"})
    assert own.status_code == 200


def test_R2_the_page_check_counts_without_confirm_and_applies_with_it(api: Api) -> None:
    initiative_id = analysed(api)
    counted = post(api, initiative_id, "/pages/S1/1/check", {"confirm": False})
    assert counted.status_code == 200
    assert counted.json() == {"units_affected": 1, "units_rejected_on_page": 0, "applied": False}
    applied = post(api, initiative_id, "/pages/S1/1/check", {"confirm": True})
    assert applied.json() == {"units_affected": 1, "units_rejected_on_page": 0, "applied": True}
    assert post(api, initiative_id, "/pages/S9/1/check", {"confirm": False}).status_code == 404
    assert post(api, initiative_id, "/pages/S1/999/check", {"confirm": False}).status_code == 404
    assert post(api, initiative_id, "/pages/S1/zero/check", {"confirm": False}).status_code == 404
    assert post(api, initiative_id, "/pages/S1/1/check", {}).status_code == 422


def test_USR05_every_edit_route_is_refused_without_the_apps_own_origin(api: Api) -> None:
    initiative_id = analysed(api)
    before = api.repository.change_marker(initiative_id)
    calls: list[tuple[str, str, dict[str, Any]]] = [
        ("POST", "/steps/ST-01/review", {"action": "accept"}),
        ("PATCH", "/steps/ST-01", {"label": "x", "reason": "y"}),
        ("POST", "/steps/ST-01/comments", {"text": "x"}),
        (
            "POST",
            "/steps",
            {"label": "x", "lane": "LN-01", "stage": "STG-01", "reason": "r"},
        ),
        ("POST", "/flows", {"from_step": "ST-01", "to_step": "ST-03"}),
        ("POST", "/flows/remove", {"from_step": "ST-01", "to_step": "ST-02", "reason": "r"}),
        ("POST", "/pages/S1/1/check", {"confirm": True}),
    ]
    for headers in ({}, FOREIGN, {"Origin": "http://127.0.0.1:5173"}):
        for method, tail, body in calls:
            response = api.client.request(
                method, api.url(initiative_id, tail), json=body, headers=headers
            )
            assert response.status_code == 403, (method, tail, headers)
    assert api.repository.change_marker(initiative_id) == before


def test_USR05_a_cross_site_read_of_the_details_is_refused(api: Api) -> None:
    initiative_id = analysed(api)
    response = api.client.get(
        api.url(initiative_id, "/steps/ST-01"), headers={"Sec-Fetch-Site": "cross-site"}
    )
    assert response.status_code == 403


def test_REF09_the_reference_initiative_is_reviewed_and_connected_through_the_routes(
    api: Api,
) -> None:
    ref = make_reference(api.repository)
    details = api.client.get(api.url(ref, "/steps/CW-01")).json()
    assert details["variant"] == "CW" and details["checks_recorded"] is False
    accepted = post(api, ref, "/steps/CW-01/review", {"action": "accept"})
    assert accepted.status_code == 200 and accepted.json()["review"] == "accepted"
    removed = post(
        api, ref, "/flows/remove", {"from_step": "CW-01", "to_step": "CW-02", "reason": "r"}
    )
    assert removed.status_code == 200 and [f["removed"] for f in removed.json()] == [True]
    state = api.state(ref)
    assert state["badge"] == "reference" and state["findings"]["handovers"] == []
