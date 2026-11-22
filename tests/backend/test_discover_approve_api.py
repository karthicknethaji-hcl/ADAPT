"""Stories: USR-05 (every new write is refused without the app's own Origin), DIS-37 and R6 (approve
and open the next version over HTTP, with plain refusals), FND-11 (every edit route refused with one
sentence while frozen), S-F5 (the disposition edit over HTTP) and H2 (approving does not change the
Discover phase Home and the rail show). The gateway is a fake and the loopback guard is in front of
every route. Everything is synthetic; no test here reaches the network."""

from pathlib import Path
from typing import Any

import pytest

from frame.models import CapabilityMap, VersionRecord
from frame.store import MapStore
from tests.backend.test_discover_api import FOREIGN, Api
from tests.backend.test_discover_edit_api import analysed, post
from tests.backend.test_discover_service import make_reference

FROZEN_SENTENCE = (
    "Process Map baseline approved. Version 0.1 is frozen. Open version 0.2 to change it."
)


@pytest.fixture
def api(tmp_path: Path) -> Api:
    return Api(tmp_path)


def confirm_frame_baseline(api: Api, initiative_id: str) -> None:
    maps = MapStore(api.repository)
    maps.write_map(
        initiative_id, CapabilityMap(version="0.1", state="confirmed", mode="generated", nodes=[])
    )
    maps.append_version(
        initiative_id,
        VersionRecord(
            version="0.1",
            date="2026-11-21",
            counts={},
            sources_used=[],
            mode="generated",
            rules_applied=[],
            checks_run=[],
            changes_since_generation=0,
            confirmed_by="local",
            confirmed_at="2026-11-21T12:00:00.000Z",
            input_change_impact=[],
            nodes=[],
        ),
    )


def ready(api: Api) -> str:
    initiative_id = analysed(api)
    confirm_frame_baseline(api, initiative_id)
    checked = post(api, initiative_id, "/pages/S1/1/check", {"confirm": True})
    assert checked.status_code == 200 and checked.json()["applied"] is True
    return initiative_id


def approve(api: Api, initiative_id: str) -> Any:
    return post(api, initiative_id, "/approve", None)


def home_entry(api: Api, initiative_id: str) -> dict[str, Any]:
    listing = api.client.get("/api/initiatives").json()["initiatives"]
    return dict(next(entry for entry in listing if entry["id"] == initiative_id))


# --- approve (DIS-37, R6) -------------------------------------------------------------------------


def test_DIS37_approving_answers_with_the_state_and_its_approval_object(api: Api) -> None:
    initiative_id = ready(api)
    response = approve(api, initiative_id)
    assert response.status_code == 200, response.text
    state = response.json()
    assert state["phase"]["chip"] == "Process Map approved, Version 0.1"
    assert set(state["approval"]) == {
        "version",
        "date",
        "frozen",
        "not_built",
        "not_built_text",
        "approved",
        "draft",
        "footer",
        "versions",
    }
    assert state["approval"]["approved"] is True and state["approval"]["draft"] is False
    assert state["approval"]["not_built"] == [
        "Roles and RACI",
        "Map vs Evidence",
        "Gaps and Questions",
    ]
    assert set(state["approval_blockers"]) == {"unchecked_image_steps", "other", "footer"}
    assert state["can_approve"] is False
    assert api.state(initiative_id)["approval"]["versions"][0]["version"] == "0.1"


def test_DIS37_a_refusal_is_plain_text_409_and_changes_nothing(api: Api) -> None:
    initiative_id = analysed(api)
    before = api.repository.change_marker(initiative_id)
    no_baseline = approve(api, initiative_id)
    assert no_baseline.status_code == 409
    assert no_baseline.json()["detail"].startswith("Confirm the capability map baseline in Frame")
    confirm_frame_baseline(api, initiative_id)
    before = api.repository.change_marker(initiative_id)
    unchecked = approve(api, initiative_id)
    assert unchecked.status_code == 409
    assert unchecked.json()["detail"].startswith(
        "1 image-read step needs a spot-check before approval."
    )
    assert api.repository.change_marker(initiative_id) == before
    state = api.state(initiative_id)
    assert state["can_approve"] is False
    assert state["approval_blockers"]["unchecked_image_steps"] == 1
    assert state["approval_blockers"]["footer"] == unchecked.json()["detail"]


