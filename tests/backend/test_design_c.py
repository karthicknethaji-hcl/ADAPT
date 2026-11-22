"""Design and validate, slice M7c: Refine with AI on the fit-gap (stories A5, V4; spec 06 5.3;
spec 02 AIS-18, AIS-19; prompt p12.refine_fitgap). The model PROPOSES, the scripts VERIFY, a
person APPLIES. Every reply is recorded text; no test reaches the network and nothing here is BASF text."""

import json
from pathlib import Path
from typing import Any

import pytest

from tests.backend.design_runs_support import (
    PROMPT_CLASSIFY,
    PROMPT_DRAFT,
    RunRig,
    classify_item,
    classify_reply,
    good_classify,
    good_draft,
)
from tests.backend.design_support import DesignRig
from tests.backend.discover_support import ScriptedGateway

PROMPT_REFINE = "p12.refine_fitgap"
ORIGIN = {"Origin": "http://localhost:5173"}


def proposal(op: str, **fields: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "op": op,
        "line_id": None,
        "req_id": None,
        "new_disposition": None,
        "new_gap_type": None,
        "evidence_unit_ids": [],
        "trigger_words": [],
        "recheck_hint": None,
        "new_statement": None,
        "must_have": None,
        "question": None,
        "comment": None,
        "reason": "Because the guide says so.",
    }
    base.update(fields)
    return base


def reply(*proposals: dict[str, Any], message: str = "Here is a change.") -> str:
    return json.dumps(
        {"message": message, "needs_clarification": None, "proposals": list(proposals), "flags": []}
    )


@pytest.fixture
def rig(tmp_path: Path) -> RunRig:
    gateway = ScriptedGateway()
    run = RunRig(tmp_path, gateway)
    gateway.script(PROMPT_DRAFT, good_draft())
    gateway.script(PROMPT_CLASSIFY, good_classify(run.unit_a, run.unit_b))
    state = run.run()
    assert state["run"]["status"] == "completed", state["run"]["error"]
    return run


def url(rig: RunRig, tail: str = "") -> str:
    return f"/api/initiatives/{rig.rig.id}/design/refine{tail}"


def ask(
    rig: RunRig, *proposals: dict[str, Any], ids: Any = "all", message: str = "Please check"
) -> Any:
    rig.gateway.script(PROMPT_REFINE, reply(*proposals))
    response = rig.rig.client.post(url(rig), json={"message": message, "ids": ids}, headers=ORIGIN)
    assert response.status_code == 200, response.text
    runs = rig.rig.client.app.state.runs  # type: ignore[attr-defined]
    assert runs.wait(rig.rig.id, response.json()["run_id"], 60)
    rig.refine_run = runs.get(rig.rig.id, response.json()["run_id"]).model_dump()  # type: ignore[attr-defined]
    return rig.rig.client.get(url(rig)).json()


def last_proposals(state: dict[str, Any]) -> list[dict[str, Any]]:
    return list(state["messages"][-1]["proposals"])


def post(rig: RunRig, tail: str) -> Any:
    return rig.rig.client.post(url(rig, tail), headers=ORIGIN)


# --- A5 ask, offer, Apply, Undo ---


def test_A5_a_change_of_disposition_is_offered_applied_and_undone(rig: RunRig) -> None:
    state = ask(
        rig,
        proposal(
            "change_disposition",
            line_id="FG-001",
            new_disposition="Standard Fit",
            evidence_unit_ids=[rig.unit_a],
            trigger_words=["configurable through the settings"],
        ),
    )
    (card,) = last_proposals(state)
    assert card["title"] == "Change FG-001 to Standard Fit" and card["status"] == "pending"
    assert "Evidence:" in card["detail"] and state["can_apply"] is True
    assert rig.rig.line("REQ-001")["disposition"] == "Configurable"  # nothing changed yet
    applied = post(rig, f"/proposals/{card['id']}/apply")
    assert applied.status_code == 200, applied.text
    line = rig.rig.line("REQ-001")
    assert line["disposition"] == "Standard Fit" and line["edited"] is True
    assert line["provenance"] == "Edited" and line["basis"] == "Inferred"
    assert applied.json()["messages"][-1]["proposals"][0]["status"] == "applied"
    assert applied.json()["messages"][-1]["proposals"][0]["can_undo"] is True
    assert post(rig, f"/proposals/{card['id']}/apply").status_code == 409  # one press acts once
    undone = post(rig, f"/proposals/{card['id']}/undo")
    assert undone.status_code == 200, undone.text
    assert rig.rig.line("REQ-001")["disposition"] == "Configurable"
    assert rig.rig.line("REQ-001")["edited"] is False
    assert undone.json()["messages"][-1]["proposals"][0]["status"] == "undone"


