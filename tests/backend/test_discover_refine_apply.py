"""Stories: A5 and AIS-18 (Apply, Discard and Undo; nothing changes until Apply), AIS-19 (what a
proposal changes is inside its scope), V2 (an applied add_step is "Automated, accepted by you"),
D3 and S-F5 (the map the person sees follows: handovers, flows, history), S-F6 (a refused or failed
Apply changes nothing) and DIS-13 to DIS-18. The gateway is a script; the data is synthetic."""

from pathlib import Path
from typing import Any

import pytest

from discover.edit_errors import EditConflict
from discover.refine_capabilities import ALL_OPERATIONS
from discover.refine_errors import NoSuchProposal, RefineConflict
from discover.refine_store import CHAT_FILE
from discover.stores import DiscoverVersionRecord, VersionCounts, VersionsFile
from repository.errors import WriteFailed
from tests.backend.discover_refine_support import (
    Q2,
    RefineRig,
    extra,
    history_notes,
    prop,
    put_run,
    reply,
)

APPLIED = "Proposed in Refine, applied by you"


@pytest.fixture
def rig(tmp_path: Path) -> RefineRig:
    return RefineRig(tmp_path)


def offer(rig: RefineRig, proposal: dict[str, Any], ids: Any = "all") -> str:
    """Ask and return the id of the one proposal offered."""
    rig.script(reply("One change.", [proposal]))
    rig.ask("Do it.", ids)
    (card,) = rig.proposals()
    assert card.status == "pending"
    return str(card.id)


def handovers(rig: RefineRig) -> int:
    findings = rig.discover.state(rig.id).findings
    assert findings is not None
    return len(findings.handovers)


def details(rig: RefineRig, step_id: str) -> Any:
    return rig.discover.step_details(rig.id, step_id)


# --- reassign_lane and reassign_stage ------------------------------------------------------------


def test_A5_reassign_lane_applies_keeps_the_provenance_and_undoes_exactly(rig: RefineRig) -> None:
    pid = offer(rig, prop("reassign_lane", step_id="ST-01", to_lane="Department head"))
    before = rig.step("ST-01")
    other = rig.step("ST-02").to_json()
    assert handovers(rig) == 3
    rig.refine.apply(rig.id, pid)
    now = rig.step("ST-01")
    assert (extra(now)["lane"], extra(now)["lane_id"]) == ("Department head", "LN-03")
    assert (now.provenance, now.review, now.reviewed_by) == ("Automated", "not_reviewed", None)
    entry = now.history[-1]
    assert (entry.action, entry.note, entry.actor) == (
        "edit",
        "Lane changed by an applied proposal",
        "local",
    )
    assert entry.before == {"lane": "Borrower", "lane_id": "LN-01"}
    assert entry.after == {"lane": "Department head", "lane_id": "LN-03"}
    assert details(rig, "ST-01").lane == "Department head"
    assert details(rig, "ST-01").edit_reason == "Lane changed by an applied proposal"
    assert handovers(rig) == 2  # ST-01 and ST-02 now share a role: the handover is recomputed
    # nothing outside its scope changed
    assert rig.step("ST-02").to_json() == other
    (card,) = rig.proposals()
    assert (card.status, card.can_undo) == ("applied", True)

    rig.refine.undo(rig.id, pid)
    back = rig.step("ST-01")
    restored = {k: v for k, v in back.to_json().items() if k != "history"}
    assert restored == {k: v for k, v in before.to_json().items() if k != "history"}
    assert [e.note for e in back.history] == [
        "Lane changed by an applied proposal",
        f"Undid proposal {pid}, applied from Refine",
    ]  # the original stays in history
    assert handovers(rig) == 3
    (card,) = rig.proposals()
    assert (card.status, card.can_undo) == ("undone", False)


def test_A5_reassign_stage_applies_and_undoes(rig: RefineRig) -> None:
    pid = offer(rig, prop("reassign_stage", step_id="ST-03", to_stage="Return"))
    rig.refine.apply(rig.id, pid)
    now = rig.step("ST-03")
    assert (extra(now)["stage"], extra(now)["stage_id"]) == ("Return", "STG-03")
    assert now.provenance == "Automated" and now.review == "not_reviewed"
    assert now.history[-1].note == "Stage changed by an applied proposal"
    assert details(rig, "ST-03").stage == "Return"
    rig.refine.undo(rig.id, pid)
    back = rig.step("ST-03")
    assert (extra(back)["stage"], extra(back)["stage_id"]) == ("Approval", "STG-02")


