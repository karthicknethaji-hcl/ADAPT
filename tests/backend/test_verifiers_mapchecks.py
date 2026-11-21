"""Map-check verifiers for the Frame prompts (p04.generate_capability_map, p12.refine_map).

Stories: A2 (AIS-08 to AIS-10), the planted-fault rule; F2 (FRM-11, FRM-22) for the p04 checks and
F4 (FRM-16) for the p12.refine_map checks. Synthetic data throughout.
"""

from collections.abc import Callable, Sequence
from pathlib import Path

from pydantic import JsonValue

from ai import verifier_registry
from ai import verifiers as library
from ai.verifiers import (
    Finding,
    MapNode,
    evidence_quotes_verified_if_present,
    framework_null_or_named_with_why,
    levels_preserved,
    no_duplicate_names_under_one_parent,
    parent_exists_one_level_up,
    parents_exist_one_level_up,
    removes_node_count_matches,
    single_root,
    structure_four_levels,
    targets_within_scope,
    unique_ids,
    why_present,
)

#: A distinctive model-written string. No reason may ever repeat it.
SECRET = "ZZZ-SECRET"

NODE_CHECKS: dict[str, Callable[[Sequence[MapNode]], list[Finding]]] = {
    "single_root": single_root,
    "parent_exists_one_level_up": parent_exists_one_level_up,
    "unique_ids": unique_ids,
    "no_duplicate_names_under_one_parent": no_duplicate_names_under_one_parent,
    "why_present": why_present,
    "parents_exist_one_level_up": parents_exist_one_level_up,
}


def good_map() -> list[MapNode]:
    return [
        MapNode("1", 1, "Lend equipment", None, "root"),
        MapNode("1.1", 2, "Prepare the loan", "1", "group"),
        MapNode("1.1.1", 3, "Check the borrower", "1.1", "capability"),
        MapNode("1.1.1.1", 4, "Check identity", "1.1.1", "sub"),
    ]


def with_extra(*extra: MapNode) -> list[MapNode]:
    return [*good_map(), *extra]


def refs(found: list[Finding]) -> list[str | None]:
    return [finding.unit_ref for finding in found]


# --- every check: exported, built, named as its function, deterministic ---------------------------

ALL_NAMES = [
    "single_root",
    "parent_exists_one_level_up",
    "unique_ids",
    "no_duplicate_names_under_one_parent",
    "why_present",
    "framework_null_or_named_with_why",
    "parents_exist_one_level_up",
    "levels_preserved",
    "targets_within_scope",
    "removes_node_count_matches",
    "evidence_quotes_verified_if_present",
]


def test_A2_all_eleven_map_checks_are_exported_and_registered_as_built() -> None:
    for name in ALL_NAMES:
        assert callable(getattr(library, name)), name
        assert name in library.__all__, name
        assert name in verifier_registry.BUILT, name


def test_A2_the_names_the_two_prompts_list_are_all_built() -> None:
    """Both prompts' meta.json name these verifiers; none may be left unbuilt (AIS-08)."""
    gaps = verifier_registry.not_built(Path(__file__).resolve().parents[2] / "prompts")
    for prompt_id in ("p04.generate_capability_map", "p12.refine_map"):
        assert not [name for name, ids in gaps.items() if prompt_id in ids], prompt_id


def test_A2_every_check_reports_under_its_own_function_name() -> None:
    faulty = [
        MapNode("1", 1, "Root", None, " "),
        MapNode("2", 1, "Root", None, "x"),
        MapNode("1.1", 2, "Group", "9", "x"),
        MapNode("1.1", 2, "group", "1", "x"),
    ]
    findings: dict[str, list[Finding]] = {
        name: check(faulty) for name, check in NODE_CHECKS.items()
    }
    findings["framework_null_or_named_with_why"] = framework_null_or_named_with_why({})
    findings["levels_preserved"] = levels_preserved({"1.1": 2}, {"1.1": 3})
    findings["targets_within_scope"] = targets_within_scope(["9"], [], {"1": None})
    findings["removes_node_count_matches"] = removes_node_count_matches(1, ["1.1", "1.2"])
    findings["evidence_quotes_verified_if_present"] = evidence_quotes_verified_if_present(
        [{"source_id": "S1", "location": "p1", "quote": "a quote that is long enough"}], {}
    )
    assert set(findings) == set(ALL_NAMES)
    for name, found in findings.items():
        assert found, f"{name} found nothing in a map built to break it"
        assert {finding.verifier for finding in found} == {name}, name
        assert {finding.action for finding in found} == {"reject"}, name