def test_A5_a_proposal_the_scripts_reject_is_never_offered_and_the_reason_is_in_rules(
    rig: RunRig,
) -> None:
    state = ask(
        rig,
        proposal(
            "change_disposition",
            line_id="FG-001",
            new_disposition="Unsupported",
            new_gap_type="Feature",
        ),
        proposal("add_comment", line_id="FG-002", comment="Check the page."),
    )
    message = state["messages"][-1]
    assert [p["op"] for p in message["proposals"]] == ["add_comment"]
    assert "could not offer that change" in message["text"]
    run = rig.refine_run  # type: ignore[attr-defined]
    verifiers = {r["verifier"] for r in run["rejections"]}
    assert "unsupported_has_explicit_quote" in verifiers or "schema_valid" in verifiers
    assert rig.rig.line("REQ-001")["disposition"] == "Configurable"


def test_AIS19_a_proposal_cannot_touch_a_line_outside_the_scope(rig: RunRig) -> None:
    state = ask(
        rig,
        proposal("add_comment", line_id="FG-002", comment="Elsewhere."),
        ids=["FG-001"],
    )
    assert last_proposals(state) == []
    run = rig.refine_run  # type: ignore[attr-defined]
    assert {r["verifier"] for r in run["rejections"]} == {"targets_within_scope"}
    assert post(rig, "/proposals/p-1/apply").status_code == 404


def test_A5_a_field_an_operation_does_not_use_must_be_empty(rig: RunRig) -> None:
    state = ask(
        rig,
        proposal(
            "add_comment", line_id="FG-001", comment="A note.", new_disposition="Standard Fit"
        ),
    )
    assert last_proposals(state) == []
    assert "does not use" in " ".join(r["reason"] for r in rig.refine_run["rejections"])  # type: ignore[attr-defined]


def test_A5_an_apply_is_refused_when_the_line_moved_on_since_it_was_offered(rig: RunRig) -> None:
    state = ask(rig, proposal("add_comment", line_id="FG-001", comment="A note."))
    (card,) = last_proposals(state)
    rig.rig.call("PATCH", "/lines/REQ-001", {"reason": "mine", "must_have": "no"})
    refused = post(rig, f"/proposals/{card['id']}/apply")
    assert refused.status_code == 409 and "changed since it was offered" in refused.json()["detail"]
    assert post(rig, f"/proposals/{card['id']}/discard").status_code == 200
    assert post(rig, f"/proposals/{card['id']}/discard").status_code == 409


def test_A5_an_undo_is_refused_when_the_lines_changed_after_the_apply(rig: RunRig) -> None:
    state = ask(rig, proposal("change_gap_type", line_id="FG-002", new_gap_type="Process"))
    (card,) = last_proposals(state)
    assert post(rig, f"/proposals/{card['id']}/apply").status_code == 200
    assert rig.rig.line("REQ-002")["gap_type"] == "Process"
    rig.rig.call("PATCH", "/lines/REQ-001", {"reason": "mine", "must_have": "no"})
    refused = post(rig, f"/proposals/{card['id']}/undo")
    assert refused.status_code == 409 and "cannot be undone" in refused.json()["detail"]
    assert rig.rig.line("REQ-002")["gap_type"] == "Process"


# --- the operations ---


