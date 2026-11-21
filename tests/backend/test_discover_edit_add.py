"""Stories: DIS-13 (Add Step: a description, a role, a stage and a reason, optional Comes After and
Flows Into that run left to right), DIS-14 (connect two steps; a flow a person adds), R8 (the six
fields of a flow), R3 (handovers follow a flow change), S-F4 (every unit has its six fields), S-F6
(a change is all or nothing) and REF-09 (the reference's flows through an overlay, loaded data
intact). Everything is synthetic."""

from pathlib import Path

import pytest

from discover.edit_errors import EditConflict, EditRefused
from discover.edit_flows import (
    ALREADY_CONNECTED,
    ORDER_CONNECT,
    ORDER_NEXT,
    ORDER_PREVIOUS,
    REJECTED_STEP,
    SELF_FLOW,
)
from discover.schemas import AddStepBody
from repository.errors import WriteFailed
from repository.models import Unit
from tests.backend.discover_edit_support import (
    active_pairs,
    analysed,
    digest,
    flows,
    reference,
    step_out,
    stored_file,
)
from tests.backend.test_discover_service import Rig

PREVIOUS = "Flows run left to right. The previous step must be in the same or an earlier stage."
NEXT = "Flows run left to right. The next step must be in the same or a later stage."
CONNECT = "Flows run left to right across stages. Pick a step in the same or a later stage."


@pytest.fixture
def rig(tmp_path: Path) -> Rig:
    return analysed(tmp_path)


def body(**fields: object) -> AddStepBody:
    base: dict[str, object] = {
        "label": "Record the item's condition",
        "lane": "LN-02",
        "stage": "STG-02",
        "reason": "The documents do not show who records it",
    }
    return AddStepBody.model_validate({**base, **fields})


def flow_unit(rig: Rig, flow_id: str) -> Unit:
    return rig.repository.get_unit(rig.id, "process_flow", flow_id)


# --- Add Step (DIS-13)


def test_DIS13_the_flow_order_sentences_are_the_prototype_s_exactly() -> None:
    assert (ORDER_PREVIOUS, ORDER_NEXT, ORDER_CONNECT) == (PREVIOUS, NEXT, CONNECT)


def test_DIS13_an_added_step_has_the_shape_the_spec_gives(rig: Rig) -> None:
    details = rig.service.add_step(rig.id, body())
    assert details.id == "ST-05"
    unit = rig.repository.get_unit(rig.id, "process_step", "ST-05")
    assert (unit.kind, unit.origin, unit.provenance, unit.basis) == (
        "process_step",
        "manual",
        "Manual",
        "Added by you",
    )
    assert (unit.confidence, unit.verification, unit.review) == (
        "High",
        "verified_by_human",
        "not_reviewed",
    )
    assert (unit.source_id, unit.location) == ("Not stated in source", "Not stated in source")
    assert unit.model_extra is not None
    assert unit.model_extra["confidence_source"] == "rule"
    assert unit.model_extra["added_reason"] == "The documents do not show who records it"
    assert unit.label == "Record the item's condition"
    assert (details.basis, details.confidence, details.confidence_source) == (
        "Added by You",
        "High",
        "rule",
    )
    assert details.provenance_text == "Added by you, not stated in source"
    assert details.added_by_person is True and details.added_reason is not None
    assert (details.lane_id, details.stage_id) == ("LN-02", "STG-02")
    assert details.evidence == [] and details.checks == [] and details.checks_recorded is False


def test_SF4_an_added_step_carries_all_six_fields_and_never_not_recorded(rig: Rig) -> None:
    rig.service.add_step(rig.id, body(comes_after="ST-01", flows_into="ST-03"))
    for unit in (
        rig.repository.get_unit(rig.id, "process_step", "ST-05"),
        flow_unit(rig, "FL-ST-01-ST-05"),
        flow_unit(rig, "FL-ST-05-ST-03"),
    ):
        six = (
            unit.source_id,
            unit.location,
            unit.basis,
            unit.confidence,
            unit.provenance,
            unit.verification,
        )
        assert all(six) and "Not recorded" not in six
        assert unit.origin == "manual" and unit.provenance == "Manual"


def test_DIS13_the_card_says_added_by_you_not_in_source_and_it_is_outside_the_map(rig: Rig) -> None:
    rig.service.add_step(rig.id, body())
    card = step_out(rig, "ST-05")
    assert card.source_line == "Added by you, not in source" and card.added_by_person is True
    assert card.outside_the_map is True and "Outside the Map" in card.flag_words


def test_DIS13_a_new_id_is_one_more_than_the_highest_and_is_never_reused(rig: Rig) -> None:
    first = rig.service.add_step(rig.id, body()).id
    second = rig.service.add_step(rig.id, body(label="Another step")).id
    rig.service.review_step(rig.id, second, "reject", None)  # a rejected step keeps its id
    third = rig.service.add_step(rig.id, body(label="A third step")).id
    assert (first, second, third) == ("ST-05", "ST-06", "ST-07")