def test_A2_the_checks_are_deterministic() -> None:
    nodes = with_extra(MapNode("1.1.2", 3, "check the BORROWER", "1.1", " "))
    for check in NODE_CHECKS.values():
        assert check(nodes) == check(list(nodes))


# --- p04: single_root -----------------------------------------------------------------------------


def test_F2_single_root_passes_one_root() -> None:
    assert single_root(good_map()) == []


def test_F2_single_root_catches_two_roots_and_no_root() -> None:
    two = single_root(with_extra(MapNode("2", 1, "Another root", None, "x")))
    assert [f.reason for f in two] == ["there must be exactly one level 1 root; there are 2"]
    none = single_root(good_map()[1:])
    assert [f.reason for f in none] == ["there must be exactly one level 1 root; there are 0"]
    assert single_root([])[0].reason.endswith("there are 0")


def test_F2_single_root_counts_by_level_not_by_missing_parent() -> None:
    """A level 2 node with no parent is the parent rule's fault, not a second root."""
    assert single_root(with_extra(MapNode("1.2", 2, "Loose", None, "x"))) == []


# --- p04: parent_exists_one_level_up and the p12 plural ----------------------------------------


def test_F2_parent_exists_one_level_up_passes_a_good_map() -> None:
    assert parent_exists_one_level_up(good_map()) == []
    assert parents_exist_one_level_up(good_map()) == []


def test_F2_parent_exists_one_level_up_catches_each_planted_fault_with_its_node() -> None:
    cases: dict[str, MapNode] = {
        "a level 3 node whose parent is level 1": MapNode("1.1.2", 3, "Skips", "1", "x"),
        "a level 4 node whose parent is level 2": MapNode("1.1.1.2", 4, "Skips", "1.1", "x"),
        "a parent at the same level": MapNode("1.1.3", 3, "Same level", "1.1.1", "x"),
        "a parent that does not exist": MapNode("1.1.4", 3, "Orphan", "1.9", "x"),
        "a level 2 node with no parent": MapNode("1.2", 2, "Loose", None, "x"),
        "a level 1 node with a parent": MapNode("2", 1, "Root with parent", "1", "x"),
    }
    for fault, extra in cases.items():
        for check in (parent_exists_one_level_up, parents_exist_one_level_up):
            found = check(with_extra(extra))
            assert refs(found) == [extra.id], fault


def test_F2_the_parent_reasons_name_the_rule() -> None:
    reasons = {
        "one level above": MapNode("1.1.2", 3, "Skips", "1", "x"),
        "does not exist": MapNode("1.1.4", 3, "Orphan", "1.9", "x"),
        "needs a parent": MapNode("1.2", 2, "Loose", None, "x"),
        "has no parent": MapNode("2", 1, "Root with parent", "1", "x"),
    }
    for phrase, extra in reasons.items():
        assert phrase in parent_exists_one_level_up(with_extra(extra))[0].reason


def test_F4_parents_exist_one_level_up_is_the_same_rule_under_its_own_name() -> None:
    nodes = with_extra(
        MapNode("1.1.2", 3, "Skips", "1", "x"), MapNode("1.2", 2, "Loose", None, "x")
    )
    singular = parent_exists_one_level_up(nodes)
    plural = parents_exist_one_level_up(nodes)
    assert [(f.reason, f.unit_ref) for f in plural] == [(f.reason, f.unit_ref) for f in singular]
    assert {f.verifier for f in singular} == {"parent_exists_one_level_up"}
    assert {f.verifier for f in plural} == {"parents_exist_one_level_up"}


def test_F4_a_node_moved_under_a_parent_of_the_wrong_level_is_caught_after_apply() -> None:
    """The plural check runs on the map as it would be after a proposal: a level 4 node moved under
    a level 2 group is caught."""
    after = good_map()
    after[3] = MapNode("1.1.1.1", 4, "Check identity", "1.1", "sub")
    assert refs(parents_exist_one_level_up(after)) == ["1.1.1.1"]


# --- p04: unique_ids ----------------------------------------------------------------------------


