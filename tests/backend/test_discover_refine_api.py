"""Stories: USR-05 (every write refused without the app's own Origin), A1 (the R1 refusal, in the
guard's exact words, over HTTP), A5 and AIS-18 (ask, read, Apply, Discard and Undo over HTTP) and
S-F6 (a refusal is plain text and changes nothing). The gateway is a script and the loopback guard
is in front of every route, as in the running app. Everything is synthetic."""

import time
from pathlib import Path
from typing import Any

import pytest

from discover.guard import OFF_REASON
from tests.backend.discover_refine_support import PROMPT, RefineRig, prop, reply
from tests.backend.discover_support import ScriptedGateway
from tests.backend.test_discover_api import FOREIGN, ORIGIN, Api

BODY = {"message": "Please fix the roles.", "scope": {"kind": "steps", "ids": "all"}}


class RefineApi:
    def __init__(self, tmp_path: Path, *, switch_on: bool = False) -> None:
        self.gateway = ScriptedGateway(strict=False)
        self.api = Api(tmp_path, gateway=self.gateway, switch_on=switch_on)
        # The same data folder: the rig seeds an analysed initiative the app then serves.
        self.rig = RefineRig(tmp_path, switch_on=switch_on)
        self.id = self.rig.id

    def url(self, tail: str = "") -> str:
        return f"/api/initiatives/{self.id}/discover/refine{tail}"

    def post(self, tail: str = "", body: Any = None, headers: Any = ORIGIN) -> Any:
        return self.api.client.post(self.url(tail), json=body, headers=headers)

    def get(self, tail: str = "") -> Any:
        return self.api.client.get(self.url(tail))

    def wait(self, run_id: str) -> dict[str, Any]:
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            path = f"/api/initiatives/{self.id}/runs/{run_id}"
            current = self.api.client.get(path).json()
            if current["status"] not in ("running", "cancelling"):
                return dict(current)
            time.sleep(0.02)
        raise AssertionError("the run did not end")

    def ask(self, body: Any = BODY) -> dict[str, Any]:
        response = self.post("", body)
        assert response.status_code == 200, response.text
        return self.wait(response.json()["run_id"])


@pytest.fixture
def refine_api(tmp_path: Path) -> RefineApi:
    return RefineApi(tmp_path)


MOVE = prop("reassign_lane", step_id="ST-01", to_lane="Store keeper", reason="Their step.")
PROPOSAL_FIELDS = {"id", "op", "title", "detail", "reason", "status", "can_undo"}
STATE_FIELDS = {
    "messages",
    "pills",
    "pending",
    "failed",
    "can_apply",
    "cannot_apply_reason",
    "prompt_version",
}


def test_AIS18_the_routes_ask_read_apply_discard_and_undo(refine_api: RefineApi) -> None:
    refine_api.gateway.script(
        PROMPT,
        reply(
            "Two changes.",
            [MOVE, prop("add_comment", step_id="ST-02", comment="A note.", reason="Worth saying.")],
        ),
    )
    started = refine_api.post("", BODY)
    assert started.status_code == 200
    run = started.json()
    assert (run["pipeline"], run["mode"], run["initiative"]) == (
        "P-12-process",
        "live",
        refine_api.id,
    )
    assert [s["name"] for s in run["stages"]] == [
        "Collecting the scope",
        "Asking the model",
        "Checking the proposal",
    ]
    assert refine_api.wait(run["run_id"])["status"] == "completed"
    state = refine_api.get().json()
    assert set(state) == STATE_FIELDS
    assert state["pills"] == ["Merge duplicate steps", "Check the roles"]
    assert state["pending"] is None and state["failed"] is None and state["can_apply"] is True
    user, answer = state["messages"]
    assert (user["role"], user["scope"], user["proposals"]) == (
        "user",
        {"kind": "steps", "ids": "all"},
        [],
    )
    assert answer["text"] == "Two changes." and answer["scope"] is None
    assert [set(p) for p in answer["proposals"]] == [PROPOSAL_FIELDS, PROPOSAL_FIELDS]
    assert [(p["id"], p["op"], p["status"]) for p in answer["proposals"]] == [
        ("p-1", "reassign_lane", "pending"),
        ("p-2", "add_comment", "pending"),
    ]
    applied = refine_api.post("/proposals/p-1/apply")
    assert applied.status_code == 200
    cards = applied.json()["messages"][1]["proposals"]
    assert [(c["id"], c["status"], c["can_undo"]) for c in cards] == [
        ("p-1", "applied", True),
        ("p-2", "pending", False),
    ]
    discarded = refine_api.post("/proposals/p-2/discard")
    assert discarded.json()["messages"][1]["proposals"][1]["status"] == "discarded"
    undone = refine_api.post("/proposals/p-1/undo")
    assert undone.status_code == 200
    assert undone.json()["messages"][1]["proposals"][0]["status"] == "undone"


