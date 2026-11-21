"""Structure and reference verifiers. Story: A2 (AIS-08 to AIS-10). Synthetic data throughout."""

from ai.verifiers import (
    MapNode,
    Placement,
    count_equals,
    id_resolves,
    name_appears_in_cited_unit,
    not_supplied_is_not_a_source,
    one_parent,
    structure_four_levels,
    units_are_as_is_sources_only,
)

LEVELS = {"1": 1, "1.1": 2, "1.1.1": 3, "1.1.1.1": 4, "1.1.1.2": 4, "1.1.2": 3, "1.1.2.1": 4}
PARENT = {
    "1.1": "1",
    "1.1.1": "1.1",
    "1.1.1.1": "1.1.1",
    "1.1.1.2": "1.1.1",
    "1.1.2": "1.1",
    "1.1.2.1": "1.1.2",
}


def good_map() -> list[MapNode]:
    return [
        MapNode("1", 1, "Lend equipment", None, "root"),
        MapNode("1.1", 2, "Prepare the loan", "1", "group"),
        MapNode("1.1.1", 3, "Check the borrower", "1.1", "capability"),
        MapNode("1.1.1.1", 4, "Check identity", "1.1.1", "sub"),
    ]


def test_A2_a_well_formed_four_level_map_has_no_findings() -> None:
    assert structure_four_levels(good_map()) == []


def test_A2_planted_faults_each_broken_structure_is_caught_with_its_node() -> None:
    nodes = good_map()
    cases: dict[str, list[MapNode]] = {
        "two roots": [*nodes, MapNode("2", 1, "Another root", None, "x")],
        "no root": nodes[1:],
        "a level skipped": [nodes[0], MapNode("1.1.1", 3, "Skips level 2", "1", "x"), nodes[3]],
        "a parent that does not exist": [*nodes, MapNode("1.1.9", 3, "Orphan", "1.9", "x")],
        "a duplicate id": [*nodes, MapNode("1.1", 2, "Same id", "1", "x")],
        "a duplicate sibling name": [*nodes, MapNode("1.1.2", 3, "check the BORROWER", "1.1", "x")],
        "no reason": [*nodes[:3], MapNode("1.1.1.1", 4, "Check identity", "1.1.1", "  ")],
        "fewer than four levels": nodes[:3],
        "a fifth level": [*nodes, MapNode("1.1.1.1.1", 5, "Too deep", "1.1.1.1", "x")],
    }
    for fault, broken in cases.items():
        found = structure_four_levels(broken)
        assert found, fault
        assert {f.verifier for f in found} == {"structure_four_levels"}, fault


def test_A2_a_level_one_node_with_a_parent_is_rejected() -> None:
    nodes = good_map()
    nodes[0] = MapNode("1", 1, "Lend equipment", "9", "root")
    assert any("no parent" in f.reason for f in structure_four_levels(nodes))


def test_A2_one_parent_accepts_a_live_unit_on_one_level_3_and_one_child_of_it() -> None:
    placements = [Placement("EU-1", "1.1.1", ("1.1.1.1",)), Placement("EU-2", "1.1.1")]
    assert one_parent(placements, LEVELS, PARENT) == []


def test_A2_one_parent_lets_a_unit_stay_unplaced_only_with_a_reason() -> None:
    assert (
        one_parent([Placement("EU-1", None, unplaced_reason="no capability fits")], LEVELS, PARENT)
        == []
    )
    found = one_parent([Placement("EU-1", None)], LEVELS, PARENT)
    assert found[0].unit_ref == "EU-1" and "no reason" in found[0].reason


def test_A2_planted_faults_one_parent_catches_a_wrong_child_a_wrong_level_and_a_missing_node() -> (
    None
):
    cases = {
        "an L4 under another L3": Placement("EU-1", "1.1.1", ("1.1.2.1",)),
        "an L3 that is level 2": Placement("EU-2", "1.1"),
        "an L3 that does not exist": Placement("EU-3", "9.9.9"),
        "an L4 that is level 3": Placement("EU-4", "1.1.1", ("1.1.2",)),
        "an L4 that does not exist": Placement("EU-5", "1.1.1", ("1.1.1.9",)),
        "an L4 with no L3": Placement("EU-6", None, ("1.1.1.1",)),
    }
    for fault, placement in cases.items():
        found = one_parent([placement], LEVELS, PARENT)
        assert [f.unit_ref for f in found] == [placement.unit_id], fault