# --- add_flow and remove_flow ---------------------------------------------------------------------


def test_A5_add_flow_makes_a_cited_flow_and_undo_removes_it_as_a_recorded_removal(
    rig: RefineRig,
) -> None:
    pid = offer(
        rig,
        prop("add_flow", from_step_id="ST-01", to_step_id="ST-03", evidence_unit_id="EU-S1-001-01"),
    )
    assert ("ST-01", "ST-03") not in rig.active_pairs()
    rig.refine.apply(rig.id, pid)
    flow = next(
        f for f in rig.flows() if extra(f)["to_id"] == "ST-03" and extra(f)["from_id"] == "ST-01"
    )
    assert flow.kind == "process_flow" and flow.id == "FL-ST-01-ST-03"
    assert (flow.source_id, flow.location) == ("S1", "p. 1")  # the cited unit's
    assert (flow.basis, flow.provenance, flow.review) == ("Stated", "Automated", "accepted")
    assert flow.origin == "live" and flow.created_by == "prompt:p12.refine_process@v1"
    assert extra(flow)["confidence_source"] == "rule" and flow.confidence == "Medium"
    assert extra(flow)["order_unit_id"] == "EU-S1-001-01"
    assert history_notes(flow) == [APPLIED] and flow.history[0].action == "accept"
    assert ("ST-01", "ST-03") in rig.active_pairs()
    assert handovers(rig) == 4  # Borrower to Store keeper is a new handover

    rig.refine.undo(rig.id, pid)
    assert ("ST-01", "ST-03") not in rig.active_pairs()
    kept = next(f for f in rig.flows() if f.id == "FL-ST-01-ST-03")  # recorded, not deleted
    assert extra(kept)["removed"] is True
    assert [e.note for e in kept.history] == [APPLIED, f"Undid proposal {pid}, applied from Refine"]
    assert handovers(rig) == 3


def test_A5_remove_flow_removes_with_the_proposals_reason_and_undo_brings_it_back(
    rig: RefineRig,
) -> None:
    pid = offer(
        rig,
        prop(
            "remove_flow",
            from_step_id="ST-02",
            to_step_id="ST-03",
            reason="The documents do not order these two steps.",
        ),
    )
    before = next(f for f in rig.flows() if f.id == "FL-ST-02-ST-03")
    rig.refine.apply(rig.id, pid)
    assert ("ST-02", "ST-03") not in rig.active_pairs()
    removed = next(f for f in rig.flows() if f.id == "FL-ST-02-ST-03")
    assert extra(removed)["removed"] is True
    assert removed.history[-1].note == "The documents do not order these two steps."
    rig.refine.undo(rig.id, pid)
    assert ("ST-02", "ST-03") in rig.active_pairs()
    back = next(f for f in rig.flows() if f.id == "FL-ST-02-ST-03")
    assert {k: v for k, v in back.to_json().items() if k != "history"} == {
        k: v for k, v in before.to_json().items() if k != "history"
    }
    assert len(back.history) == 2  # the removal and the undo stay in history


# --- add_step -------------------------------------------------------------------------------------


NEW_STEP = {
    "label": "The store keeper issues the item",
    "lane": "Store keeper",
    "stage": "Approval",
}


def test_V2_an_applied_add_step_cites_its_unit_and_reads_automated_accepted_by_you(
    rig: RefineRig,
) -> None:
    # A step the model proposes only if it cites a unit; this is what a v2 prompt could give.
    pid = offer(
        rig,
        prop("add_step", new_step=NEW_STEP, evidence_unit_id="EU-S1-001-03", reason="Said here."),
        ["ST-03"],
    )
    rig.refine.apply(rig.id, pid)
    step = rig.step("ST-06")
    assert step.label == "The store keeper issues the item"
    assert step.excerpt == "The store keeper issues the item and records its condition."
    assert (step.source_id, step.location) == ("S1", "p. 1")  # the cited unit's
    assert extra(step)["unit_ids"] == ["EU-S1-001-03"]
    assert (step.basis, step.provenance, step.review) == ("Stated", "Automated", "accepted")
    assert step.origin == "live" and step.created_by == "prompt:p12.refine_process@v1"
    assert step.confidence == "High" and extra(step)["confidence_source"] == "rule"
    assert (extra(step)["lane"], extra(step)["lane_id"]) == ("Store keeper", "LN-02")
    assert (extra(step)["stage"], extra(step)["stage_id"]) == ("Approval", "STG-02")
    assert history_notes(step) == [APPLIED] and step.history[0].action == "accept"
    shown = details(rig, "ST-06")
    assert shown.provenance_text == "Automated, accepted by you"  # not Manual, not Edited
    assert shown.added_by_person is False and shown.basis == "Stated"
    assert shown.evidence[0].unit_id == "EU-S1-001-03"

    rig.refine.undo(rig.id, pid)
    undone = rig.step("ST-06")  # a step is never deleted: it is rejected, as a recorded removal
    assert undone.review == "rejected" and [e.action for e in undone.history] == [
        "accept",
        "reject",
    ]
    assert undone.history[-1].note == f"Undid proposal {pid}, applied from Refine"


