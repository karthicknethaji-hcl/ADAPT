"""Stories: D3 (the Process Map after a change), S-F5 and FND-11 (review: Accept, Edit, Reject,
Restore, Reset, Comment, with history and a reason), DIS-16 to DIS-18 (the review of a step, its
edit and its comments), DIS-19 (Needs Review follows the review) and REF-09 (the reference's loaded
data is reviewed in place, with the original in history). Everything is synthetic."""

from pathlib import Path

import pytest

from discover.edit_errors import EditConflict, EditRefused, NoSuchStep
from discover.schemas import StepEditBody
from repository.models import Unit
from tests.backend.discover_edit_support import (
    IMAGE_STEP,
    VERIFIER_REJECTED,
    analysed,
    digest,
    reference,
    step_out,
    stored_file,
)
from tests.backend.test_discover_service import Rig


@pytest.fixture
def rig(tmp_path: Path) -> Rig:
    return analysed(tmp_path)


def stored_step(rig: Rig, step_id: str) -> Unit:
    return rig.repository.get_unit(rig.id, "process_step", step_id)


# --- accept, reject, restore, reset (S-F5, FND-11, DIS-16)


def test_SF5_accept_marks_the_step_reviewed_by_local_with_one_history_entry(rig: Rig) -> None:
    details = rig.service.review_step(rig.id, "ST-01", "accept", None)
    assert details.review == "accepted" and details.review_label == "Accepted"
    assert details.provenance_text == "Automated, accepted by you"
    unit = stored_step(rig, "ST-01")
    assert unit.reviewed_by == "local" and unit.reviewed_at is not None
    assert [(h.action, h.actor) for h in unit.history] == [("accept", "local")]


def test_DIS19_needs_review_follows_the_review_of_a_flagged_step(rig: Rig) -> None:
    before = rig.service.state(rig.id).findings
    assert before is not None and before.needs_review == 2  # ST-02 is image-read, ST-03 is outside
    assert step_out(rig, IMAGE_STEP).needs_review is True
    rig.service.review_step(rig.id, IMAGE_STEP, "accept", None)
    after = rig.service.state(rig.id).findings
    assert after is not None and after.needs_review == 1
    assert step_out(rig, IMAGE_STEP).needs_review is False  # still flagged, no longer needs review
    assert step_out(rig, IMAGE_STEP).flag_words == ["Image Page to Check"]


def test_SF5_a_second_accept_is_refused_in_plain_words_and_changes_nothing(rig: Rig) -> None:
    rig.service.review_step(rig.id, "ST-01", "accept", None)
    with pytest.raises(EditConflict, match="already accepted"):
        rig.service.review_step(rig.id, "ST-01", "accept", None)
    assert len(stored_step(rig, "ST-01").history) == 1


def test_DIS16_a_rejected_step_stays_visible_and_stops_counting_toward_handovers(rig: Rig) -> None:
    findings = rig.service.state(rig.id).findings
    assert findings is not None and [h.from_step for h in findings.handovers] == ["ST-01", "ST-02"]
    details = rig.service.review_step(rig.id, "ST-02", "reject", "A synthetic reason")
    assert details.review == "rejected" and details.provenance_text == "Rejected by you"
    after = rig.service.state(rig.id).findings
    assert after is not None
    shown = next(s for s in after.steps if s.id == "ST-02")
    assert shown.rejected is True and shown.needs_review is False and shown.handover is None
    assert after.handovers == []  # both handovers ended at the rejected step
    assert [entry.note for entry in stored_step(rig, "ST-02").history] == ["A synthetic reason"]


def test_DIS16_restore_brings_a_rejected_step_back_to_the_state_it_had(rig: Rig) -> None:
    rig.service.review_step(rig.id, "ST-01", "accept", None)
    rig.service.review_step(rig.id, "ST-01", "reject", None)
    details = rig.service.review_step(rig.id, "ST-01", "restore", None)
    assert details.review == "accepted" and details.can_restore is False
    assert [h.action for h in stored_step(rig, "ST-01").history] == ["accept", "reject", "restore"]
    rig.service.review_step(rig.id, "ST-03", "reject", None)
    assert rig.service.review_step(rig.id, "ST-03", "restore", None).review == "not_reviewed"


def test_DIS16_restore_on_a_step_that_is_not_rejected_is_refused(rig: Rig) -> None:
    with pytest.raises(EditConflict, match="not rejected"):
        rig.service.review_step(rig.id, "ST-01", "restore", None)


def test_SF5_reset_returns_the_review_to_not_reviewed_and_keeps_the_history(rig: Rig) -> None:
    rig.service.review_step(rig.id, "ST-01", "accept", None)
    details = rig.service.review_step(rig.id, "ST-01", "reset", None)
    assert details.review == "not_reviewed" and details.can_reset is False
    unit = stored_step(rig, "ST-01")
    assert unit.reviewed_by is None
    assert [h.action for h in unit.history] == ["accept", "reset"]
    with pytest.raises(EditConflict, match="has not been reviewed"):
        rig.service.review_step(rig.id, "ST-01", "reset", None)


