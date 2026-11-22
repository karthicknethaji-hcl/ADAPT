"""Stories D6 (spec 05 DIS-17, DIS-31 to DIS-35, DIS-39, 5.2): Map vs Evidence, and Gaps and
Questions,
on the synthetic reference file. Synthetic data only."""

from pathlib import Path
from typing import Any

import pytest

from discover import coverage_read
from discover.edit_errors import EditConflict, EditRefused
from discover.findings_service import NoSuchFinding
from repository.models import Unit
from tests.backend.findings_support import Rig


def _unit(unit_id: str, **fields: Any) -> Unit:
    base: dict[str, Any] = {
        "id": unit_id,
        "kind": "evidence_unit",
        "label": "q",
        "source_id": "1A",
        "location": "s1",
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
        "placement": {"l3_id": "C1.1.1", "l4_ids": []},
    }
    return Unit.from_json({**base, **fields})


# --- the status rule (5.2) ---------------------------------------------------------------------


def test_D6_no_unit_is_not_evidenced() -> None:
    assert coverage_read.status_of([]) == "Not Evidenced"


def test_D6_a_firm_unit_is_evidenced() -> None:
    assert coverage_read.status_of([_unit("a")]) == "Evidenced"


def test_D6_a_unit_that_waits_for_a_page_check_makes_it_partly_evidenced() -> None:
    waiting = _unit("b", verification="vision_spot_check_pending")
    assert coverage_read.status_of([_unit("a"), waiting]) == "Partly Evidenced"


def test_D6_units_that_are_all_inferred_or_low_make_it_partly_evidenced() -> None:
    assert coverage_read.status_of([_unit("a", basis="Inferred")]) == "Partly Evidenced"
    assert coverage_read.status_of([_unit("a", confidence="Low")]) == "Partly Evidenced"


def test_D6_a_rejected_unit_and_a_non_as_is_unit_never_count() -> None:
    units = [
        _unit("a", review="rejected"),
        _unit("b", verification="rejected"),
        _unit("c", source_id="1C"),
    ]
    assert coverage_read.counted_units(units, frozenset({"1A"})) == []


# --- Map vs Evidence on the synthetic reference ---------------------------------------------------