def test_V2_an_add_step_citing_an_unchecked_image_unit_has_low_confidence(
    tmp_path: Path,
) -> None:
    rig = RefineRig(tmp_path)
    unit = rig.repository.get_unit(rig.id, "evidence_unit", "EU-S1-001-03")
    data = unit.to_json()
    data["mode"] = "vision"
    data["verification"] = "vision_spot_check_pending"
    data["confidence"] = "Low"
    rig.repository.put_unit(rig.id, type(unit).from_json(data))
    pid = offer(
        rig, prop("add_step", new_step=NEW_STEP, evidence_unit_id="EU-S1-001-03"), ["ST-03"]
    )
    rig.refine.apply(rig.id, pid)
    step = rig.step("ST-06")
    assert step.confidence == "Low" and step.verification == "vision_spot_check_pending"


# --- reject_step and add_comment -----------------------------------------------------------------


def test_A5_reject_step_rejects_with_the_reason_and_undo_restores_the_state_before(
    rig: RefineRig,
) -> None:
    pid = offer(rig, prop("reject_step", step_id="ST-04", reason="The sources do not show it."))
    before = rig.step("ST-04")
    rig.refine.apply(rig.id, pid)
    step = rig.step("ST-04")
    assert step.review == "rejected" and step.provenance == "Automated"
    assert (step.history[-1].action, step.history[-1].note) == (
        "reject",
        "The sources do not show it.",
    )
    assert details(rig, "ST-04").provenance_text == "Rejected by you"
    rig.refine.undo(rig.id, pid)
    back = rig.step("ST-04")
    assert (back.review, back.reviewed_by, back.reviewed_at) == ("not_reviewed", None, None)
    assert {k: v for k, v in back.to_json().items() if k not in ("history",)} == {
        k: v for k, v in before.to_json().items() if k != "history"
    }
    assert [e.action for e in back.history] == ["reject", "restore"]


def test_A5_add_comment_adds_the_comment_and_undo_withdraws_it_but_keeps_the_history(
    rig: RefineRig,
) -> None:
    pid = offer(rig, prop("add_comment", step_id="ST-02", comment="Check with the finance team."))
    rig.refine.apply(rig.id, pid)
    assert [c.text for c in details(rig, "ST-02").comments] == ["Check with the finance team."]
    assert rig.step("ST-02").provenance == "Automated"
    rig.refine.undo(rig.id, pid)
    assert details(rig, "ST-02").comments == []
    history = rig.step("ST-02").history
    assert [e.action for e in history] == ["comment", "edit"]  # nothing is deleted from history
    assert history[0].note == "Check with the finance team."
    assert (history[0].model_extra or {}).get("withdrawn") is True


def test_A5_a_comment_on_the_target_since_the_offer_does_not_stop_apply(rig: RefineRig) -> None:
    pid = offer(rig, prop("reject_step", step_id="ST-04", reason="Not shown."))
    rig.discover.comment_step(rig.id, "ST-04", "A note from me.")
    rig.refine.apply(rig.id, pid)  # a comment changes nothing a proposal is about
    assert rig.step("ST-04").review == "rejected"


# --- one press acts once ------------------------------------------------------------------


def test_A5_one_press_acts_once(rig: RefineRig) -> None:
    pid = offer(rig, prop("add_comment", step_id="ST-02", comment="Once."))
    rig.refine.apply(rig.id, pid)
    with pytest.raises(RefineConflict, match="already applied"):
        rig.refine.apply(rig.id, pid)
    with pytest.raises(RefineConflict, match="already applied"):
        rig.refine.discard(rig.id, pid)
    assert len([e for e in rig.step("ST-02").history if e.action == "comment"]) == 1
    rig.refine.undo(rig.id, pid)
    with pytest.raises(RefineConflict, match="not been applied"):
        rig.refine.undo(rig.id, pid)
    with pytest.raises(RefineConflict, match="already undone"):
        rig.refine.apply(rig.id, pid)


