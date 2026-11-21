"""Changing a capability map (spec 04 FRM-17, FRM-11, story F4; M4 plan DR-3). Synthetic data."""

from typing import Any

import pytest

from frame.models import CapabilityNode, NodeSource, to_level
from frame.store import reference_map
from frame.tree import (
    TreeError,
    add_node,
    descendants,
    edit_node,
    level_counts,
    move_node,
    next_child_id,
    remove_node,
    structure_findings,
    tree_order,
)
from tests.backend.frame_support import raw_reference_nodes, synthetic_nodes


def make(raw: dict[str, Any], origin: str = "generated") -> CapabilityNode:
    level = to_level(raw["level"])
    assert level is not None
    return CapabilityNode(
        id=raw["id"],
        level=level,
        name=raw["name"],
        parent_id=raw["parent_id"],
        why=raw["why"],
        status="proposed",
        origin=origin,
        basis="Inferred",
        provenance="Automated",
        verification="verified",
        source=NodeSource(kind="run", ref="run-0001"),
    )


def nodes() -> list[CapabilityNode]:
    return [make(raw) for raw in synthetic_nodes()]


def test_F4_a_valid_map_passes_the_structure_check_and_counts_per_level() -> None:
    assert structure_findings(nodes()) == []
    assert level_counts(nodes()) == {1: 1, 2: 2, 3: 4, 4: 8}


def test_F4_tree_order_puts_parents_before_children_and_descendants_are_found() -> None:
    ordered = [n.id for n in tree_order(nodes())]
    assert ordered[0] == "1"
    assert ordered.index("1.1") < ordered.index("1.1.1") < ordered.index("1.1.1.1")
    assert descendants(nodes(), "1.1") == [
        "1.1.1",
        "1.1.1.1",
        "1.1.1.2",
        "1.1.2",
        "1.1.2.1",
        "1.1.2.2",
    ]


def test_F4_an_edit_marks_the_node_edited_keeps_its_id_and_leaves_the_others() -> None:
    after = edit_node(nodes(), "1.1.1", name="  New   name ", why=None)
    changed = {n.id: n for n in after}["1.1.1"]
    assert (changed.name, changed.status, changed.provenance, changed.version) == (
        "New name",
        "edited",
        "Edited",
        2,
    )
    assert {n.id: n for n in after}["1.1.2"].status == "proposed"


def test_F4_an_edit_that_changes_nothing_or_repeats_a_sibling_name_is_refused() -> None:
    with pytest.raises(TreeError, match="Nothing about this item changed"):
        edit_node(nodes(), "1.1.1", name="Capability 1.1", why=None)
    with pytest.raises(TreeError, match="already has that name"):
        edit_node(nodes(), "1.1.1", name=" capability   1.2 ", why=None)
    with pytest.raises(TreeError, match="not on the map"):
        edit_node(nodes(), "9.9", name="X", why=None)


def test_F4_a_new_item_gets_the_next_free_id_under_its_parent_and_is_a_persons_own() -> None:
    after, created = add_node(nodes(), "1.1.1", name="Check the form", why="It is checked first.")
    assert created.id == "1.1.1.3"
    assert (created.level, created.origin, created.basis, created.provenance, created.status) == (
        4,
        "added",
        "Stated",
        "Manual",
        "edited",
    )
    assert created.source == NodeSource(kind="person", ref="local")
    assert [n.id for n in after][-1] == "1.1.1.3"
    assert next_child_id(after, "1.1.1") == "1.1.1.4"


def test_F4_an_item_cannot_be_added_below_level_4_or_without_a_reason_or_a_repeated_name() -> None:
    with pytest.raises(TreeError, match="lowest level"):
        add_node(nodes(), "1.1.1.1", name="X", why="Y")
    with pytest.raises(TreeError, match="Say why"):
        add_node(nodes(), "1.1", name="X", why="  ")
    with pytest.raises(TreeError, match="already has that name"):
        add_node(nodes(), "1.1", name="capability 1.1", why="Y")