def test_DIS37_approving_twice_is_a_409(api: Api) -> None:
    initiative_id = ready(api)
    assert approve(api, initiative_id).status_code == 200
    again = approve(api, initiative_id)
    assert again.status_code == 409 and "already approved" in again.json()["detail"]


def test_DIS37_an_initiative_that_does_not_exist_is_a_404(api: Api) -> None:
    assert approve(api, "ini-0000ffff").status_code == 404
    assert post(api, "ini-0000ffff", "/versions", None).status_code == 404
    gone = post(
        api, "ini-0000ffff", "/items/NS-01", {"disposition": "Decide", "reason": "r"}, "PATCH"
    )
    assert gone.status_code == 404


# --- frozen, and the next version -----------------------------------------------------------------


def test_FND11_every_edit_route_is_refused_with_the_one_sentence_while_frozen(api: Api) -> None:
    initiative_id = ready(api)
    assert approve(api, initiative_id).status_code == 200
    before = api.repository.change_marker(initiative_id)
    calls: list[tuple[str, str, Any]] = [
        ("POST", "/steps/ST-01/review", {"action": "accept"}),
        ("PATCH", "/steps/ST-01", {"label": "x", "reason": "y"}),
        ("POST", "/steps/ST-01/comments", {"text": "x"}),
        ("POST", "/steps", {"label": "x", "lane": "LN-01", "stage": "STG-01", "reason": "r"}),
        ("POST", "/flows", {"from_step": "ST-01", "to_step": "ST-03"}),
        ("POST", "/flows/remove", {"from_step": "ST-01", "to_step": "ST-02", "reason": "r"}),
        ("POST", "/pages/S1/1/check", {"confirm": True}),
        ("PATCH", "/items/NS-01", {"disposition": "Decide", "reason": "r"}),
        ("PATCH", "/sources/S1", {"role": "Reference"}),
        ("POST", "/acknowledge", None),
        ("POST", "/analyse", None),
        ("POST", "/analyse/retry", None),
    ]
    for method, tail, body in calls:
        response = post(api, initiative_id, tail, body, method)
        assert response.status_code == 409, (method, tail, response.text)
        assert response.json()["detail"] == FROZEN_SENTENCE, (method, tail)
    upload = api.upload(initiative_id, b"%PDF-1.4", headers={"Origin": "http://localhost:5173"})
    assert upload.status_code == 409 and upload.json()["detail"] == FROZEN_SENTENCE
    assert api.repository.change_marker(initiative_id) == before


def test_R6_opening_version_0_2_unfreezes_and_the_next_approval_writes_0_2(api: Api) -> None:
    initiative_id = ready(api)
    assert post(api, initiative_id, "/versions", None).status_code == 409  # not approved yet
    assert approve(api, initiative_id).status_code == 200
    opened = post(api, initiative_id, "/versions", None)
    assert opened.status_code == 200, opened.text
    state = opened.json()
    assert state["phase"]["chip"] == "Version 0.2, Draft" and state["approval"]["draft"] is True
    assert [v["version"] for v in state["approval"]["versions"]] == ["0.1"]
    assert post(api, initiative_id, "/versions", None).status_code == 409  # already open
    assert post(api, initiative_id, "/steps/ST-01/comments", {"text": "x"}).status_code == 200
    second = approve(api, initiative_id)
    assert second.status_code == 200
    assert [v["version"] for v in second.json()["approval"]["versions"]] == ["0.1", "0.2"]
    assert second.json()["phase"]["chip"] == "Process Map approved, Version 0.2"


def test_R6_the_reference_initiative_is_approved_through_the_route_and_keeps_its_badge(
    api: Api,
) -> None:
    ref = make_reference(api.repository)
    response = approve(api, ref)
    assert response.status_code == 200, response.text
    state = response.json()
    assert state["badge"] == "reference" and state["approval"]["approved"] is True
    assert state["approval"]["versions"][0]["mode"] == "reference"