def test_A5_discard_leaves_the_map_alone_and_cannot_be_applied_afterwards(rig: RefineRig) -> None:
    pid = offer(rig, prop("reassign_lane", step_id="ST-01", to_lane="Store keeper"))
    before = rig.snapshot()
    state = rig.refine.discard(rig.id, pid)
    assert state.messages[-1].proposals[0].status == "discarded"
    assert rig.snapshot() == before
    with pytest.raises(RefineConflict, match="already discarded"):
        rig.refine.apply(rig.id, pid)
    with pytest.raises(RefineConflict, match="already discarded"):
        rig.refine.discard(rig.id, pid)
    with pytest.raises(RefineConflict, match="not been applied"):
        rig.refine.undo(rig.id, pid)


def test_A5_a_proposal_that_does_not_exist_is_not_found(rig: RefineRig) -> None:
    for act in (rig.refine.apply, rig.refine.discard, rig.refine.undo):
        with pytest.raises(NoSuchProposal):
            act(rig.id, "p-99")


# --- the map moved on -----------------------------------------------------------------------------


def test_AIS19_apply_after_the_target_changed_is_refused_in_plain_words_and_changes_nothing(
    rig: RefineRig,
) -> None:
    pid = offer(rig, prop("reassign_lane", step_id="ST-01", to_lane="Store keeper"))
    rig.discover.edit_step(  # the person edits the same step first
        rig.id, "ST-01", _edit_body(lane="Department head", reason="It is theirs.")
    )
    before = rig.snapshot()
    with pytest.raises(RefineConflict, match="has changed since it was made"):
        rig.refine.apply(rig.id, pid)
    assert rig.snapshot() == before
    (card,) = rig.proposals()
    assert card.status == "pending"  # it can still be discarded
    rig.refine.discard(rig.id, pid)


def _edit_body(**fields: Any) -> Any:
    from discover.schemas import StepEditBody

    return StepEditBody(**fields)


def test_AIS19_apply_after_the_flow_was_removed_by_the_person_is_refused(rig: RefineRig) -> None:
    pid = offer(
        rig,
        prop("remove_flow", from_step_id="ST-02", to_step_id="ST-03", reason="Not ordered."),
    )
    rig.discover.disconnect_steps(rig.id, "ST-02", "ST-03", "I removed it first.")
    with pytest.raises(RefineConflict, match="has changed since it was made"):
        rig.refine.apply(rig.id, pid)


def test_AIS19_apply_after_the_step_was_rejected_is_refused(rig: RefineRig) -> None:
    pid = offer(rig, prop("reassign_lane", step_id="ST-01", to_lane="Store keeper"))
    rig.discover.review_step(rig.id, "ST-01", "reject", None)
    with pytest.raises(RefineConflict, match="has changed since it was made"):
        rig.refine.apply(rig.id, pid)


def test_AIS19_undo_is_refused_once_the_step_was_changed_after_the_apply(rig: RefineRig) -> None:
    pid = offer(rig, prop("reassign_lane", step_id="ST-01", to_lane="Store keeper"))
    rig.refine.apply(rig.id, pid)
    rig.discover.comment_step(rig.id, "ST-01", "A later note.")
    (card,) = rig.proposals()
    assert card.status == "applied" and card.can_undo is False
    with pytest.raises(RefineConflict, match="have been changed since"):
        rig.refine.undo(rig.id, pid)
    assert (extra(rig.step("ST-01"))["lane"]) == "Store keeper"  # not undone


def test_AIS19_two_proposals_on_two_steps_apply_and_undo_independently(rig: RefineRig) -> None:
    rig.script(
        reply(
            "Two.",
            [
                prop("reassign_lane", step_id="ST-01", to_lane="Store keeper"),
                prop("reject_step", step_id="ST-04", reason="Not shown."),
            ],
        )
    )
    rig.ask("x")
    rig.refine.apply(rig.id, "p-1")
    rig.refine.apply(rig.id, "p-2")
    rig.refine.undo(rig.id, "p-1")
    assert extra(rig.step("ST-01"))["lane"] == "Borrower" and rig.step("ST-04").review == "rejected"
    rig.refine.undo(rig.id, "p-2")
    assert rig.step("ST-04").review == "not_reviewed"


# --- the freeze, a running analysis, atomicity ---------------------------------------------


