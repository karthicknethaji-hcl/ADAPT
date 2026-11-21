"""The Refine with AI routes (spec 04 FRM-16; spec 02 AIS-18, AIS-19; stories F4, A5, A2). The
gateway is a fake and the loopback guard is in front of every route, as in the running app. Data is
synthetic."""

import time
from pathlib import Path
from typing import Any

from app.main import create_app
from tests.backend.frame_support import (
    PROMPT_DIR,
    new_item,
    proposal,
    raw_reference_nodes,
    refine_reply,
    reply,
)
from tests.backend.helpers import loopback_client, make_settings
from tests.backend.runs_support import FakeGateway, result
from tests.backend.test_frame_api import FORM, ORIGIN, Api
from tests.backend.test_frame_refine import BASE

RENAME = proposal("rename", targets=["1.1"], new_name="Capture bookings", reason="Our word.")
ADD = proposal(
    "add",
    new_parent="1.1",
    new_nodes=[
        new_item("new-1", 3, "Handle order changes", "1.1"),
        new_item("new-2", 4, "Record the change request", "new-1"),
    ],
)


def refine_api(tmp_path: Path, *replies: str) -> tuple[Api, str]:
    """An API whose first model call generates the map and whose later calls give `replies`."""
    gateway = FakeGateway(result(reply(BASE)), *(result(r) for r in replies))
    api = Api(tmp_path, gateway)
    initiative_id = api.create()
    assert api.generate(initiative_id)["status"] == "completed"
    return api, initiative_id


def post(api: Api, initiative_id: str, path: str, body: dict[str, Any] | None = None) -> Any:
    return api.client.post(
        f"/api/initiatives/{initiative_id}/frame/{path}", json=body, headers=ORIGIN
    )


def wait_run(api: Api, initiative_id: str, run_id: str) -> dict[str, Any]:
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        run = dict(api.client.get(f"/api/initiatives/{initiative_id}/runs/{run_id}").json())
        if run["status"] not in ("running", "cancelling"):
            return run
        time.sleep(0.02)
    raise AssertionError("the run did not end")


def ask(api: Api, initiative_id: str, message: str = "Use bookings.") -> dict[str, Any]:
    response = post(api, initiative_id, "refine", {"message": message, "scope_ids": []})
    assert response.status_code == 200, response.text
    return wait_run(api, initiative_id, response.json()["run_id"])


