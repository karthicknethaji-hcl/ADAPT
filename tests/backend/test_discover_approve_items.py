"""Stories: S-F5 and FND-11 (an edit needs a reason, keeps the original and is refused while the
baseline is frozen), D3 (the Not Supplied items of the Process Map state) and DIS-37 (frozen means
frozen for the dispositions too). Spec 05 DIS-07. Everything is synthetic; no test here reaches the
network."""

from pathlib import Path

import pytest

from discover import dispositions
from discover.edit_errors import EditConflict, EditRefused
from discover.schemas import DispositionBody
from discover.service import DiscoverService
from tests.backend.discover_edit_support import analysed, reference
from tests.backend.test_discover_service import Rig, make_reference, seed_analysis

FROZEN_SENTENCE = (
    "Process Map baseline approved. Version 0.1 is frozen. Open version 0.2 to change it."
)


def body(disposition: str = "Decide", reason: str = "The owner decides") -> DispositionBody:
    return DispositionBody.model_validate({"disposition": disposition, "reason": reason})


# --- a live item ----------------------------------------------------------------------------------


def test_S_F5_an_unchanged_item_reads_proposed_by_the_model_and_nothing_else(
    tmp_path: Path,
) -> None:
    rig = analysed(tmp_path)
    shown = rig.state().mentioned_not_supplied
    assert shown is not None
    (one,) = shown
    assert (one.disposition, one.disposition_is_proposal) == ("Needed", True)
    assert one.proposed_by_model is True and one.changed_by_you is False and one.original is None
    assert one.provenance_text == "Proposed by the model"
    assert one.history == []
    # The wording the screen already had is unchanged.
    assert one.provenance_wording == "Proposed by the model, checked by script"


def test_S_F5_changing_the_disposition_keeps_the_reason_and_the_original(tmp_path: Path) -> None:
    rig = analysed(tmp_path)
    changed = rig.service.edit_item(rig.id, "NS-01", body("Decide", "  The owner   decides "))
    assert (changed.disposition, changed.disposition_is_proposal) == ("Decide", False)
    assert changed.original == "Needed" and changed.changed_by_you is True
    assert changed.proposed_by_model is True
    assert changed.provenance_text == "Proposed by the model, changed by you"
    (entry,) = changed.history
    assert (entry.actor, entry.from_disposition, entry.to_disposition) == (
        "local",
        "Needed",
        "Decide",
    )
    assert entry.reason == "The owner decides" and entry.at
    # The same in the state, after a restart of the service (it is stored).
    again = DiscoverService(
        rig.repository, rig.runs, switch_on=False, allow_list_path=rig.service._allow_list_path
    )
    stored = again.state(rig.id).mentioned_not_supplied
    assert (
        stored is not None and stored[0].disposition == "Decide" and stored[0].original == "Needed"
    )
    record = rig.store.read_open_items(rig.id).items[0]
    assert record.disposition_proposal == "Needed"  # the model's proposal is never overwritten


def test_S_F5_a_second_change_is_kept_after_the_first(tmp_path: Path) -> None:
    rig = analysed(tmp_path)
    rig.service.edit_item(rig.id, "NS-01", body("Decide", "First"))
    changed = rig.service.edit_item(rig.id, "NS-01", body("Needed", "Second"))
    assert changed.disposition == "Needed" and changed.original == "Needed"
    assert [(e.from_disposition, e.to_disposition, e.reason) for e in changed.history] == [
        ("Needed", "Decide", "First"),
        ("Decide", "Needed", "Second"),
    ]
    assert changed.provenance_text == "Proposed by the model, changed by you"


def test_S_F5_an_edit_without_a_reason_is_refused_and_changes_nothing(tmp_path: Path) -> None:
    rig = analysed(tmp_path)
    before = rig.repository.change_marker(rig.id)
    for reason in ("", "   "):
        with pytest.raises(EditRefused) as refused:
            rig.service.edit_item(rig.id, "NS-01", body("Decide", reason))
        assert str(refused.value) == dispositions.NO_REASON
    assert rig.repository.change_marker(rig.id) == before


def test_S_F5_a_change_to_what_it_already_is_is_refused(tmp_path: Path) -> None:
    rig = analysed(tmp_path)
    with pytest.raises(EditConflict, match="already Needed"):
        rig.service.edit_item(rig.id, "NS-01", body("Needed", "No change"))
    assert rig.store.read_open_items(rig.id).items[0].edits == []


def test_D3_only_a_not_supplied_item_can_be_changed(tmp_path: Path) -> None:
    rig = analysed(tmp_path)
    for missing in ("NS-99", "../x", "OM-ST-03"):
        with pytest.raises(dispositions.NoSuchItem, match="no Not Supplied item"):
            rig.service.edit_item(rig.id, missing, body())