def test_F2_unique_ids_passes_and_catches_a_duplicate_id() -> None:
    assert unique_ids(good_map()) == []
    found = unique_ids(with_extra(MapNode("1.1", 2, "Same id", "1", "x")))
    assert refs(found) == ["1.1"]
    assert found[0].reason == "the id 1.1 is used more than once"


def test_F2_unique_ids_reports_every_extra_use() -> None:
    nodes = with_extra(MapNode("1.1", 2, "Two", "1", "x"), MapNode("1.1", 2, "Three", "1", "x"))
    assert refs(unique_ids(nodes)) == ["1.1", "1.1"]
    assert unique_ids([]) == []


# --- p04: no_duplicate_names_under_one_parent -----------------------------------------------------


def test_F2_no_duplicate_names_passes_the_same_name_under_different_parents() -> None:
    nodes = [
        *good_map(),
        MapNode("1.2", 2, "Other group", "1", "x"),
        MapNode("1.2.1", 3, "Check the borrower", "1.2", "same name, different parent"),
    ]
    assert no_duplicate_names_under_one_parent(nodes) == []


def test_F2_no_duplicate_names_catches_names_that_differ_only_in_case_and_spacing() -> None:
    nodes = [
        MapNode("1", 1, "Root", None, "x"),
        MapNode("1.1", 2, "Plan work", "1", "x"),
        MapNode("1.2", 2, " plan  WORK ", "1", "x"),
        MapNode("1.3", 2, "Something else", "1", "x"),
    ]
    found = no_duplicate_names_under_one_parent(nodes)
    assert refs(found) == ["1.1", "1.2"]
    assert "same name" in found[0].reason


def test_F2_no_duplicate_names_ignores_punctuation_like_norm_does() -> None:
    nodes = [
        MapNode("1", 1, "Root", None, "x"),
        MapNode("1.1", 2, "Plan, work!", "1", "x"),
        MapNode("1.2", 2, "plan work", "1", "x"),
    ]
    assert refs(no_duplicate_names_under_one_parent(nodes)) == ["1.1", "1.2"]


# --- p04: why_present -----------------------------------------------------------------------------


def test_F2_why_present_passes_and_catches_a_blank_why() -> None:
    assert why_present(good_map()) == []
    nodes = with_extra(
        MapNode("1.1.2", 3, "Empty", "1.1", ""),
        MapNode("1.1.3", 3, "Spaces", "1.1", "  \t\n "),
        MapNode("1.1.4", 3, "Fine", "1.1", "x"),
    )
    found = why_present(nodes)
    assert refs(found) == ["1.1.2", "1.1.3"]
    assert found[0].reason == "it gives no reason for being on the map"


# --- the narrow checks are views of structure_four_levels -------------------------------------


def test_A2_each_narrow_check_reports_what_structure_four_levels_reports() -> None:
    """One definition per rule: whatever a narrow check says, the whole check says in the same
    words about the same node."""
    nodes = [
        MapNode("1", 1, "Root", None, "r"),
        MapNode("2", 1, "Second root", None, "r"),
        MapNode("1.1", 2, "Group", "1", "g"),
        MapNode("1.1", 2, "Group two", "1", "g"),
        MapNode("1.1.1", 3, "Cap", "1", "c"),
        MapNode("1.1.2", 3, "plan work", "1.1", "c"),
        MapNode("1.1.3", 3, " Plan  WORK ", "1.1", " "),
        MapNode("1.1.1.1", 4, "Sub", "1.9", "s"),
    ]
    whole = {(f.reason, f.unit_ref) for f in structure_four_levels(nodes)}
    assert {f.verifier for f in structure_four_levels(nodes)} == {"structure_four_levels"}
    for name, check in NODE_CHECKS.items():
        found = check(nodes)
        assert found, name
        assert {(f.reason, f.unit_ref) for f in found} <= whole, name


def test_A2_structure_four_levels_still_shows_an_id_whole() -> None:
    """The narrow checks cut a long id in a reason; the whole check is unchanged."""
    long_id = "1." + "7" * 60
    nodes = with_extra(MapNode("1.1.5", 3, "Orphan", long_id, "x"))
    assert any(long_id in f.reason for f in structure_four_levels(nodes))


# --- p04: framework_null_or_named_with_why --------------------------------------------------------