def test_F4_the_refine_routes_take_a_request_and_apply_discard_and_undo_by_proposal_id(
    tmp_path: Path,
) -> None:
    api, initiative_id = refine_api(tmp_path, refine_reply("Two proposals.", [RENAME, ADD]))
    started = post(api, initiative_id, "refine", {"message": "Use bookings.", "scope_ids": ["1"]})
    assert started.status_code == 200
    run = started.json()
    assert (run["pipeline"], run["mode"], run["initiative"]) == ("P-12", "live", initiative_id)
    assert [s["name"] for s in run["stages"]] == [
        "Collecting the scope",
        "Asking the model",
        "Checking the proposal",
    ]
    assert wait_run(api, initiative_id, run["run_id"])["status"] == "completed"
    chat = api.frame(initiative_id)["chat"]
    assert set(chat) == {"messages", "suggestions", "pending", "failed"}
    assert chat["pending"] is None and chat["failed"] is None
    assert chat["suggestions"] == [
        "Add a missing capability",
        "Use our own terminology",
        "Split this capability",
        "Merge duplicates",
    ]
    user, answer = chat["messages"]
    assert set(answer) == {"id", "role", "text", "at", "clarification", "proposals"}
    assert (user["id"], user["role"], user["text"], user["proposals"]) == (
        "m-1",
        "user",
        "Use bookings.",
        [],
    )
    assert (answer["id"], answer["role"], answer["text"]) == ("m-2", "assistant", "Two proposals.")
    assert answer["proposals"] == [
        {
            "id": "p-1",
            "op": "rename",
            "title": "Rename “Capture orders” to “Capture bookings”",
            "detail": "Our word.",
            "status": "pending",
            "can_undo": False,
        },
        {
            "id": "p-2",
            "op": "add",
            "title": "Add “Handle order changes” to 1.1 Capture orders",
            "detail": "With one sub-capability: Record the change request.",
            "status": "pending",
            "can_undo": False,
        },
    ]
    assert api.frame(initiative_id)["map"]["changes"] == 0  # nothing changed yet
    applied = post(api, initiative_id, "refine/proposals/p-1/apply")
    assert applied.status_code == 200
    state = applied.json()
    nodes = {n["id"]: n for n in state["map"]["nodes"]}
    assert (nodes["1.1"]["name"], nodes["1.1"]["status"], nodes["1.1"]["provenance"]) == (
        "Capture bookings",
        "refined",
        "Edited",
    )
    assert state["map"]["changes"] == 1
    cards = state["chat"]["messages"][1]["proposals"]
    assert [(c["id"], c["status"], c["can_undo"]) for c in cards] == [
        ("p-1", "applied", True),
        ("p-2", "pending", False),
    ]
    discarded = post(api, initiative_id, "refine/proposals/p-2/discard")
    assert discarded.status_code == 200
    assert discarded.json()["chat"]["messages"][1]["proposals"][1]["status"] == "discarded"
    undone = post(api, initiative_id, "refine/proposals/p-1/undo")
    assert undone.status_code == 200
    state = undone.json()
    assert {n["id"]: n for n in state["map"]["nodes"]}["1.1"]["name"] == "Capture orders"
    assert state["chat"]["messages"][1]["proposals"][0] == {
        "id": "p-1",
        "op": "rename",
        "title": "Rename “Capture orders” to “Capture bookings”",
        "detail": "Our word.",
        "status": "undone",
        "can_undo": False,
    }


def test_A5_a_proposal_is_applied_only_by_its_own_route_and_the_state_names_why_it_cannot_be(
    tmp_path: Path,
) -> None:
    api, initiative_id = refine_api(tmp_path, refine_reply("One.", [RENAME]))
    ask(api, initiative_id)
    assert post(api, initiative_id, "refine/proposals/p-9/apply").status_code == 404
    assert post(api, initiative_id, "refine/proposals/p-1/undo").status_code == 409
    assert post(api, initiative_id, "refine/proposals/p-1/apply").status_code == 200
    again = post(api, initiative_id, "refine/proposals/p-1/apply")
    assert again.status_code == 409 and "already applied" in again.json()["detail"]
    edit = api.client.patch(
        f"/api/initiatives/{initiative_id}/frame/nodes/1.2",
        json={"name": "Delivery", "reason": "Our word too."},
        headers=ORIGIN,
    )
    assert edit.status_code == 200
    refused = post(api, initiative_id, "refine/proposals/p-1/undo")
    assert refused.status_code == 409
    assert refused.json()["detail"] == (
        "Other changes were made after this one, so it cannot be undone."
    )
    cards = api.frame(initiative_id)["chat"]["messages"][1]["proposals"]
    assert cards[0]["status"] == "applied" and cards[0]["can_undo"] is False


def test_A5_a_proposal_the_map_has_moved_away_from_is_refused_with_409_and_stays_pending(
    tmp_path: Path,
) -> None:
    api, initiative_id = refine_api(tmp_path, refine_reply("One.", [RENAME]))
    ask(api, initiative_id)
    removed = post(api, initiative_id, "nodes/1.1/remove", {"reason": "Not needed."})
    assert removed.status_code == 200
    refused = post(api, initiative_id, "refine/proposals/p-1/apply")
    assert refused.status_code == 409
    assert (
        refused.json()["detail"] == "This proposal no longer fits the map, so nothing was changed."
    )
    assert api.frame(initiative_id)["chat"]["messages"][1]["proposals"][0]["status"] == "pending"