def test_D6_the_tab_lists_groups_and_capabilities_with_a_computed_status(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    state = rig.service.coverage(rig.id)
    assert state.has_map is True and state.reference is True
    (group,) = state.groups
    assert (group.number, group.name, group.total) == ("C1.1", "Two", 1)
    (row,) = group.rows
    # 4 units sit on C1.1.1; the 1C one is a target source and is not counted; the image-read one
    # waits for a page check, so the capability is partly evidenced.
    assert (row.id, row.units, row.status) == ("C1.1.1", 3, "Partly Evidenced")
    assert row.steps is None  # the reference steps cite no units: Not recorded
    assert group.evidenced == 0
    assert state.outside is None  # not computed for the reference


def test_D6_details_show_the_units_behind_a_capability(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    details = rig.service.coverage_details(rig.id, "C1.1.1")
    assert details.status == "Partly Evidenced" and details.path == "C1.1 Two / C1.1.1 Three"
    assert sorted(u.id for u in details.units) == [
        "EU-1A-001-01",
        "EU-1B-CW-001-01",
        "EU-1B-HW-001-01",
    ]
    assert [u.awaiting_check for u in details.units if u.id == "EU-1B-HW-001-01"] == [True]
    assert details.placed_on_l4 == ["C1.1.1.1 Four A", "C1.1.1.2 Four B"]
    assert details.steps is None
    with pytest.raises(NoSuchFinding):
        rig.service.coverage_details(rig.id, "C9")


def test_D6_an_initiative_with_no_map_says_so_and_shows_no_groups(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    live = rig.repository.create_initiative("Synthetic live")
    state = rig.service.coverage(live.id)
    assert state.has_map is False and state.groups == [] and state.outside is None


# --- Gaps and Questions ---------------------------------------------------------------------------


def test_D6_open_items_come_from_stored_and_computed_sources_in_type_order(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    gaps = rig.service.gaps(rig.id)
    assert [(i.id, i.type, i.chip) for i in gaps.items] == [
        ("DF-01", "Difference", "High"),
        ("DF-02", "Difference", "Medium"),
        ("RNS-01", "Not Supplied", "Needed"),
        ("RG-001", "Role Gap", None),
        ("A-01", "Role Conflict", None),
    ]
    assert gaps.types == ["Difference", "Not Supplied", "Role Gap", "Role Conflict"]
    assert gaps.high_count == 1


def test_D6_the_recorded_questions_keep_their_ids_in_one_list(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    questions = rig.service.gaps(rig.id).questions
    assert [(q.number, q.id, q.source_label, q.source_kind) for q in questions] == [
        (1, "Q-01", "Q-01", "recorded"),
        (2, "Q-02", "Q-02", "recorded"),
        (3, "OQ-01", "OQ-01", "recorded"),
        (4, "RQ-01", "RQ-01", "recorded"),
    ]
    assert questions[0].priority == "Blocking" and questions[1].priority == "High"
    assert all(not q.can_remove for q in questions)


def test_D6_ticking_two_items_makes_two_editable_questions(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    rig.service.set_item_question(rig.id, "DF-01", True)
    gaps = rig.service.set_item_question(rig.id, "RNS-01", True)
    made = [q for q in gaps.questions if q.source_kind == "from_item"]
    # a priority is stored only when the item records High, Medium or Low: "Needed" is not one
    assert [(q.source_label, q.text, q.priority) for q in made] == [
        ("From DF-01", "Synthetic open question", "High"),
        ("From RNS-01", "Synthetic missing document", None),
    ]
    assert {i.id: i.in_questions for i in gaps.items if i.id in ("DF-01", "RNS-01", "DF-02")} == {
        "DF-01": True,
        "RNS-01": True,
        "DF-02": False,
    }
    assert all(q.can_remove for q in made)


def test_D6_ticking_an_item_twice_does_not_make_two_questions(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    rig.service.set_item_question(rig.id, "DF-01", True)
    gaps = rig.service.set_item_question(rig.id, "DF-01", True)
    assert len([q for q in gaps.questions if q.item_id == "DF-01"]) == 1


def test_D6_unticking_an_item_takes_its_question_back(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    rig.service.set_item_question(rig.id, "DF-01", True)
    gaps = rig.service.set_item_question(rig.id, "DF-01", False)
    assert [q for q in gaps.questions if q.source_kind == "from_item"] == []
    assert [i.in_questions for i in gaps.items if i.id == "DF-01"] == [False]


def test_D6_add_all_high_priority_adds_only_items_recorded_as_high(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    result = rig.service.add_high_priority(rig.id)
    assert (result.added, result.already) == (1, 0)
    again = rig.service.add_high_priority(rig.id)
    assert (again.added, again.already) == (0, 1)
    gaps = rig.service.gaps(rig.id)
    assert [q.item_id for q in gaps.questions if q.item_id] == ["DF-01"]


def test_D6_a_question_can_be_added_by_hand_edited_moved_and_removed(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    gaps = rig.service.add_question(rig.id, "  Who signs   the slip? ", "High")
    mine = gaps.questions[-1]
    assert (mine.text, mine.source_label, mine.priority, mine.can_remove) == (
        "Who signs the slip?",
        "Added by you",
        "High",
        True,
    )
    edited = rig.service.edit_question(rig.id, mine.id, "Who signs the permit slip?", "Low")
    assert (edited.text, edited.priority, edited.edited) == (
        "Who signs the permit slip?",
        "Low",
        True,
    )
    unit = rig.repository.get_unit(rig.id, "clarification", mine.id)
    assert unit.history[-1].before == {"label": "Who signs the slip?", "priority": "High"}
    moved = rig.service.move_question(rig.id, mine.id, "up")
    assert [q.id for q in moved.questions][-2:] == [mine.id, "RQ-01"]
    assert [q.number for q in moved.questions] == [1, 2, 3, 4, 5]
    removed = rig.service.remove_question(rig.id, mine.id)
    assert mine.id not in [q.id for q in removed.questions]


def test_D6_a_recorded_question_can_be_edited_and_moved_but_not_removed(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    changed = rig.service.edit_question(rig.id, "Q-02", None, "Medium")
    assert changed.priority == "Medium"
    unit = rig.repository.get_unit(rig.id, "clarification", "Q-02")
    assert unit.history[-1].before == {"priority": "High"}  # the recorded original is in history
    with pytest.raises(EditConflict, match="stays in the list"):
        rig.service.remove_question(rig.id, "Q-02")
    with pytest.raises(EditConflict):
        rig.service.move_question(rig.id, "Q-01", "up")  # already first


def test_D6_an_empty_question_is_refused(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    with pytest.raises(EditRefused):
        rig.service.add_question(rig.id, "   ", "High")
    with pytest.raises(NoSuchFinding):
        rig.service.set_item_question(rig.id, "NOPE", True)


def test_D6_item_details_say_what_the_sources_say_and_what_to_ask(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    details = rig.service.item_details(rig.id, "DF-01")
    assert details.type == "Difference" and details.chip == "High"
    assert details.says  # the cited units' own quotes
    assert details.question == "Synthetic open question"  # from the recorded OQ that links it
    gap = rig.service.item_details(rig.id, "RG-001")
    assert gap.question is not None and gap.cited == ["RC-CP-01", "RC-HW-01"]