def test_USR05_every_refine_write_is_refused_without_the_apps_own_origin(
    refine_api: RefineApi,
) -> None:
    before = refine_api.api.repository.change_marker(refine_api.id)
    for headers in ({}, FOREIGN, {"Origin": "http://127.0.0.1:5173"}):
        for tail, body in (
            ("", BODY),
            ("/proposals/p-1/apply", None),
            ("/proposals/p-1/discard", None),
            ("/proposals/p-1/undo", None),
        ):
            response = refine_api.post(tail, body, headers)
            assert response.status_code == 403, (tail, headers)
    assert refine_api.api.repository.change_marker(refine_api.id) == before
    assert refine_api.gateway.requests == []


def test_A1_the_off_text_over_http_is_the_guards_exact_text_and_no_call_is_made(
    tmp_path: Path,
) -> None:
    api = RefineApi(tmp_path)
    api.rig.add_non_synthetic_source()
    response = api.post("", BODY)
    assert response.status_code == 409
    assert response.json()["detail"] == "Live AI is off: data-handling clearance not recorded"
    assert response.json()["detail"] == OFF_REASON
    assert api.gateway.requests == []
    assert api.get().json()["messages"] == []


def test_S_F6_refusals_are_plain_text_with_the_right_status(refine_api: RefineApi) -> None:
    blank = refine_api.post("", {**BODY, "message": "  "})
    assert blank.status_code == 422 and "Write what you want" in blank.json()["detail"]
    scope = refine_api.post("", {**BODY, "scope": {"kind": "steps", "ids": ["ST-99"]}})
    assert scope.status_code == 422 and "not on the process map" in scope.json()["detail"]
    rejected = refine_api.post("", {**BODY, "scope": {"kind": "steps", "ids": ["ST-05"]}})
    assert rejected.status_code == 422 and "rejected step" in rejected.json()["detail"]
    odd = refine_api.post("", {"message": "x", "scope": {"kind": "map", "ids": "all"}})
    assert odd.status_code == 422  # a shape the contract does not have
    extra = refine_api.post("", {**BODY, "scope_ids": []})
    assert extra.status_code == 422
    missing = refine_api.post("/proposals/p-9/apply")
    assert missing.status_code == 404 and "no such proposal" in missing.json()["detail"]
    nobody = refine_api.api.client.get("/api/initiatives/ini-0000ffff/discover/refine")
    assert nobody.status_code == 404
    assert refine_api.gateway.requests == []
    assert refine_api.get().json()["messages"] == []


def test_S_F6_a_settled_proposal_is_a_409_and_changes_nothing(refine_api: RefineApi) -> None:
    refine_api.gateway.script(PROMPT, reply("One.", [MOVE]))
    refine_api.ask()
    assert refine_api.post("/proposals/p-1/apply").status_code == 200
    again = refine_api.post("/proposals/p-1/apply")
    assert again.status_code == 409 and "already applied" in again.json()["detail"]
    marker = refine_api.api.repository.change_marker(refine_api.id)
    assert refine_api.post("/proposals/p-1/discard").status_code == 409
    assert refine_api.api.repository.change_marker(refine_api.id) == marker


def test_S_F7_reading_the_conversation_changes_nothing(refine_api: RefineApi) -> None:
    refine_api.gateway.script(PROMPT, reply("One.", [MOVE]))
    refine_api.ask()
    marker = refine_api.api.repository.change_marker(refine_api.id)
    refine_api.get()
    refine_api.get()
    assert refine_api.api.repository.change_marker(refine_api.id) == marker


def test_AIS18_the_first_read_of_an_initiative_with_no_conversation_is_empty_not_an_error(
    refine_api: RefineApi,
) -> None:
    state = refine_api.get().json()
    assert state["messages"] == [] and state["pending"] is None and state["failed"] is None
    assert state["pills"] == ["Merge duplicate steps", "Check the roles"]


def test_AIS18_a_failed_run_is_told_in_the_state_with_retry_offered(
    refine_api: RefineApi,
) -> None:
    refine_api.gateway.script(PROMPT, "no", "no", "no")
    run = refine_api.ask()
    assert run["status"] == "failed"
    failed = refine_api.get().json()["failed"]
    assert failed["run_id"] == run["run_id"] and failed["retryable"] is True
    assert "(schema_valid:" in failed["message"]