def framework(**changes: JsonValue) -> dict[str, JsonValue]:
    block: dict[str, JsonValue] = {
        "name": "A recognised process framework",
        "why": "It is the usual way to group this area.",
        "basis": "General knowledge",
        "verify_externally": True,
    }
    block.update(changes)
    return block


def test_F2_framework_passes_a_named_framework_and_a_null_name_with_a_why() -> None:
    assert framework_null_or_named_with_why(framework()) == []
    assert framework_null_or_named_with_why(framework(name=None, why="None fits this area.")) == []
    assert framework_null_or_named_with_why(framework(name="N" * 120)) == []


def test_F2_framework_catches_each_planted_fault() -> None:
    cases: dict[str, tuple[dict[str, JsonValue], str]] = {
        "a blank name": (framework(name="  "), "framework.name is blank"),
        "an empty name": (framework(name=""), "framework.name is blank"),
        "a name over 120 characters": (framework(name="N" * 121), "longer than 120"),
        "a name that is a number": (framework(name=5), "neither text nor null"),
        "a blank why": (framework(why="  "), "framework.why is blank"),
        "an empty why with no name": (framework(name=None, why=""), "framework.why is blank"),
        "a why that is null": (framework(why=None), "framework.why is missing"),
        "a wrong basis": (framework(basis="Industry standard"), "framework.basis"),
        "a basis in other case": (framework(basis="general knowledge"), "framework.basis"),
        "verify_externally false": (framework(verify_externally=False), "verify_externally"),
        "verify_externally as text": (framework(verify_externally="true"), "verify_externally"),
        "verify_externally as 1": (framework(verify_externally=1), "verify_externally"),
    }
    for fault, (block, phrase) in cases.items():
        found = framework_null_or_named_with_why(block)
        assert len(found) == 1, fault
        assert phrase in found[0].reason, fault
        assert found[0].unit_ref == "framework", fault


def test_F2_framework_catches_a_missing_key_as_a_fault_not_as_null() -> None:
    for key, phrase in {
        "name": "framework.name is missing",
        "why": "framework.why is missing",
        "basis": "framework.basis",
        "verify_externally": "verify_externally",
    }.items():
        block = framework()
        del block[key]
        found = framework_null_or_named_with_why(block)
        assert len(found) == 1, key
        assert phrase in found[0].reason, key
    assert len(framework_null_or_named_with_why({})) == 4


def test_F2_framework_reports_every_fault_at_once() -> None:
    found = framework_null_or_named_with_why(
        framework(name=" ", why=" ", basis="x", verify_externally=False)
    )
    assert len(found) == 4


# --- p12: levels_preserved ------------------------------------------------------------------------


def test_F4_levels_preserved_passes_when_every_shared_id_keeps_its_level() -> None:
    before = {"1": 1, "1.1": 2, "1.1.1": 3, "1.1.1.1": 4}
    assert levels_preserved(before, dict(before)) == []
    assert levels_preserved({}, {}) == []


def test_F4_levels_preserved_catches_a_level_changed_by_a_move_and_names_each_id() -> None:
    before = {"1": 1, "1.1": 2, "1.1.1": 3, "1.1.1.1": 4, "1.2": 2}
    after = {"1": 1, "1.1": 3, "1.1.1": 3, "1.1.1.1": 3, "1.2": 2}
    found = levels_preserved(before, after)
    assert refs(found) == ["1.1", "1.1.1.1"]
    assert "from level 2 to level 3" in found[0].reason
    assert "from level 4 to level 3" in found[1].reason


def test_F4_levels_preserved_leaves_added_and_removed_nodes_to_other_checks() -> None:
    before = {"1": 1, "1.1": 2, "1.2": 2}
    after = {"1": 1, "1.1": 2, "new-1": 3}
    assert levels_preserved(before, after) == []


# --- p12: targets_within_scope --------------------------------------------------------------------

PARENT_OF: dict[str, str | None] = {
    "1": None,
    "1.1": "1",
    "1.1.1": "1.1",
    "1.1.1.1": "1.1.1",
    "1.2": "1",
    "1.2.1": "1.2",
}