class Frozen:
    def ensure_editable(self, initiative_id: str) -> None:
        raise EditConflict("Version 0.1 is frozen. Nothing was changed.")


def test_R6_asking_is_allowed_on_a_frozen_map_but_apply_and_undo_are_refused(
    tmp_path: Path,
) -> None:
    rig = RefineRig(tmp_path, gate=Frozen())
    rig.script(reply("One.", [prop("reassign_lane", step_id="ST-01", to_lane="Store keeper")]))
    rig.ask("x")  # asking is allowed
    state = rig.refine.state(rig.id)
    assert state.can_apply is False and state.cannot_apply_reason == (
        "Version 0.1 is frozen. Nothing was changed."
    )
    before = rig.snapshot()
    with pytest.raises(EditConflict, match="frozen"):
        rig.refine.apply(rig.id, "p-1")
    with pytest.raises(EditConflict, match="frozen"):
        rig.refine.undo(rig.id, "p-1")
    assert rig.snapshot() == before
    rig.refine.discard(rig.id, "p-1")  # a discard changes nothing but the conversation


def freeze(rig: RefineRig) -> None:
    """The baseline approved and no draft open, as the approval writes it."""
    zero = VersionCounts(sources=0, pages=0, units=0, steps=0, flows=0, stages=0, lanes=0)
    record = DiscoverVersionRecord(
        version="0.1",
        date="2026-11-21",
        confirmed_by="local",
        confirmed_at="2026-11-21T12:00:00.000Z",
        mode="live",
        map_version="0.1",
        sources_used=[],
        counts=zero,
        frozen=[],
        not_built=[],
        checks_run=[],
    )
    rig.store.write_versions(rig.id, VersionsFile(versions=[record]))


def test_R6_the_real_freeze_refuses_apply_and_undo_in_its_one_sentence_but_not_asking(
    rig: RefineRig,
) -> None:
    sentence = (
        "Process Map baseline approved. Version 0.1 is frozen. Open version 0.2 to change it."
    )
    pid = offer(rig, prop("reassign_lane", step_id="ST-01", to_lane="Store keeper"))
    other = offer_more(rig, prop("add_comment", step_id="ST-02", comment="A note."))
    rig.refine.apply(rig.id, pid)  # applied before the approval
    freeze(rig)
    state = rig.refine.state(rig.id)
    assert state.can_apply is False and state.cannot_apply_reason == sentence
    assert [p.can_undo for m in state.messages for p in m.proposals] == [False, False]
    before = rig.snapshot()
    with pytest.raises(EditConflict) as refused:
        rig.refine.apply(rig.id, other)
    assert str(refused.value) == sentence
    with pytest.raises(EditConflict) as refused_undo:
        rig.refine.undo(rig.id, pid)
    assert str(refused_undo.value) == sentence
    assert rig.snapshot() == before
    rig.script(reply("Still here."))
    assert rig.ask("Can I still ask?").status == "completed"  # asking is allowed
    rig.refine.discard(rig.id, other)  # and so is discarding: it changes nothing but the chat


def offer_more(rig: RefineRig, proposal: dict[str, Any]) -> str:
    """Another request in the same conversation; returns the id of the proposal it offered."""
    rig.script(reply("Another.", [proposal]))
    rig.ask("And this.")
    return str(rig.proposals()[-1].id)


def test_AIS18_apply_is_refused_while_an_analysis_is_running(rig: RefineRig) -> None:
    pid = offer(rig, prop("reassign_lane", step_id="ST-01", to_lane="Store keeper"))
    put_run(rig, "running")
    with pytest.raises(RefineConflict, match="analysis is running"):
        rig.refine.apply(rig.id, pid)
    state = rig.refine.state(rig.id)
    assert state.can_apply is False and "analysis is running" in (state.cannot_apply_reason or "")


def test_SF6_a_failed_write_of_the_unit_leaves_the_map_and_the_proposal_as_they_were(
    rig: RefineRig, monkeypatch: pytest.MonkeyPatch
) -> None:
    pid = offer(rig, prop("reassign_lane", step_id="ST-01", to_lane="Store keeper"))
    before = rig.snapshot()

    def fail(*args: object, **kwargs: object) -> None:
        raise WriteFailed("units", "disk full", retryable=True)

    monkeypatch.setattr(rig.repository, "update_unit", fail)
    with pytest.raises(WriteFailed):
        rig.refine.apply(rig.id, pid)
    assert rig.snapshot() == before
    assert rig.proposals()[0].status == "pending"