def test_FRM16_a_request_that_cannot_be_used_is_refused_with_422_and_nothing_is_stored(
    tmp_path: Path,
) -> None:
    api, initiative_id = refine_api(tmp_path, refine_reply("Never.", []))
    bad_bodies: list[dict[str, Any]] = [
        {"message": "   ", "scope_ids": []},
        {"message": "x" * 2001, "scope_ids": []},
        {"message": "Rename it.", "scope_ids": ["9.9"]},
        {"message": "Rename it.", "scope_ids": [], "extra": 1},
        {"scope_ids": []},
    ]
    for body in bad_bodies:
        assert post(api, initiative_id, "refine", body).status_code == 422, body
    assert api.frame(initiative_id)["chat"]["messages"] == []
    blank = post(api, initiative_id, "refine", {"message": "", "scope_ids": []})
    assert blank.json()["detail"] == "Write what you want changed. Nothing was asked."


def test_FRM16_a_confirmed_map_or_a_missing_one_or_a_missing_initiative_is_refused(
    tmp_path: Path,
) -> None:
    api, initiative_id = refine_api(tmp_path, refine_reply("One.", [RENAME]))
    ask(api, initiative_id)
    assert post(api, initiative_id, "baseline").status_code == 200
    frozen = post(api, initiative_id, "refine", {"message": "More.", "scope_ids": []})
    assert frozen.status_code == 409 and "frozen" in frozen.json()["detail"]
    assert post(api, initiative_id, "refine/proposals/p-1/apply").status_code == 409
    assert api.frame(initiative_id)["chat"] is None
    empty = api.create(name="No map yet")
    assert api.frame(empty)["chat"] is None
    assert post(api, empty, "refine", {"message": "More.", "scope_ids": []}).status_code == 404
    missing = post(api, "ini-deadbeef", "refine", {"message": "More.", "scope_ids": []})
    assert missing.status_code == 404
    assert post(api, "ini-deadbeef", "refine/proposals/p-1/apply").status_code == 404


def test_A4_refine_on_the_reference_initiative_follows_the_live_ai_switch(tmp_path: Path) -> None:
    settings = make_settings(
        data_dir=tmp_path / "data",
        demo_data_dir=tmp_path / "no-demo",
        prompt_dir=PROMPT_DIR,
        live_ai_enabled=True,
        live_ai_on_reference_data=False,
    )
    gateway = FakeGateway(result(refine_reply("Never.", [])))
    app = create_app(settings, load_reference=False, gateway=gateway)
    client = loopback_client(app)
    created = client.post("/api/initiatives", json={**FORM, "name": "SWIFT PTW"}, headers=ORIGIN)
    initiative_id = created.json()["id"]
    repository = app.state.initiatives._repository  # noqa: SLF001
    repository.update_initiative(initiative_id, lambda r: r.model_copy(update={"reference": True}))
    repository.write_records(initiative_id, "capability_nodes", raw_reference_nodes())
    refused = client.post(
        f"/api/initiatives/{initiative_id}/frame/refine",
        json={"message": "Rename it.", "scope_ids": []},
        headers=ORIGIN,
    )
    assert (
        refused.status_code == 409 and "reference data is switched off" in refused.json()["detail"]
    )
    assert gateway.requests == []
    state = client.get(f"/api/initiatives/{initiative_id}/frame").json()
    assert state["badge"] == "reference" and state["chat"]["messages"] == []


def test_USR05_the_refine_routes_need_the_apps_own_origin(tmp_path: Path) -> None:
    api, initiative_id = refine_api(tmp_path, refine_reply("One.", [RENAME]))
    base = f"/api/initiatives/{initiative_id}/frame"
    body = {"message": "Rename it.", "scope_ids": []}
    assert api.client.post(f"{base}/refine", json=body).status_code == 403
    foreign = {"Origin": "https://evil.example"}
    assert api.client.post(f"{base}/refine", json=body, headers=foreign).status_code == 403
    for action in ("apply", "discard", "undo"):
        url = f"{base}/refine/proposals/p-1/{action}"
        assert api.client.post(url).status_code == 403
        assert api.client.post(url, headers=foreign).status_code == 403
    assert api.frame(initiative_id)["chat"]["messages"] == []