def test_F4_targets_within_scope_accepts_a_scope_id_and_its_descendants() -> None:
    assert targets_within_scope(["1.1"], ["1.1"], PARENT_OF) == []
    assert targets_within_scope(["1.1.1", "1.1.1.1"], ["1.1"], PARENT_OF) == []
    assert targets_within_scope(["1.1", "1.2.1"], ["1.1", "1.2"], PARENT_OF) == []


def test_F4_an_empty_scope_means_the_whole_map() -> None:
    assert targets_within_scope(["1", "1.2.1", "1.1.1.1"], [], PARENT_OF) == []


def test_F4_targets_within_scope_catches_a_target_outside_the_scope() -> None:
    found = targets_within_scope(["1.1.1", "1.2", "1"], ["1.1"], PARENT_OF)
    assert refs(found) == ["1.2", "1"]
    assert "outside the scope" in found[0].reason


def test_F4_a_parent_is_not_inside_its_own_childs_scope() -> None:
    found = targets_within_scope(["1.1"], ["1.1.1"], PARENT_OF)
    assert refs(found) == ["1.1"]


def test_F4_targets_within_scope_catches_an_unknown_id_in_scope_or_whole_map() -> None:
    for scope in (["1.1"], []):
        found = targets_within_scope(["1.1.1", "9.9"], scope, PARENT_OF)
        assert refs(found) == ["9.9"], scope
        assert "not a node on the map" in found[0].reason


def test_F4_a_scope_id_that_is_not_on_the_map_does_not_make_an_unknown_target_known() -> None:
    assert refs(targets_within_scope(["9.9"], ["9.9"], PARENT_OF)) == ["9.9"]


def test_F4_targets_within_scope_ends_on_a_cycle_in_the_parent_links() -> None:
    cyclic: dict[str, str | None] = {"a": "b", "b": "a", "c": None}
    found = targets_within_scope(["a"], ["c"], cyclic)
    assert refs(found) == ["a"]


def test_F4_targets_within_scope_with_no_targets_passes() -> None:
    assert targets_within_scope([], ["1.1"], PARENT_OF) == []
    assert targets_within_scope([], [], {}) == []


# --- p12: removes_node_count_matches --------------------------------------------------------------


def test_F4_removes_node_count_matches_passes_when_the_counts_agree() -> None:
    assert removes_node_count_matches(3, ["1.1", "1.1.1", "1.1.1.1"]) == []
    assert removes_node_count_matches(None, []) == []


def test_F4_removes_node_count_matches_catches_a_wrong_count() -> None:
    found = removes_node_count_matches(3, ["1.1", "1.1.1", "1.1.1.1", "1.1.1.2"])
    assert [f.reason for f in found] == ["the proposal says it removes 3 node(s) but removes 4"]
    assert found[0].unit_ref is None
    assert removes_node_count_matches(5, ["1.1"]) != []
    assert removes_node_count_matches(-1, ["1.1"]) != []


def test_F4_removes_node_count_matches_catches_a_removal_with_no_declared_count() -> None:
    found = removes_node_count_matches(None, ["1.1", "1.1.1"])
    assert "removes 2 node(s) but does not say how many" in found[0].reason


def test_F4_removes_node_count_matches_catches_a_declared_count_with_nothing_removed() -> None:
    assert "but removes none" in removes_node_count_matches(2, [])[0].reason
    assert removes_node_count_matches(0, []) != []


def test_F4_a_node_listed_twice_is_removed_once() -> None:
    assert removes_node_count_matches(2, ["1.1", "1.1.1", "1.1"]) == []
    assert removes_node_count_matches(3, ["1.1", "1.1.1", "1.1"]) != []


# --- p12: evidence_quotes_verified_if_present -----------------------------------------------------

SOURCES = {"S1": "The storekeeper attaches the damage report to the loan form before release."}


def item(source_id: str = "S1", location: str = "page 1", quote: str = "") -> dict[str, str]:
    return {
        "source_id": source_id,
        "location": location,
        "quote": quote or "attaches the damage report to the loan form",
    }


def test_F4_evidence_with_no_items_passes() -> None:
    assert evidence_quotes_verified_if_present([], SOURCES) == []
    assert evidence_quotes_verified_if_present([], {}) == []


def test_F4_evidence_with_a_quote_found_in_its_source_passes() -> None:
    assert evidence_quotes_verified_if_present([item()], SOURCES) == []
    cut = item(quote="The storekeeper attaches ... before release")
    assert evidence_quotes_verified_if_present([cut], SOURCES) == []


