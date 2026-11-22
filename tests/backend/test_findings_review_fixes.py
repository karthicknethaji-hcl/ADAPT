"""Stories D4, D6 (spec 05 DIS-17, DIS-25, DIS-28, DIS-31 to DIS-34, DIS-42, DIS-43; FND-06,
FND-11): the cases the M6a review found, each written to fail without its fix. Synthetic data
only."""

from pathlib import Path

import pytest

from discover import coverage_read
from discover.edit_errors import EditConflict
from discover.stores import KIND_EVIDENCE
from discover.views import ComputedItem, StepView
from frame.models import CapabilityNode, NodeSource
from repository.models import Unit
from tests.backend.findings_support import Rig


def _node(node_id: str, level: int, parent: str | None, name: str) -> CapabilityNode:
    return CapabilityNode.model_validate(
        {
            "id": node_id,
            "level": level,
            "name": name,
            "parent_id": parent,
            "why": None,
            "status": "supplied",
            "origin": "supplied",
            "basis": "Stated",
            "provenance": "Manual",
            "verification": "Not recorded",
            "source": NodeSource(kind="reference", ref="x"),
        }
    )


NODES = [
    _node("1", 1, None, "Root"),
    _node("1.1", 2, "1", "Group"),
    _node("1.1.1", 3, "1.1", "Placed"),
    _node("1.1.2", 3, "1.1", "Empty"),
]
AS_IS = frozenset({"S1"})


def _evidence(unit_id: str, l3: str | None) -> Unit:
    return Unit.from_json(
        {
            "id": unit_id,
            "kind": "evidence_unit",
            "label": "q",
            "source_id": "S1",
            "location": "p. 1",
            "excerpt": "quote",
            "basis": "Stated",
            "confidence": "High",
            "provenance": "Automated",
            "verification": "verified",
            "review": "not_reviewed",
            "phase": "discover",
            "version": 1,
            "links": [],
            "flags": [],
            "created_by": "t",
            "origin": "live",
            "reviewed_by": None,
            "reviewed_at": None,
            "history": [],
            "placement": {"l3_id": l3, "l4_ids": []},
        }
    )


def _step(step_id: str, units: tuple[str, ...] | None, review: str = "not_reviewed") -> StepView:
    return StepView(
        id=step_id,
        label=f"Step {step_id}",
        lane_id=None,
        stage_id=None,
        variant=None,
        basis="Stated",
        confidence="High",
        provenance="Automated",
        verification="verified",
        review="rejected" if review == "rejected" else "not_reviewed",
        unit_ids=units,
        is_control=None,
        source_id="S1",
        location="p. 1",
        mode="text",
    )


# --- FND-06: nothing is "Not Evidenced" before the units are placed -------------------------------


def test_FND06_before_the_linking_a_capability_has_no_status_and_no_count() -> None:
    state = coverage_read.build_coverage(
        NODES, [], AS_IS, None, linked=False, computed=False, reference=False
    )
    (group,) = state.groups
    assert state.computed is False and group.evidenced is None
    assert [(row.units, row.status, row.steps) for row in group.rows] == [(None, None, None)] * 2
    assert "Not recorded" in state.note


def test_FND06_before_the_linking_the_details_say_so_and_list_no_unit() -> None:
    details = coverage_read.coverage_details(
        NODES, [], AS_IS, None, "1.1.1", linked=False, computed=False
    )
    assert details is not None and details.status is None and details.units == []
    assert "Not recorded" in details.text


def test_D6_after_the_linking_a_capability_with_no_unit_is_not_evidenced() -> None:
    state = coverage_read.build_coverage(
        NODES, [_evidence("E1", "1.1.1")], AS_IS, [], linked=True, computed=True, reference=False
    )
    assert [(row.id, row.units, row.status) for row in state.groups[0].rows] == [
        ("1.1.1", 1, "Evidenced"),
        ("1.1.2", 0, "Not Evidenced"),
    ]
    assert state.groups[0].evidenced == 1


# --- DIS-17, DIS-31: the linked branch -----------------------------------------------------------


def test_DIS17_a_step_none_of_whose_units_is_placed_is_outside_the_map() -> None:
    evidence = [_evidence("E1", "1.1.1"), _evidence("E2", None)]
    steps = [_step("ST-1", ("E1",)), _step("ST-2", ("E2",)), _step("ST-3", ())]
    state = coverage_read.build_coverage(
        NODES, evidence, AS_IS, steps, linked=True, computed=True, reference=False
    )
    assert state.outside is not None
    assert [step.id for step in state.outside] == ["ST-2", "ST-3"]
    assert [(row.id, row.steps) for row in state.groups[0].rows] == [("1.1.1", 1), ("1.1.2", 0)]


def test_DIS17_a_rejected_step_is_never_outside_the_map() -> None:
    state = coverage_read.build_coverage(
        NODES,
        [],
        AS_IS,
        [_step("ST-9", (), review="rejected")],
        linked=True,
        computed=True,
        reference=False,
    )
    assert state.outside == []