# --- the dispositions over HTTP (S-F5) ------------------------------------------------------------


def test_S_F5_a_disposition_is_changed_over_http_and_the_state_follows(api: Api) -> None:
    initiative_id = analysed(api)
    response = post(
        api,
        initiative_id,
        "/items/NS-01",
        {"disposition": "Decide", "reason": "Ask the owner"},
        "PATCH",
    )
    assert response.status_code == 200, response.text
    item = response.json()
    assert item["disposition"] == "Decide" and item["original"] == "Needed"
    assert item["changed_by_you"] is True and item["proposed_by_model"] is True
    assert item["provenance_text"] == "Proposed by the model, changed by you"
    assert item["history"][0]["reason"] == "Ask the owner"
    listed = api.state(initiative_id)["mentioned_not_supplied"]
    assert listed[0]["disposition"] == "Decide" and listed[0]["original"] == "Needed"


def test_S_F5_a_bad_disposition_change_is_refused_in_plain_words_and_changes_nothing(
    api: Api,
) -> None:
    initiative_id = analysed(api)
    before = api.repository.change_marker(initiative_id)
    cases: list[tuple[int, str, dict[str, Any], str]] = [
        (422, "NS-01", {"disposition": "Decide", "reason": " "}, "reason is required"),
        (422, "NS-01", {"disposition": "Maybe", "reason": "r"}, ""),
        (422, "NS-01", {"disposition": "Decide"}, ""),
        (422, "NS-01", {"disposition": "Decide", "reason": "r", "x": 1}, ""),
        (409, "NS-01", {"disposition": "Needed", "reason": "r"}, "already Needed"),
        (404, "NS-99", {"disposition": "Decide", "reason": "r"}, "no Not Supplied item NS-99"),
    ]
    for status, item_id, body, words in cases:
        response = post(api, initiative_id, f"/items/{item_id}", body, "PATCH")
        assert response.status_code == status, (body, response.text)
        if words:
            assert words in response.json()["detail"], (body, response.text)
    assert api.repository.change_marker(initiative_id) == before


# --- Origin (USR-05) ------------------------------------------------------------------------------


def test_USR05_the_approval_routes_are_refused_without_the_apps_own_origin(api: Api) -> None:
    initiative_id = ready(api)
    before = api.repository.change_marker(initiative_id)
    calls: list[tuple[str, str, Any]] = [
        ("POST", "/approve", None),
        ("POST", "/versions", None),
        ("PATCH", "/items/NS-01", {"disposition": "Decide", "reason": "r"}),
    ]
    for headers in ({}, FOREIGN, {"Origin": "http://127.0.0.1:5173"}):
        for method, tail, body in calls:
            response = api.client.request(
                method, api.url(initiative_id, tail), json=body, headers=headers
            )
            assert response.status_code == 403, (method, tail, headers)
    assert api.repository.change_marker(initiative_id) == before
    assert api.state(initiative_id)["approval"]["approved"] is False


# --- the phase Home and the rail show (H2) --------------------------------------------------------


def test_H2_approving_the_baseline_makes_home_show_discover_done_and_moves_the_next_action_on(
    api: Api,
) -> None:
    """M8 reverses the M5 hold (plan R6: Home kept Discover `current` "until M6"). M6 is built, so
    the approved Process Map baseline is the Discover gate Home reads (HOM-13): Discover is done,
    Design is where the work is, and the next action is to choose a target. Opening the next
    version unfreezes it, so Home shows Discover current again."""
    initiative_id = ready(api)
    before = home_entry(api, initiative_id)
    assert before["phases"][1] == "current" and before["next"] == "Review the findings"
    assert approve(api, initiative_id).status_code == 200
    after = home_entry(api, initiative_id)
    assert after["phases"][1] == "done" and after["phases"][2] == "current"
    assert after["next"] == "Choose a target solution"
    post(api, initiative_id, "/versions", None)
    reopened = home_entry(api, initiative_id)
    assert reopened["phases"] == before["phases"] and reopened["next"] == "Review the findings"