def test_F4_a_move_keeps_the_id_the_level_and_the_subtree_and_checks_the_new_parent() -> None:
    after = move_node(nodes(), "1.1.1", "1.2")
    moved = {n.id: n for n in after}["1.1.1"]
    assert (moved.parent_id, moved.level, moved.status) == ("1.2", 3, "edited")
    assert {n.id: n for n in after}["1.1.1.1"].parent_id == "1.1.1"  # the subtree came with it
    with pytest.raises(TreeError, match="already under that parent"):
        move_node(nodes(), "1.1.1", "1.1")
    with pytest.raises(TreeError, match="can only sit under a level 2"):
        move_node(nodes(), "1.1.1", "1.1.2")
    with pytest.raises(TreeError, match="cannot be moved"):
        move_node(nodes(), "1", "1.1")


def test_F4_a_move_under_its_own_descendant_is_refused() -> None:
    with pytest.raises(TreeError, match="level 1"):
        move_node(nodes(), "1.1", "1.1.1")  # a level 2 item can only sit under level 1
    deeper = nodes()
    with pytest.raises(TreeError):
        move_node(deeper, "1.1.1", "1.1.1.1")


def test_F4_a_move_that_repeats_a_name_under_the_new_parent_is_refused() -> None:
    renamed = edit_node(nodes(), "1.1.1", name="Capability 2.1", why=None)
    with pytest.raises(TreeError, match="already has that name"):
        move_node(renamed, "1.1.1", "1.2")


def test_F4_a_removal_takes_the_node_and_everything_below_it_and_never_the_root() -> None:
    after, removed = remove_node(nodes(), "1.1.1")
    assert removed == ["1.1.1", "1.1.1.1", "1.1.1.2"]
    assert [n.id for n in after if n.id.startswith("1.1.1")] == []
    with pytest.raises(TreeError, match="top level"):
        remove_node(nodes(), "1")


def test_DR3_a_change_that_breaks_the_structure_is_found_by_the_check() -> None:
    gone, _ = remove_node(nodes(), "1.1.1")
    only_two_levels = [n for n in gone if n.level <= 2]
    findings = structure_findings(only_two_levels)
    assert any("four levels" in f.reason for f in findings)


def test_F3_a_supplied_map_is_kept_as_supplied_with_no_reason_and_repeated_names_do_not_block() -> (
    None
):
    capability_map = reference_map(raw_reference_nodes())
    assert capability_map is not None
    found = structure_findings(capability_map.nodes)
    assert found == [], found
    twin = [
        *capability_map.nodes,
        capability_map.nodes[-1].model_copy(update={"id": "C1.1.1.2"}),  # same name, same parent
    ]
    assert structure_findings(twin) == []  # a supplied model is not edited to satisfy a rule


def test_R1_the_reference_adapter_reads_levels_1_to_4_drops_the_wrapper_and_changes_nothing() -> (
    None
):
    raw = raw_reference_nodes()
    capability_map = reference_map(raw)
    assert capability_map is not None
    assert [n.level for n in capability_map.nodes] == [1, 2, 3, 4]
    assert capability_map.nodes[0].parent_id is None  # its parent was the level 0 wrapper
    assert capability_map.mode == "reference" and capability_map.version is None
    assert {(n.basis, n.provenance, n.status, n.origin, n.why) for n in capability_map.nodes} == {
        ("Stated", "Manual", "supplied", "supplied", None)
    }
    assert raw == raw_reference_nodes()  # the loaded records were not touched


def test_R1_a_wrapper_alone_is_a_map_with_zero_capabilities_and_an_empty_file_is_no_map() -> None:
    only_wrapper = reference_map([{"id": "W0", "lv": 0, "name": "W", "p": None}])
    assert only_wrapper is not None and only_wrapper.nodes == []
    assert reference_map([]) is None and reference_map(None) is None