def test_F4_a_fabricated_quote_is_caught_and_its_position_named() -> None:
    fabricated = item(quote="the supervisor signs the permit in blue ink every morning")
    found = evidence_quotes_verified_if_present([item(), fabricated], SOURCES)
    assert refs(found) == ["evidence item 2"]
    assert "not found on the cited page" in found[0].reason
    assert found[0].verifier == "evidence_quotes_verified_if_present"


def test_F4_a_quote_too_short_to_prove_anything_is_caught() -> None:
    found = evidence_quotes_verified_if_present([item(quote="loan form")], SOURCES)
    assert refs(found) == ["evidence item 1"]
    assert "shorter than" in found[0].reason


def test_F4_a_source_that_was_not_supplied_is_caught() -> None:
    found = evidence_quotes_verified_if_present([item(source_id="S9")], SOURCES)
    assert refs(found) == ["evidence item 1"]
    assert "no such source" in found[0].reason


def test_F4_with_no_sources_any_evidence_fails_as_frame_has_no_documents() -> None:
    found = evidence_quotes_verified_if_present([item(), item(source_id="S2")], {})
    assert refs(found) == ["evidence item 1", "evidence item 2"]
    assert all("no such source" in f.reason for f in found)


def test_F4_an_evidence_item_missing_a_field_is_caught() -> None:
    no_quote = {"source_id": "S1", "location": "page 1"}
    no_location_or_source = {"quote": "attaches the damage report to the loan form"}
    found = evidence_quotes_verified_if_present([no_quote, no_location_or_source], SOURCES)
    assert refs(found) == ["evidence item 1", "evidence item 2"]
    assert found[0].reason == "evidence item 1 has no quote"
    assert found[1].reason == "evidence item 2 has no source_id, no location"


# --- no reason repeats what a model wrote ---------------------------------------------------------


def test_A2_no_reason_repeats_a_name_a_why_a_framework_or_a_quote_a_model_wrote() -> None:
    nodes = [
        MapNode("1", 1, f"{SECRET} root", None, SECRET),
        MapNode("2", 1, f"{SECRET} root", None, " "),
        MapNode("1.1", 2, f"{SECRET} group", "9", SECRET),
        MapNode("1.1", 2, f" {SECRET.lower()} GROUP", "1", SECRET),
        MapNode("1.1.1", 3, f"{SECRET} capability", "1", SECRET),
        MapNode("1.1.1.1", 4, SECRET, None, ""),
    ]
    reasons: list[str] = []
    for name, check in NODE_CHECKS.items():
        found = check(nodes)
        assert found, name
        reasons += [f.reason for f in found]
    for block in (
        framework(name=SECRET + " " * 4 + "x" * 130, why="", basis=SECRET, verify_externally=False),
        framework(name=SECRET, why=SECRET, basis=SECRET),
    ):
        found = framework_null_or_named_with_why(block)
        assert found
        reasons += [f.reason for f in found]
    quoted = {
        "source_id": f"{SECRET}-source",
        "location": SECRET,
        "quote": f"{SECRET} is a quote that no source contains",
    }
    reasons += [f.reason for f in evidence_quotes_verified_if_present([quoted], {})]
    reasons += [
        f.reason
        for f in evidence_quotes_verified_if_present([{**quoted, "source_id": "S1"}], SOURCES)
    ]
    assert len(reasons) > 15
    assert [reason for reason in reasons if SECRET.lower() in reason.lower()] == []


def test_A2_an_id_a_model_wrote_is_cut_at_forty_characters_in_a_reason() -> None:
    long_id = "1." + "7" * 100
    shown = long_id[:40] + "…"
    reasons = [
        f.reason
        for f in unique_ids(
            with_extra(MapNode(long_id, 3, "A", "1.1", "x"), MapNode(long_id, 3, "B", "1.1", "x"))
        )
    ]
    reasons += [
        f.reason
        for f in parent_exists_one_level_up(with_extra(MapNode("1.1.5", 3, "C", long_id, "x")))
    ]
    reasons += [f.reason for f in targets_within_scope([long_id], ["1"], PARENT_OF)]
    assert len(reasons) == 3
    for reason in reasons:
        assert shown in reason
        assert long_id[:41] not in reason