def test_D3_items_cannot_be_changed_before_the_analysis_found_them(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    rig.add()
    seed_analysis(rig, completed=("assembled",))
    with pytest.raises(EditConflict, match="not been checked for Not Supplied items yet"):
        rig.service.edit_item(rig.id, "NS-01", body())


def test_FND11_a_change_is_refused_while_an_analysis_is_running(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rig = analysed(tmp_path)
    monkeypatch.setattr(rig.runs, "has_active_run", lambda _id: True)
    with pytest.raises(EditConflict, match="analysis is running"):
        rig.service.edit_item(rig.id, "NS-01", body())


def test_DIS37_a_change_is_refused_while_the_baseline_is_frozen_and_allowed_in_the_draft(
    tmp_path: Path,
) -> None:
    rig = analysed(tmp_path)
    rig.confirm_baseline()
    rig.service.check_page(rig.id, "S1", 1, confirm=True)
    rig.service.approve_baseline(rig.id)
    with pytest.raises(EditConflict) as refused:
        rig.service.edit_item(rig.id, "NS-01", body())
    assert str(refused.value) == FROZEN_SENTENCE
    shown = rig.state().mentioned_not_supplied
    assert shown is not None and shown[0].disposition == "Needed"
    rig.service.open_next_version(rig.id)
    assert rig.service.edit_item(rig.id, "NS-01", body()).disposition == "Decide"


# --- the reference initiative (REF-09) ------------------------------------------------------------


def test_REF09_a_reference_item_is_shown_as_recorded_and_not_proposed_by_the_model(
    tmp_path: Path,
) -> None:
    rig = Rig(tmp_path)
    ref = reference(rig)
    shown = rig.service.state(ref).mentioned_not_supplied
    assert shown is not None
    (one,) = shown
    assert (one.id, one.disposition, one.provenance) == ("NS-1", "Needed", "Not recorded")
    assert one.proposed_by_model is False and one.changed_by_you is False and one.original is None
    assert one.provenance_text == "Not recorded" and one.history == []


def test_REF09_a_reference_item_is_changed_through_the_review_edit_and_keeps_the_recorded_value(
    tmp_path: Path,
) -> None:
    rig = Rig(tmp_path)
    ref = reference(rig)
    changed = rig.service.edit_item(ref, "NS-1", body("Decide", "Settled in the workshop"))
    assert (changed.disposition, changed.original) == ("Decide", "Needed")
    assert changed.changed_by_you is True and changed.provenance_text == "Edited by you"
    assert changed.proposed_by_model is False
    (entry,) = changed.history
    assert (entry.from_disposition, entry.to_disposition, entry.reason) == (
        "Needed",
        "Decide",
        "Settled in the workshop",
    )
    unit = next(u for u in rig.repository.list_units(ref, "open_item") if u.id == "NS-1")
    assert unit.history[0].before == {"disposition": "Needed"}  # the recorded value is kept
    assert unit.review == "edited"
    state = rig.service.state(ref).mentioned_not_supplied
    assert state is not None and state[0].disposition == "Decide"


def test_REF09_a_recorded_disposition_outside_needed_and_decide_is_shown_and_can_be_changed(
    tmp_path: Path,
) -> None:
    rig = Rig(tmp_path)
    ref = make_reference(rig.repository)
    unit = next(u for u in rig.repository.list_units(ref, "open_item") if u.id == "NS-1")
    rig.repository.update_unit(
        ref,
        "open_item",
        "NS-1",
        lambda _u: unit.model_copy(update={"disposition": "Needed if CSE in scope"}),
    )
    shown = rig.service.state(ref).mentioned_not_supplied
    assert shown is not None and shown[0].disposition == "Needed if CSE in scope"
    changed = rig.service.edit_item(ref, "NS-1", body("Needed", "Confined space is in scope"))
    assert changed.disposition == "Needed" and changed.original == "Needed if CSE in scope"


def test_REF09_only_a_not_supplied_reference_item_can_be_changed_and_a_reason_is_needed(
    tmp_path: Path,
) -> None:
    rig = Rig(tmp_path)
    ref = reference(rig)
    with pytest.raises(dispositions.NoSuchItem):
        rig.service.edit_item(ref, "DF-1", body())  # a Difference, not a Not Supplied item
    with pytest.raises(EditRefused):
        rig.service.edit_item(ref, "NS-1", body("Decide", " "))
    with pytest.raises(EditConflict, match="already Needed"):
        rig.service.edit_item(ref, "NS-1", body("Needed", "No change"))
    unit = next(u for u in rig.repository.list_units(ref, "open_item") if u.id == "NS-1")
    assert unit.history == [] and unit.review == "not_reviewed"


def test_REF09_a_reference_item_change_is_refused_once_the_reference_is_approved(
    tmp_path: Path,
) -> None:
    rig = Rig(tmp_path)
    ref = reference(rig)
    rig.service.approve_baseline(ref)
    with pytest.raises(EditConflict) as refused:
        rig.service.edit_item(ref, "NS-1", body())
    assert str(refused.value) == FROZEN_SENTENCE
