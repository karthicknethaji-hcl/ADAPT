"""Linking verifiers (p06) and open-item verifiers (p07). Stories: A2 (fabricated or invalid output
is rejected), D2 (analysis). Synthetic data throughout."""

from ai.verifiers import Placement, one_parent
from ai.verifiers.discover_items import (
    DifferenceClaim,
    precedence_inputs_present,
    precedence_matches_table,
    two_distinct_units,
)
from ai.verifiers.discover_linking import l4_requires_l3, units_accounted

LEVELS = {"1": 1, "1.1": 2, "1.1.1": 3, "1.1.1.1": 4, "1.1.2": 3, "1.1.2.1": 4}
PARENT = {"1.1": "1", "1.1.1": "1.1", "1.1.1.1": "1.1.1", "1.1.2": "1.1", "1.1.2.1": "1.1.2"}


def test_D2_every_input_unit_placed_once_or_unplaced_with_a_reason_is_accounted() -> None:
    placements = [
        Placement("EU-1", "1.1.1", ("1.1.1.1",)),
        Placement("EU-2", None, unplaced_reason="no capability fits"),
    ]
    assert units_accounted(["EU-1", "EU-2"], placements) == []


def test_A2_planted_fault_a_unit_left_out_of_the_placements_is_rejected() -> None:
    found = units_accounted(["EU-1", "EU-2"], [Placement("EU-1", "1.1.1")])
    assert [(f.verifier, f.action, f.unit_ref) for f in found] == [
        ("units_accounted", "reject", "EU-2")
    ]


def test_A2_planted_fault_a_unit_with_two_level_3_placements_is_rejected_once() -> None:
    placements = [Placement("EU-1", "1.1.1"), Placement("EU-1", "1.1.2")]
    found = units_accounted(["EU-1"], placements)
    assert [f.unit_ref for f in found] == ["EU-1"]
    assert "2 placements" in found[0].reason


def test_A2_a_placement_for_a_unit_that_was_not_supplied_is_rejected() -> None:
    found = units_accounted(["EU-1"], [Placement("EU-1", "1.1.1"), Placement("EU-9", "1.1.1")])
    assert [f.unit_ref for f in found] == ["EU-9"]


def test_A2_planted_fault_no_level_3_and_no_reason_is_rejected() -> None:
    found = units_accounted(
        ["EU-1", "EU-2"],
        [Placement("EU-1", None, unplaced_reason="  ")] + [Placement("EU-2", "1.1.1")],
    )
    assert [f.unit_ref for f in found] == ["EU-1"]


def test_A2_a_level_4_with_no_level_3_is_refused_and_an_imported_unit_is_exempt() -> None:
    placements = [
        Placement("EU-1", None, ("1.1.1.1",), unplaced_reason="x"),
        Placement("EU-2", None, ("1.1.1.1",), origin="reference_import"),
        Placement("EU-3", "1.1.1", ("1.1.1.1",)),
        Placement("EU-4", None, unplaced_reason="no capability fits"),
    ]
    found = l4_requires_l3(placements)
    assert [(f.verifier, f.unit_ref) for f in found] == [("l4_requires_l3", "EU-1")]


def test_A2_one_parent_still_accepts_a_null_level_3_with_a_reason_and_refuses_a_wrong_child() -> (
    None
):
    """The rules p06 relies on from `one_parent`, checked here beside the two new ones."""
    ok = Placement("EU-1", None, unplaced_reason="about two capabilities equally")
    assert one_parent([ok], LEVELS, PARENT) == []
    wrong = Placement("EU-2", "1.1.1", ("1.1.2.1",))
    found = one_parent([wrong], LEVELS, PARENT)
    assert [f.unit_ref for f in found] == ["EU-2"] and "not a child" in found[0].reason
    imported = Placement("EU-3", "1.1.1", ("1.1.1.1", "1.1.2.1"), origin="reference_import")
    assert one_parent([imported], LEVELS, PARENT) == []


def claim(ref: str, a: str, b: str, current: str = "none") -> DifferenceClaim:
    return DifferenceClaim(ref, a, b, current)


def test_D2_a_difference_between_two_different_units_passes() -> None:
    assert two_distinct_units([claim("d-1", "EU-1", "EU-2")]) == []


def test_A2_planted_fault_unit_a_equal_to_unit_b_is_rejected() -> None:
    found = two_distinct_units([claim("d-1", "EU-1", "EU-1"), claim("d-2", "EU-1", "EU-2")])
    assert [(f.verifier, f.action, f.unit_ref) for f in found] == [
        ("two_distinct_units", "reject", "d-1")
    ]


UNIT_SOURCE = {"EU-A": "S1", "EU-B": "S2", "EU-C": "S3", "EU-D": "S1"}


def test_D2_precedence_follows_the_lower_rank_and_is_none_when_ranks_are_missing_or_equal() -> None:
    ranks = {"S1": 1, "S2": 2}
    differences = [
        claim("d-1", "EU-A", "EU-B", "a"),
        claim("d-2", "EU-B", "EU-A", "b"),
        claim("d-3", "EU-A", "EU-C", "none"),
        claim("d-4", "EU-A", "EU-D", "none"),
    ]
    assert precedence_matches_table(differences, UNIT_SOURCE, ranks) == []
    assert precedence_matches_table(differences, UNIT_SOURCE, {"S1": 2, "S2": 2}) != []


def test_A2_planted_fault_precedence_a_when_the_sources_table_sets_no_rank() -> None:
    found = precedence_matches_table([claim("d-1", "EU-A", "EU-B", "a")], UNIT_SOURCE, {})
    assert [(f.verifier, f.action, f.unit_ref) for f in found] == [
        ("precedence_matches_table", "reject", "d-1")
    ]
    assert "none" in found[0].reason


def test_A2_planted_fault_precedence_that_contradicts_the_ranks_or_is_not_a_value() -> None:
    ranks = {"S1": 1, "S2": 2}
    found = precedence_matches_table(
        [claim("d-1", "EU-A", "EU-B", "b"), claim("d-2", "EU-A", "EU-B", "newest")],
        UNIT_SOURCE,
        ranks,
    )
    assert [f.unit_ref for f in found] == ["d-1", "d-2"]


def test_A2_a_difference_whose_unit_is_unknown_is_none_here_and_left_to_id_resolves() -> None:
    assert precedence_matches_table([claim("d-1", "EU-X", "EU-B")], UNIT_SOURCE, {"S1": 1}) == []


def test_D2_with_no_precedence_given_to_the_model_none_passes_and_anything_else_is_refused() -> (
    None
):
    assert precedence_inputs_present([claim("d-1", "EU-A", "EU-B")], inputs_provided=False) == []
    found = precedence_inputs_present(
        [claim("d-1", "EU-A", "EU-B", "a"), claim("d-2", "EU-A", "EU-B", "b")],
        inputs_provided=False,
    )
    assert [(f.verifier, f.unit_ref) for f in found] == [
        ("precedence_inputs_present", "d-1"),
        ("precedence_inputs_present", "d-2"),
    ]


def test_D2_with_precedence_provided_this_check_has_nothing_to_say() -> None:
    assert (
        precedence_inputs_present([claim("d-1", "EU-A", "EU-B", "a")], inputs_provided=True) == []
    )