def test_DIS16_a_step_a_verifier_rejected_can_be_neither_accepted_nor_edited_nor_restored(
    rig: Rig,
) -> None:
    details = rig.service.step_details(rig.id, VERIFIER_REJECTED)
    assert details.rejected_by_check is True and details.review == "rejected"
    assert (details.can_accept, details.can_edit, details.can_restore) == (False, False, False)
    assert details.provenance_text == "Automated, rejected by a check"
    with pytest.raises(EditConflict, match="verifier rejected"):
        rig.service.review_step(rig.id, VERIFIER_REJECTED, "accept", None)
    with pytest.raises(EditConflict, match="verifier rejected"):
        rig.service.review_step(rig.id, VERIFIER_REJECTED, "restore", None)
    with pytest.raises(EditConflict, match="verifier rejected"):
        rig.service.edit_step(rig.id, VERIFIER_REJECTED, StepEditBody(label="x", reason="y"))
    assert stored_step(rig, VERIFIER_REJECTED).history == []


# --- edit (DIS-16, FND-11, V10)


def test_FND11_an_edit_needs_a_reason_and_changes_nothing_without_one(rig: Rig) -> None:
    for reason in ("", "   "):
        with pytest.raises(EditRefused, match="reason is required"):
            rig.service.edit_step(rig.id, "ST-01", StepEditBody(label="A new label", reason=reason))
    assert stored_step(rig, "ST-01").label == "Step ST-01"


def test_FND11_an_edit_keeps_the_original_in_history_and_says_edited_by_you(rig: Rig) -> None:
    details = rig.service.edit_step(
        rig.id, "ST-01", StepEditBody(label="  A corrected   label ", reason="Typo in the quote")
    )
    assert details.label == "A corrected label"
    assert details.original_label == "Step ST-01" and details.edit_reason == "Typo in the quote"
    assert details.review == "edited" and details.provenance_text == "Edited by you"
    entry = stored_step(rig, "ST-01").history[-1]
    assert entry.action == "edit" and entry.before == {"label": "Step ST-01"}
    assert step_out(rig, "ST-01").edited is True


def test_DIS16_the_role_and_stage_are_changed_to_one_of_the_data_s_and_the_original_kept(
    rig: Rig,
) -> None:
    details = rig.service.edit_step(
        rig.id, "ST-01", StepEditBody(lane="LN-02", stage="STG-02", reason="Wrong column")
    )
    assert (details.lane, details.lane_id) == ("Role 2", "LN-02")
    assert (details.stage, details.stage_id) == ("Stage 2", "STG-02")
    stored = stored_step(rig, "ST-01")
    # The seeded step stores ids only, so the earlier names are recorded as not there.
    assert stored.history[-1].before == {
        "lane": None,
        "lane_id": "LN-01",
        "stage": None,
        "stage_id": "STG-01",
    }
    shown = step_out(rig, "ST-01")
    assert (shown.lane_id, shown.stage_id) == ("LN-02", "STG-02")


def test_DIS16_a_role_or_stage_outside_the_data_is_refused_and_not_stated_is_accepted(
    rig: Rig,
) -> None:
    with pytest.raises(EditRefused, match="not one of the roles"):
        rig.service.edit_step(rig.id, "ST-01", StepEditBody(lane="LN-99", reason="r"))
    with pytest.raises(EditRefused, match="not one of the stages"):
        rig.service.edit_step(rig.id, "ST-01", StepEditBody(stage="Stage 9", reason="r"))
    details = rig.service.edit_step(
        rig.id, "ST-01", StepEditBody(lane="Not stated in source", stage=None, reason="Unclear")
    )
    assert details.lane == "Not stated in source" and details.lane_id is None
    assert details.stage == "Not stated in source" and details.stage_id is None


def test_DIS16_a_field_left_out_is_not_changed_and_an_edit_that_changes_nothing_is_refused(
    rig: Rig,
) -> None:
    with pytest.raises(EditConflict, match="nothing would change"):
        rig.service.edit_step(rig.id, "ST-01", StepEditBody(label="Step ST-01", reason="r"))
    details = rig.service.edit_step(rig.id, "ST-01", StepEditBody(label="Other", reason="r"))
    assert (details.lane_id, details.stage_id) == ("LN-01", "STG-01")
    with pytest.raises(EditRefused, match="needs a description"):
        rig.service.edit_step(rig.id, "ST-01", StepEditBody(label="  ", reason="r"))


def test_V10_a_control_point_answer_needs_a_reason_and_reads_as_set_by_you(rig: Rig) -> None:
    assert rig.service.step_details(rig.id, "ST-01").control_point.value is False
    details = rig.service.edit_step(
        rig.id, "ST-01", StepEditBody(control_point=True, reason="The step checks the item")
    )
    point = details.control_point
    assert (point.value, point.set_by_person, point.reason) == (
        True,
        True,
        "The step checks the item",
    )
    findings = rig.service.state(rig.id).findings
    assert findings is not None
    listed = {c.step_id: c.via for c in findings.control_points}
    assert listed == {"ST-01": "person", "ST-02": "model"}
    assert step_out(rig, "ST-01").source_line.startswith("Control. ")
    with pytest.raises(EditRefused, match="reason is required"):
        rig.service.edit_step(rig.id, "ST-03", StepEditBody(control_point=True, reason=" "))