def test_DIS31_a_step_whose_units_are_not_recorded_makes_the_count_not_recorded() -> None:
    state = coverage_read.build_coverage(
        NODES,
        [_evidence("E1", "1.1.1")],
        AS_IS,
        [_step("ST-1", None)],
        linked=True,
        computed=True,
        reference=False,
    )
    assert state.outside is None and state.groups[0].rows[0].steps is None


# --- DIS-33, DIS-42: computed open items ---------------------------------------------------------


def test_DIS42_not_read_and_outside_the_map_items_are_listed_with_no_priority(
    tmp_path: Path,
) -> None:
    rig = Rig(tmp_path)
    rig.computed = [
        ComputedItem("Not Read", "NR-S1-003", "S1", 3, None, "The page could not be read."),
        ComputedItem("Outside the Map", "OM-ST-7", None, None, "ST-7", "No unit is placed."),
    ]
    gaps = rig.service.gaps(rig.id)
    by_id = {item.id: item for item in gaps.items}
    assert by_id["NR-S1-003"].type == "Not Read" and by_id["NR-S1-003"].chip is None
    assert by_id["NR-S1-003"].title == "S1, page 3"
    assert by_id["OM-ST-7"].type == "Outside the Map" and by_id["OM-ST-7"].chip is None
    assert gaps.types.index("Outside the Map") < gaps.types.index("Not Read")
    details = rig.service.item_details(rig.id, "NR-S1-003")
    assert details.question is not None and details.says == ["The page could not be read."]


def test_DIS42_a_capability_with_no_unit_becomes_a_not_evidenced_item(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    rig.repository.replace_units(rig.id, KIND_EVIDENCE, [])  # nothing is placed on any capability
    items = [item for item in rig.service.gaps(rig.id).items if item.type == "Not Evidenced"]
    assert [item.id for item in items] == ["NE-C1.1.1"] and items[0].chip is None


# --- the priority is never made up ---------------------------------------------------------------


def test_FND06_a_question_made_from_a_computed_item_has_no_priority(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    gaps = rig.service.set_item_question(rig.id, "RG-001", True)
    (made,) = [q for q in gaps.questions if q.item_id == "RG-001"]
    assert made.priority is None


def test_FND06_a_question_added_by_hand_has_the_priority_the_person_chose_or_none(
    tmp_path: Path,
) -> None:
    rig = Rig(tmp_path)
    assert rig.service.add_question(rig.id, "Who signs?", None).questions[-1].priority is None
    assert rig.service.add_question(rig.id, "Who closes?", "Low").questions[-1].priority == "Low"


# --- Accept on a cell a person rejected ----------------------------------------------------------


def test_FND11_accepting_a_cell_a_person_rejected_counts_it_again(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    rejected = rig.service.review_cell(rig.id, "RC-HW-01", "R-03", "reject", None)
    assert rejected.review == "rejected" and rejected.can_accept is True
    accepted = rig.service.review_cell(rig.id, "RC-HW-01", "R-03", "accept", None)
    assert accepted.review == "accepted" and not any(item.rejected for item in accepted.letters)


def test_FND11_nothing_to_do_reads_in_plain_words(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    rig.service.review_cell(rig.id, "RC-CW-01", "R-01", "accept", None)
    with pytest.raises(EditConflict) as raised:
        rig.service.review_cell(rig.id, "RC-CW-01", "R-01", "accept", None)
    assert "can be accepted" in str(raised.value) and "acceptd" not in str(raised.value)


# --- DIS-28, DIS-43: the rule's criteria and trigger words go with the stub --------------------


def test_DIS43_the_criteria_and_trigger_words_of_a_rule_are_carried_onto_its_requirement(
    tmp_path: Path,
) -> None:
    rig = Rig(tmp_path)
    data = rig.repository.get_unit(rig.id, "rule", "SD-01").to_json()
    data["must_have"] = {
        "value": "Yes",
        "status": "proposed",
        "criteria": ["check or approval"],
        "trigger_words": ["must not"],
        "reason": None,
    }
    rig.repository.put_unit(rig.id, Unit.from_json(data))
    stub = rig.service.send_to_requirements(rig.id, "SD-01")
    saved = rig.repository.get_unit(rig.id, "requirement", stub.id)
    assert saved.model_extra is not None
    detail = saved.model_extra["must_have_detail"]
    assert isinstance(detail, dict)
    assert detail["criteria"] == ["check or approval"]
    assert detail["trigger_words"] == ["must not"]
    assert detail["status"] == "proposed"


def test_DIS43_an_unsure_flag_is_stored_as_not_recorded_not_as_a_yes_or_no(
    tmp_path: Path,
) -> None:
    rig = Rig(tmp_path)
    data = rig.repository.get_unit(rig.id, "rule", "SD-01").to_json()
    data["must_have"] = {"value": "Unsure", "status": "proposed"}
    rig.repository.put_unit(rig.id, Unit.from_json(data))
    stub = rig.service.send_to_requirements(rig.id, "SD-01")
    saved = rig.repository.get_unit(rig.id, "requirement", stub.id)
    assert saved.model_extra is not None and saved.model_extra["must_have"] is None