def test_SF6_if_the_conversation_cannot_be_saved_the_change_is_taken_back(
    rig: RefineRig, monkeypatch: pytest.MonkeyPatch
) -> None:
    pid = offer(
        rig,
        prop("remove_flow", from_step_id="ST-02", to_step_id="ST-03", reason="Not ordered here."),
    )
    before = rig.snapshot()

    def fail(*args: object, **kwargs: object) -> None:
        raise WriteFailed(CHAT_FILE, "disk full", retryable=True)

    monkeypatch.setattr(rig.refine._chats, "update", fail)  # noqa: SLF001 - the seam under test
    with pytest.raises(WriteFailed):
        rig.refine.apply(rig.id, pid)
    assert rig.snapshot() == before  # the flow is back
    monkeypatch.undo()
    assert rig.proposals()[0].status == "pending"


def test_SF6_a_refused_apply_changes_no_file(rig: RefineRig) -> None:
    pid = offer(rig, prop("reassign_lane", step_id="ST-01", to_lane="Store keeper"))
    rig.refine.apply(rig.id, pid)
    marker = rig.repository.change_marker(rig.id)
    with pytest.raises(RefineConflict):
        rig.refine.apply(rig.id, pid)
    with pytest.raises(NoSuchProposal):
        rig.refine.undo(rig.id, "p-9")
    assert rig.repository.change_marker(rig.id) == marker


# --- the conversation is stored with the initiative ----------------------------------------


def test_AIS18_the_conversation_is_stored_in_the_initiative_and_survives_a_restart(
    rig: RefineRig, tmp_path: Path
) -> None:
    pid = offer(rig, prop("reassign_lane", step_id="ST-01", to_lane="Store keeper"))
    rig.refine.apply(rig.id, pid)
    path = tmp_path / "data" / "initiatives" / rig.id / "records" / "chat_process.json"
    assert path.is_file()
    again = rig.restart()
    state = again.refine.state(again.id)
    assert [m.role for m in state.messages] == ["user", "assistant"]
    (card,) = [p for m in state.messages for p in m.proposals]
    assert (card.id, card.status, card.can_undo) == ("p-1", "applied", True)
    again.refine.undo(again.id, "p-1")  # Undo works after a restart
    assert extra(again.step("ST-01"))["lane"] == "Borrower"


def test_AIS18_proposal_and_message_numbers_continue_across_requests(rig: RefineRig) -> None:
    rig.script(
        reply("One.", [prop("add_comment", step_id="ST-01", comment="First.")]),
        reply("Two.", [prop("add_comment", step_id="ST-02", comment="Second.")]),
    )
    rig.ask("first")
    rig.ask("second")
    state = rig.refine.state(rig.id)
    assert [m.id for m in state.messages] == ["m-1", "m-2", "m-3", "m-4"]
    assert [p.id for m in state.messages for p in m.proposals] == ["p-1", "p-2"]


def test_AIS18_the_earlier_conversation_is_in_the_next_request(rig: RefineRig) -> None:
    rig.script(reply("First answer."), reply("Second answer."))
    rig.ask("First question.")
    rig.ask("Second question.")
    text = rig.request_text(1)
    assert "Consultant: First question." in text and "Assistant: First answer." in text


# --- the pills (A5) -------------------------------------------------------------------------------


def test_A5_under_v1_the_pills_that_need_add_step_or_add_flow_are_hidden(rig: RefineRig) -> None:
    state = rig.refine.state(rig.id)
    assert state.prompt_version == 1
    assert state.pills == ["Merge duplicate steps", "Check the roles"]
    assert "Suggest missing handovers" not in state.pills


def test_A5_a_table_that_lets_every_operation_pass_shows_every_pill(tmp_path: Path) -> None:
    rig = RefineRig(tmp_path, capabilities={1: ALL_OPERATIONS})  # what a v2 row would say
    assert rig.refine.state(rig.id).pills == [
        "Merge duplicate steps",
        "Check the roles",
        "Suggest missing handovers",
    ]


def test_A5_a_prompt_version_with_no_row_shows_no_pills(tmp_path: Path) -> None:
    rig = RefineRig(tmp_path, capabilities={2: ALL_OPERATIONS})
    assert rig.refine.state(rig.id).pills == []


def test_A5_the_context_never_offers_a_quote_it_does_not_hold(rig: RefineRig) -> None:
    rig.script(reply())
    rig.ask("x")
    assert Q2 in rig.request_text()