def test_V4_not_evidenced_with_a_question_is_applied_and_undone_with_its_question(
    rig: RunRig,
) -> None:
    state = ask(
        rig, proposal("change_disposition", line_id="FG-002", new_disposition="Not Evidenced")
    )
    (card,) = last_proposals(state)
    assert post(rig, f"/proposals/{card['id']}/apply").status_code == 200
    line = rig.rig.line("REQ-002")
    assert line["disposition"] == "Not Evidenced" and line["question"]
    questions = rig.rig.api.repository.list_units(rig.rig.id, "fitgap_question")
    assert [(q.model_extra or {}).get("req_id") for q in questions] == ["REQ-002"]
    assert post(rig, f"/proposals/{card['id']}/undo").status_code == 200
    assert rig.rig.line("REQ-002")["disposition"] == "Unsupported"
    assert rig.rig.api.repository.list_units(rig.rig.id, "fitgap_question") == []


def test_V4_a_question_is_added_only_to_a_not_evidenced_line(rig: RunRig) -> None:
    state = ask(rig, proposal("add_question", line_id="FG-001", question="Does it do this?"))
    assert last_proposals(state) == []
    rig.rig.call("PATCH", "/lines/REQ-001", {"reason": "r", "disposition": "Not Evidenced"})
    state = ask(
        rig, proposal("add_question", line_id="FG-001", question="Is it in the second guide?")
    )
    (card,) = last_proposals(state)
    assert post(rig, f"/proposals/{card['id']}/apply").status_code == 200
    labels = [q.label for q in rig.rig.api.repository.list_units(rig.rig.id, "fitgap_question")]
    assert "Is it in the second guide?" in labels
    assert post(rig, f"/proposals/{card['id']}/undo").status_code == 200
    assert "Is it in the second guide?" not in [
        q.label for q in rig.rig.api.repository.list_units(rig.rig.id, "fitgap_question")
    ]


def test_DSV21_a_reworded_statement_follows_the_drafting_rules(rig: RunRig) -> None:
    bad = ask(
        rig,
        proposal(
            "reword_requirement",
            line_id="FG-001",
            new_statement="The process requires that a requester keeps rule one within 48 hours.",
        ),
    )
    assert last_proposals(bad) == []
    good = ask(
        rig,
        proposal(
            "reword_requirement",
            line_id="FG-001",
            new_statement="The process requires that the requester keeps the first rule.",
        ),
    )
    (card,) = last_proposals(good)
    assert post(rig, f"/proposals/{card['id']}/apply").status_code == 200
    assert rig.rig.line("REQ-001")["needed"].endswith("the first rule.")
    assert post(rig, f"/proposals/{card['id']}/undo").status_code == 200
    assert rig.rig.line("REQ-001")["needed"].startswith("The process requires that a requester")


def test_V4_must_have_yes_needs_criteria_and_words_of_the_rules_own_quote(rig: RunRig) -> None:
    refused = ask(
        rig,
        proposal(
            "set_must_have",
            line_id="FG-001",
            must_have={"value": "Yes", "criteria": [], "trigger_words": []},
        ),
    )
    assert last_proposals(refused) == []
    wrong = ask(
        rig,
        proposal(
            "set_must_have",
            line_id="FG-001",
            must_have={
                "value": "Yes",
                "criteria": ["legal"],
                "trigger_words": ["not in the quote"],
            },
        ),
    )
    assert last_proposals(wrong) == []
    good = ask(
        rig,
        proposal(
            "set_must_have",
            line_id="FG-002",
            must_have={"value": "No", "criteria": [], "trigger_words": []},
        ),
    )
    (card,) = last_proposals(good)
    assert post(rig, f"/proposals/{card['id']}/apply").status_code == 200
    assert rig.rig.line("REQ-002")["must_have_word"] == "No (proposed)"


def test_A5_a_comment_is_kept_in_the_lines_history(rig: RunRig) -> None:
    state = ask(rig, proposal("add_comment", line_id="FG-001", comment="Ask the vendor on Monday."))
    (card,) = last_proposals(state)
    assert post(rig, f"/proposals/{card['id']}/apply").status_code == 200
    details = rig.rig.call("GET", "/lines/REQ-001").json()
    assert details["history"][-1]["action"] == "comment"
    assert details["history"][-1]["note"] == "Ask the vendor on Monday."


# --- G9 request_recheck ---