@pytest.mark.parametrize(
    ("fields", "words"),
    [
        ({"label": ""}, "needs a description"),
        ({"label": "   "}, "needs a description"),
        ({"reason": ""}, "needs the reason it is missing"),
        ({"reason": "  "}, "needs the reason it is missing"),
        ({"lane": None}, "Choose the role"),
        ({"stage": None}, "Choose the stage"),
        ({"lane": "LN-99"}, "not one of the roles"),
        ({"stage": "STG-99"}, "not one of the stages"),
    ],
)
def test_DIS13_a_step_without_a_description_or_reason_or_with_a_bad_place_is_refused_whole(
    rig: Rig, fields: dict[str, object], words: str
) -> None:
    with pytest.raises(EditRefused, match=words):
        rig.service.add_step(rig.id, body(**fields))
    assert [unit.id for unit in rig.repository.list_units(rig.id, "process_step")] == [
        "ST-01",
        "ST-02",
        "ST-03",
        "ST-04",
    ]
    assert len(rig.repository.list_units(rig.id, "process_flow")) == 3


def test_DIS13_comes_after_a_later_stage_is_refused_with_the_rule_named(rig: Rig) -> None:
    with pytest.raises(EditRefused) as refused:
        rig.service.add_step(rig.id, body(stage="STG-01", comes_after="ST-02"))
    assert str(refused.value).startswith(PREVIOUS)


def test_DIS13_flows_into_an_earlier_stage_is_refused_with_the_rule_named(rig: Rig) -> None:
    with pytest.raises(EditRefused) as refused:
        rig.service.add_step(rig.id, body(stage="STG-02", flows_into="ST-01"))
    assert str(refused.value).startswith(NEXT)
    assert len(rig.repository.list_units(rig.id, "process_step")) == 4


def test_DIS13_a_step_named_in_comes_after_or_flows_into_must_exist_and_not_be_rejected(
    rig: Rig,
) -> None:
    with pytest.raises(EditRefused, match="The previous step ST-99 was not found"):
        rig.service.add_step(rig.id, body(comes_after="ST-99"))
    with pytest.raises(EditRefused, match="The next step ST-99 was not found"):
        rig.service.add_step(rig.id, body(flows_into="ST-99"))
    with pytest.raises(EditRefused, match=REJECTED_STEP):
        rig.service.add_step(rig.id, body(comes_after="ST-04"))


def test_DIS13_a_step_is_added_with_its_flows_and_the_handovers_follow(rig: Rig) -> None:
    rig.service.add_step(rig.id, body(comes_after="ST-01", flows_into="ST-03"))
    assert {("ST-01", "ST-05"), ("ST-05", "ST-03")} <= active_pairs(rig)
    added = [f for f in flows(rig) if f.kind == "added"]
    assert [(f.from_id, f.to_id) for f in added] == [("ST-01", "ST-05"), ("ST-05", "ST-03")]
    details = rig.service.step_details(rig.id, "ST-05")
    assert [chip.step_id for chip in details.flow_from] == ["ST-01"]
    assert [(chip.step_id, chip.added_by_you) for chip in details.flow_to] == [("ST-03", True)]
    assert flow_unit(rig, "FL-ST-01-ST-05").model_extra["added_reason"] is not None  # type: ignore[index]
    state = rig.service.state(rig.id).findings
    assert state is not None
    assert ("ST-01", "ST-05") in {(h.from_step, h.to_step) for h in state.handovers}


