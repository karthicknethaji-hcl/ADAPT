"""Structure verifiers (spec 02 section 4.3): one_parent and structure_four_levels with the map
checks."""

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Final, Literal

from ai.verifiers.findings import Finding
from ai.verifiers.text import norm

Origin = Literal["live", "manual", "reference_import"]

LEVELS: Final = (1, 2, 3, 4)


@dataclass(frozen=True)
class Placement:
    """Where one evidence unit sits on the capability map."""

    unit_id: str
    l3_id: str | None
    l4_ids: tuple[str, ...] = ()
    #: Why the unit has no level 3, when it has none.
    unplaced_reason: str | None = None
    origin: Origin = "live"


def one_parent(
    placements: Sequence[Placement],
    levels: Mapping[str, int],
    parent_of: Mapping[str, str],
) -> list[Finding]:
    """A unit sits on exactly one level 3 capability, and a level 4 tag is a child of that level 3.

    A unit loaded from the reference data (origin reference_import) is exempt: 21 of its units carry
    two or three level 4 tags, and the data is not edited (M2 change request, gap 22, ruling B).
    The live pipeline keeps the rule, so a live unit with two level 4 tags is rejected."""
    found: list[Finding] = []

    def reject(placement: Placement, reason: str) -> None:
        found.append(Finding("one_parent", reason, placement.unit_id))

    for placement in placements:
        if placement.origin == "reference_import":
            continue
        if placement.l3_id is None:
            if placement.l4_ids:
                reject(placement, "it has a level 4 capability but no level 3")
            elif not (placement.unplaced_reason or "").strip():
                reject(placement, "it has no level 3 capability and gives no reason")
            continue
        if placement.l3_id not in levels:
            reject(placement, f"the level 3 capability {placement.l3_id} does not exist")
            continue
        if levels[placement.l3_id] != 3:
            reject(placement, f"{placement.l3_id} is not a level 3 capability")
        if len(placement.l4_ids) > 1:
            reject(placement, f"it sits on {len(placement.l4_ids)} level 4 capabilities, not one")
        for l4_id in placement.l4_ids:
            if l4_id not in levels:
                reject(placement, f"the level 4 capability {l4_id} does not exist")
            elif levels[l4_id] != 4:
                reject(placement, f"{l4_id} is not a level 4 capability")
            elif parent_of.get(l4_id) != placement.l3_id:
                reject(placement, f"{l4_id} is not a child of {placement.l3_id}")
    return found


@dataclass(frozen=True)
class MapNode:
    id: str
    level: int
    name: str
    parent_id: str | None
    why: str


def structure_four_levels(nodes: Sequence[MapNode]) -> list[Finding]:
    """A capability map has exactly four levels, one level 1 root, unique ids, every other node
    one level below an existing parent, no repeated name under one parent, and a reason on every
    node (spec 02 section 4.3; spec 04 FRM-11)."""
    found: list[Finding] = []

    def reject(reason: str, ref: str | None = None) -> None:
        found.append(Finding("structure_four_levels", reason, ref))

    by_id: dict[str, MapNode] = {}
    for node in nodes:
        if node.id in by_id:
            reject(f"the id {node.id} is used more than once", node.id)
        else:
            by_id[node.id] = node
    present = {node.level for node in nodes}
    outside = sorted(level for level in present if level not in LEVELS)
    if outside:
        reject(f"level {outside[0]} is not one of the four levels")
    missing = [level for level in LEVELS if level not in present]
    if missing and nodes:
        reject(f"there is no node at level {missing[0]}, so the map does not reach four levels")
    roots = [node for node in nodes if node.level == 1]
    if len(roots) != 1:
        reject(f"there must be exactly one level 1 root; there are {len(roots)}")
    for node in nodes:
        if node.level == 1:
            if node.parent_id is not None:
                reject("a level 1 node has no parent", node.id)
        elif node.parent_id is None:
            reject("a node below level 1 needs a parent", node.id)
        else:
            parent = by_id.get(node.parent_id)
            if parent is None:
                reject(f"its parent {node.parent_id} does not exist", node.id)
            elif parent.level != node.level - 1:
                reject(f"its parent {node.parent_id} is not exactly one level above it", node.id)
        if not node.why.strip():
            reject("it gives no reason for being on the map", node.id)
    siblings: Counter[tuple[str | None, str]] = Counter(
        (node.parent_id, norm(node.name)) for node in nodes
    )
    for node in nodes:
        if siblings[(node.parent_id, norm(node.name))] > 1:
            reject("another node under the same parent has the same name", node.id)
    return found