def test_G9_a_recheck_makes_a_new_classification_of_one_line_and_is_not_undone(rig: RunRig) -> None:
    state = ask(
        rig,
        proposal("request_recheck", line_id="FG-002", recheck_hint="Look at the settings pages."),
    )
    (card,) = last_proposals(state)
    assert "not undone" in card["detail"]
    rig.gateway.script(
        PROMPT_CLASSIFY,
        classify_reply(
            [classify_item("REQ-002", "Not Evidenced", question="Is this on another page?")]
        ),
    )
    applied = post(rig, f"/proposals/{card['id']}/apply")
    assert applied.status_code == 200, applied.text
    after = rig.finish()
    assert after["run"]["pipeline"] == "P-10" and after["run"]["status"] == "completed"
    assert after["lines"][1]["disposition"] == "Not Evidenced"
    assert after["lines"][0]["disposition"] == "Configurable"
    sent = rig.gateway.calls(PROMPT_CLASSIFY)[-1].user_text
    assert '"id":"REQ-002"' in sent and '"id":"REQ-001"' not in sent
    assert (
        after["generated"]["run_id"] != after["run"]["run_id"]
    )  # the record of the full run stays
    assert len(rig.gateway.calls(PROMPT_DRAFT)) == 1
    refused = post(rig, f"/proposals/{card['id']}/undo")
    assert refused.status_code == 409 and "not undone" in refused.json()["detail"]


def test_G9_a_line_a_person_edited_is_not_rechecked(rig: RunRig) -> None:
    rig.rig.call(
        "PATCH",
        "/lines/REQ-002",
        {"reason": "mine", "disposition": "Configurable", "gap_type": "None"},
    )
    state = ask(rig, proposal("request_recheck", line_id="FG-002", recheck_hint="Look again."))
    assert last_proposals(state) == []
    assert "you edited" in state["messages"][-1]["text"].lower()


# --- the rules around the conversation ---


def test_A5_asking_is_allowed_on_a_frozen_version_and_applying_is_not(rig: RunRig) -> None:
    state = ask(rig, proposal("add_comment", line_id="FG-001", comment="A note."))
    (card,) = last_proposals(state)
    assert rig.rig.call("POST", "/confirm").status_code == 200
    frozen = ask(rig, proposal("add_comment", line_id="FG-001", comment="Another note."))
    assert frozen["can_apply"] is False and "frozen" in frozen["cannot_apply_reason"]
    refused = post(rig, f"/proposals/{card['id']}/apply")
    assert refused.status_code == 409 and "frozen" in refused.json()["detail"]


def test_A5_a_blank_message_and_an_unknown_line_are_refused_and_nothing_is_stored(
    rig: RunRig,
) -> None:
    blank = rig.rig.client.post(url(rig), json={"message": "  ", "ids": "all"}, headers=ORIGIN)
    unknown = rig.rig.client.post(
        url(rig), json={"message": "x", "ids": ["FG-999"]}, headers=ORIGIN
    )
    assert blank.status_code == 422 and unknown.status_code == 422
    assert rig.rig.client.get(url(rig)).json()["messages"] == []


def test_A5_the_pills_come_from_what_the_active_prompt_can_do(rig: RunRig) -> None:
    state = rig.rig.client.get(url(rig)).json()
    assert state["prompt_version"] == 1 and len(state["pills"]) == 3
    assert state["scope_ids"] == ["FG-001", "FG-002"]


def test_USR05_every_refine_write_is_refused_without_the_apps_own_origin(rig: RunRig) -> None:
    for tail in ("", "/proposals/p-1/apply", "/proposals/p-1/discard", "/proposals/p-1/undo"):
        response = rig.rig.client.post(
            url(rig, tail),
            json={"message": "x", "ids": "all"},
            headers={"Origin": "https://example.org"},
        )
        assert response.status_code == 403


def test_M7c_with_the_flag_off_the_routes_are_absent_and_the_screen_is_told(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from design import refine as design_refine

    monkeypatch.setattr(design_refine, "ENABLED", False)
    off = DesignRig(tmp_path)
    assert off.state()["refine_enabled"] is False
    assert off.client.get(f"/api/initiatives/{off.id}/design/refine").status_code == 404