def test_SF6_a_failed_second_write_leaves_the_first_undone(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = rig.repository.replace_units

    def failing(initiative_id: str, kind: str, units: object) -> None:
        if kind == "process_flow":
            raise WriteFailed("units/process_flow.json", "the disk is full", retryable=False)
        real(initiative_id, kind, units)  # type: ignore[arg-type]

    monkeypatch.setattr(rig.repository, "replace_units", failing)
    with pytest.raises(WriteFailed):
        rig.service.add_step(rig.id, body(comes_after="ST-01"))
    monkeypatch.undo()
    assert [unit.id for unit in rig.repository.list_units(rig.id, "process_step")] == [
        "ST-01",
        "ST-02",
        "ST-03",
        "ST-04",
    ]
    assert len(rig.repository.list_units(rig.id, "process_flow")) == 3
    assert rig.service.add_step(rig.id, body()).id == "ST-05"  # the failed attempt used no id


# --- connect (DIS-14, R8)


def test_R8_a_connection_is_a_manual_flow_with_all_six_fields_and_none_not_recorded(
    rig: Rig,
) -> None:
    rig.service.connect_steps(rig.id, "ST-01", "ST-03")
    unit = flow_unit(rig, "FL-ST-01-ST-03")
    assert unit.kind == "process_flow" and unit.origin == "manual"
    assert (unit.provenance, unit.basis, unit.confidence) == ("Manual", "Added by you", "High")
    assert (unit.source_id, unit.location) == ("Not stated in source", "Not stated in source")
    assert unit.verification == "verified_by_human"
    assert unit.model_extra is not None and unit.model_extra["confidence_source"] == "rule"
    out = next(f for f in flows(rig) if (f.from_id, f.to_id) == ("ST-01", "ST-03"))
    assert out.kind == "added" and out.removed is False
    assert "Not recorded" not in (out.basis, out.confidence, out.provenance, out.verification)


def test_DIS14_a_connection_that_runs_right_to_left_is_refused_with_the_rule(rig: Rig) -> None:
    with pytest.raises(EditRefused) as refused:
        rig.service.connect_steps(rig.id, "ST-02", "ST-01")
    assert str(refused.value).startswith(CONNECT)
    assert ("ST-02", "ST-01") not in active_pairs(rig)


def test_DIS14_a_duplicate_self_rejected_unknown_and_cross_variant_connection_is_refused(
    rig: Rig,
) -> None:
    with pytest.raises(EditConflict, match=ALREADY_CONNECTED):
        rig.service.connect_steps(rig.id, "ST-01", "ST-02")
    with pytest.raises(EditRefused, match=SELF_FLOW):
        rig.service.connect_steps(rig.id, "ST-01", "ST-01")
    with pytest.raises(EditRefused, match=REJECTED_STEP):
        rig.service.connect_steps(rig.id, "ST-01", "ST-04")
    with pytest.raises(EditRefused, match="Choose a step that exists"):
        rig.service.connect_steps(rig.id, "ST-01", "ST-99")
    rig.repository.update_unit(
        rig.id,
        "process_step",
        "ST-03",
        lambda u: Unit.from_json({**u.to_json(), "variant": "CW"}),
    )
    with pytest.raises(EditRefused, match="different variants"):
        rig.service.connect_steps(rig.id, "ST-01", "ST-03")
    assert len(rig.repository.list_units(rig.id, "process_flow")) == 3


def test_DIS14_a_stage_that_is_not_stated_cannot_be_compared_so_it_is_not_refused(
    rig: Rig,
) -> None:
    rig.repository.update_unit(
        rig.id,
        "process_step",
        "ST-01",
        lambda u: Unit.from_json({**u.to_json(), "stage_id": None}),
    )
    rig.service.connect_steps(rig.id, "ST-02", "ST-01")
    assert ("ST-02", "ST-01") in active_pairs(rig)


# --- remove (DIS-14, R8)


def test_DIS14_removing_a_stated_flow_needs_a_reason_and_it_is_kept_in_history(rig: Rig) -> None:
    for reason in (None, "", "  "):
        with pytest.raises(EditRefused, match="needs a reason"):
            rig.service.disconnect_steps(rig.id, "ST-01", "ST-02", reason)
    assert ("ST-01", "ST-02") in active_pairs(rig)
    rig.service.disconnect_steps(rig.id, "ST-01", "ST-02", "The hand-off is not in the procedure")
    unit = flow_unit(rig, "FL-ST-01-ST-02")
    assert unit.model_extra is not None and unit.model_extra["removed"] is True
    entry = unit.history[-1]
    assert (entry.action, entry.actor, entry.note) == (
        "edit",
        "local",
        "The hand-off is not in the procedure",
    )
    assert entry.before == {"removed": None}
    drawn = next(f for f in flows(rig) if (f.from_id, f.to_id) == ("ST-01", "ST-02"))
    assert drawn.removed is True and ("ST-01", "ST-02") not in active_pairs(rig)


def test_R3_the_handovers_are_recomputed_when_a_flow_is_removed_or_added(rig: Rig) -> None:
    state = rig.service.state(rig.id).findings
    assert state is not None and [(h.id, h.from_step) for h in state.handovers] == [
        ("H1", "ST-01"),
        ("H2", "ST-02"),
    ]
    rig.service.disconnect_steps(rig.id, "ST-01", "ST-02", "Not in the procedure")
    state = rig.service.state(rig.id).findings
    assert state is not None and [(h.id, h.from_step) for h in state.handovers] == [("H1", "ST-02")]
    assert step_out(rig, "ST-02").handover == "H1" and step_out(rig, "ST-01").handover is None
    rig.service.connect_steps(rig.id, "ST-01", "ST-02")  # the pair again: a new manual flow
    assert flow_unit(rig, "FL-ST-01-ST-02-M2").model_extra["flow_kind"] == "added"  # type: ignore[index]
    state = rig.service.state(rig.id).findings
    assert state is not None and [h.from_step for h in state.handovers] == ["ST-01", "ST-02"]


def test_DIS14_removing_a_flow_the_person_added_needs_no_reason_and_keeps_the_unit_as_removed(
    rig: Rig,
) -> None:
    rig.service.connect_steps(rig.id, "ST-01", "ST-03")
    rig.service.disconnect_steps(rig.id, "ST-01", "ST-03", None)
    assert ("ST-01", "ST-03") not in active_pairs(rig)
    # M5 review, finding 11: the unit stays, marked removed, with its history.
    kept = flow_unit(rig, "FL-ST-01-ST-03")
    assert kept.model_extra is not None and kept.model_extra["removed"] is True
    assert kept.model_extra["flow_kind"] == "added"
    (entry,) = kept.history
    assert (entry.action, entry.actor) == ("edit", "local")
    assert entry.note == "Taken away by the person who added it."
    drawn = next(f for f in flows(rig) if (f.from_id, f.to_id) == ("ST-01", "ST-03"))
    assert drawn.removed is True


def test_DIS14_removing_a_flow_that_is_not_there_is_refused(rig: Rig) -> None:
    with pytest.raises(EditRefused, match="not connected"):
        rig.service.disconnect_steps(rig.id, "ST-01", "ST-03", "r")


# --- the reference initiative (REF-09)


def test_REF09_a_reference_flow_is_removed_through_an_overlay_and_the_loaded_data_is_intact(
    rig: Rig, tmp_path: Path
) -> None:
    ref = reference(rig)
    names = [
        "units/process_step.json",
        "units/evidence_unit.json",
        "units/open_item.json",
        "records/stages.json",
        "records/lanes.json",
        "records/handovers.json",
        "records/control_paths.json",
        "records/sources.json",
        "records/page_coverage.json",
    ]
    before = {name: digest(stored_file(tmp_path, ref, name)) for name in names}
    assert ("CW-01", "CW-02") in active_pairs(rig, ref)
    with pytest.raises(EditRefused, match="needs a reason"):
        rig.service.disconnect_steps(ref, "CW-01", "CW-02", None)
    rig.service.disconnect_steps(ref, "CW-01", "CW-02", "The deck shows it by mistake")
    assert ("CW-01", "CW-02") not in active_pairs(rig, ref)
    assert [f.removed for f in flows(rig, ref)] == [True]  # still listed, no longer drawn
    assert {name: digest(stored_file(tmp_path, ref, name)) for name in names} == before
    (overlay,) = rig.repository.list_units(ref, "process_flow")
    assert overlay.model_extra is not None and overlay.model_extra["removes"] == "CW-01>CW-02"
    assert (overlay.origin, overlay.provenance, overlay.basis) == (
        "manual",
        "Manual",
        "Added by you",
    )
    assert overlay.history[-1].note == "The deck shows it by mistake"
    state = rig.service.state(ref).findings
    assert state is not None and state.handovers == []


def test_REF09_a_flow_added_to_the_reference_is_a_stored_unit_the_adapter_reads(
    rig: Rig, tmp_path: Path
) -> None:
    ref = reference(rig)
    step_file = digest(stored_file(tmp_path, ref, "units/process_step.json"))
    new = rig.service.add_step(
        ref,
        AddStepBody(
            label="An added reference step",
            lane="RA",
            stage="S2",
            comes_after="CW-01",
            reason="Not in the deck",
        ),
    )
    assert new.id == "ST-01" and new.variant == "CW"
    assert ("CW-01", "ST-01") in active_pairs(rig, ref)
    rig.service.connect_steps(ref, "ST-01", "CW-02")
    assert ("ST-01", "CW-02") in active_pairs(rig, ref)
    out = next(f for f in flows(rig, ref) if (f.from_id, f.to_id) == ("ST-01", "CW-02"))
    assert out.kind == "added" and out.basis == "Added by you"
    assert digest(stored_file(tmp_path, ref, "units/process_step.json")) != step_file  # a new unit
    original = rig.repository.get_unit(ref, "process_step", "CW-01")
    assert original.history == [] and original.origin == "reference_import"
    rig.service.disconnect_steps(ref, "ST-01", "CW-02", None)  # added by the person: no reason
    assert ("ST-01", "CW-02") not in active_pairs(rig, ref)


def test_REF09_a_step_added_to_the_reference_must_say_its_variant(rig: Rig) -> None:
    ref = reference(rig)
    with pytest.raises(EditRefused, match="Choose the variant"):
        rig.service.add_step(
            ref, AddStepBody(label="x", lane="RA", stage="S2", reason="r", variant=None)
        )
    ok = rig.service.add_step(
        ref, AddStepBody(label="x", lane="RA", stage="S2", reason="r", variant="CW")
    )
    assert ok.variant == "CW"