def test_A2_a_live_unit_with_two_level_4_tags_is_rejected_and_an_imported_one_is_not() -> None:
    """M2 change request gap 22, ruling B: the live rule stays; reference data is exempt."""
    live = Placement("EU-1", "1.1.1", ("1.1.1.1", "1.1.1.2"), origin="live")
    imported = Placement("EU-2", "1.1.1", ("1.1.1.1", "1.1.1.2"), origin="reference_import")
    found = one_parent([live, imported], LEVELS, PARENT)
    assert [f.unit_ref for f in found] == ["EU-1"]
    assert "2 level 4" in found[0].reason


def test_A2_a_manual_unit_keeps_the_rule() -> None:
    manual = Placement("EU-1", "1.1.1", ("1.1.1.1", "1.1.1.2"), origin="manual")
    assert len(one_parent([manual], LEVELS, PARENT)) == 1


def test_A2_id_resolves_names_every_reference_that_points_nowhere() -> None:
    found = id_resolves(
        [("t-1", "EU-1"), ("t-2", "EU-404"), ("t-3", "EU-405")], {"EU-1"}, what="unit"
    )
    assert [(f.unit_ref, f.verifier) for f in found] == [
        ("t-2", "id_resolves"),
        ("t-3", "id_resolves"),
    ]
    assert id_resolves([("t-1", "EU-1")], {"EU-1"}) == []


def test_A2_count_equals_catches_any_difference_and_never_a_match() -> None:
    assert count_equals("map nodes", 118, 118) == []
    found = count_equals("map nodes", 117, 118)
    assert "counted 117 but 118" in found[0].reason and found[0].unit_ref is None


def test_A2_units_from_a_source_that_is_not_as_is_cannot_be_cited_as_today_s_practice() -> None:
    unit_source = {"EU-1": "1A", "EU-2": "T1"}
    roles = {"1A": "As-Is", "T1": "Target"}
    found = units_are_as_is_sources_only(
        [("t-1", "EU-1"), ("t-2", "EU-2"), ("t-3", "EU-404")], unit_source, roles
    )
    assert [f.unit_ref for f in found] == ["t-2", "t-3"]
    assert "not As-Is" in found[0].reason and "not among" in found[1].reason


def test_A2_a_not_supplied_document_cannot_be_one_of_the_supplied_sources() -> None:
    supplied = ["Loan_Form.pdf", "Store Rules"]
    assert not_supplied_is_not_a_source("Damage report", supplied) == []
    assert (
        not_supplied_is_not_a_source("store RULES", supplied, unit_ref="ns-1")[0].unit_ref == "ns-1"
    )


def test_A2_a_not_supplied_name_must_appear_in_a_cited_unit() -> None:
    texts = ["The storekeeper attaches the Damage Report to the loan form."]
    assert name_appears_in_cited_unit("damage report", texts) == []
    found = name_appears_in_cited_unit("Insurance certificate", texts, unit_ref="ns-2")
    assert found[0].verifier == "name_appears_in_cited_unit"
    assert name_appears_in_cited_unit("", texts) != []


def test_A2_a_parent_two_levels_up_is_rejected_when_that_is_the_only_fault() -> None:
    """The one-level-above rule alone: all four levels exist, one root, unique ids and names."""
    nodes = [*good_map(), MapNode("1.1.9", 4, "Skips a level", "1.1", "reason")]
    found = structure_four_levels(nodes)
    assert [(f.unit_ref, "one level above" in f.reason) for f in found] == [("1.1.9", True)]


def test_A2_each_node_fault_names_its_node() -> None:
    nodes = good_map()
    by_fault = {
        "its parent 1.9 does not exist": MapNode("1.1.8", 3, "Orphan", "1.9", "x"),
        "the id 1.1 is used more than once": MapNode("1.1", 2, "Same id", "1", "x"),
        "it gives no reason": MapNode("1.1.7", 3, "No reason", "1.1", " "),
    }
    for expected, extra in by_fault.items():
        refs = {f.unit_ref for f in structure_four_levels([*nodes, extra]) if expected in f.reason}
        assert extra.id in refs, expected