def test_V10_a_person_s_no_removes_a_step_the_model_proposed_as_a_control_point(rig: Rig) -> None:
    rig.service.edit_step(rig.id, "ST-02", StepEditBody(control_point=False, reason="Not a check"))
    findings = rig.service.state(rig.id).findings
    assert findings is not None and findings.control_points == []
    assert step_out(rig, "ST-02").is_control is False


# --- comments (DIS-18)


def test_DIS18_a_comment_is_saved_with_the_step_and_changes_nothing_else(rig: Rig) -> None:
    details = rig.service.comment_step(rig.id, "ST-01", "  Ask the store keeper  ")
    assert [(c.actor, c.text) for c in details.comments] == [("local", "Ask the store keeper")]
    assert details.review == "not_reviewed" and details.label == "Step ST-01"
    assert stored_step(rig, "ST-01").history[-1].action == "comment"
    with pytest.raises(EditRefused, match="comment cannot be empty"):
        rig.service.comment_step(rig.id, "ST-01", "   ")


def test_DIS18_a_step_that_does_not_exist_is_refused_by_every_action(rig: Rig) -> None:
    with pytest.raises(NoSuchStep):
        rig.service.step_details(rig.id, "ST-99")
    with pytest.raises(NoSuchStep):
        rig.service.review_step(rig.id, "ST-99", "accept", None)
    with pytest.raises(NoSuchStep):
        rig.service.comment_step(rig.id, "ST-99", "x")
    with pytest.raises(NoSuchStep):
        rig.service.edit_step(rig.id, "ST-99", StepEditBody(label="x", reason="y"))


def test_DIS16_nothing_can_be_changed_while_an_analysis_runs_or_before_there_is_a_map(
    rig: Rig, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(rig.runs, "has_active_run", lambda _id: True)
    with pytest.raises(EditConflict, match="analysis is running"):
        rig.service.review_step(rig.id, "ST-01", "accept", None)
    monkeypatch.undo()
    empty = Rig(tmp_path / "other")
    with pytest.raises(EditConflict, match="no process map"):
        empty.service.review_step(empty.id, "ST-01", "accept", None)


# --- the reference initiative is reviewed in place (REF-09)


def test_REF09_a_reference_step_is_reviewed_in_place_and_nothing_else_is_rewritten(
    rig: Rig, tmp_path: Path
) -> None:
    ref = reference(rig)
    unrecorded = {
        "provenance": "Not recorded",
        "basis": "Not recorded",
        "confidence": "Not recorded",
    }
    for step_id in (
        "CW-01",
        "CW-02",
    ):  # as the loader stores them: the file states none of the three
        rig.repository.update_unit(
            ref, "process_step", step_id, lambda u: Unit.from_json({**u.to_json(), **unrecorded})
        )
    names = [
        "units/process_step.json",
        "units/evidence_unit.json",
        "units/open_item.json",
        "records/stages.json",
        "records/lanes.json",
        "records/handovers.json",
        "records/control_paths.json",
        "records/sources.json",
    ]
    before = {name: digest(stored_file(tmp_path, ref, name)) for name in names}
    details = rig.service.review_step(ref, "CW-01", "accept", None)
    assert details.review == "accepted" and details.provenance_text == "Accepted by you"
    details = rig.service.edit_step(
        ref, "CW-01", StepEditBody(label="A corrected label", lane="PIS", reason="Wrong lane")
    )
    assert details.original_label == "Synthetic label CW-01"
    after = {name: digest(stored_file(tmp_path, ref, name)) for name in names}
    changed = {name for name in names if before[name] != after[name]}
    assert changed == {"units/process_step.json"}  # only the reviewed step's file, nothing else
    unit = rig.repository.get_unit(ref, "process_step", "CW-01")
    assert unit.origin == "reference_import" and unit.history[-1].before == {
        "label": "Synthetic label CW-01",
        "lane": "RA",
    }
    other = rig.repository.get_unit(ref, "process_step", "CW-02")
    assert other.history == [] and other.label == "Synthetic label CW-02"
    assert step_out(rig, "CW-01", ref).lane_id == "PIS"


def test_REF09_a_reference_steps_control_point_answer_is_a_person_s_and_overrides(
    rig: Rig,
) -> None:
    ref = reference(rig)
    details = rig.service.edit_step(
        ref, "CW-02", StepEditBody(control_point=True, reason="Checks the permit")
    )
    assert details.control_point.value is True and details.control_point.set_by_person is True
    state = rig.service.state(ref).findings
    assert state is not None
    assert [(c.step_id, c.via) for c in state.control_points if c.step_id == "CW-02"] == [
        ("CW-02", "person")
    ]
