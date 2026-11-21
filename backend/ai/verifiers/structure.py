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


# --- The map rules: one definition each --------------------------------------------------------
# structure_four_levels runs all of them. The narrow verifiers in mapchecks.py (the ones a prompt's
# meta.json names one by one) run one each, through these same functions, so a rule cannot mean one
# thing in the whole check and another in its narrow view. They are not exported from the package.

SIBLING_NAME_REASON: Final = "another node under the same parent has the same name"
NO_REASON_REASON: Final = "it gives no reason for being on the map"


def shown(text: str, limit: int | None) -> str:
    """An id as it appears in a reason. A reason may carry an id a model wrote, never more: an id
    longer than `limit` is cut and marked. A `limit` of None leaves the id whole."""
    if limit is None or len(text) <= limit:
        return text
    return text[:limit] + "…"


def index_by_id(nodes: Sequence[MapNode]) -> dict[str, MapNode]:
    """The nodes by id. When an id is used twice, the first node keeps it."""
    by_id: dict[str, MapNode] = {}
    for node in nodes:
        by_id.setdefault(node.id, node)
    return by_id


def duplicate_id_issues(
    nodes: Sequence[MapNode], limit: int | None = None
) -> list[tuple[str, str]]:
    """(reason, node id) for every node whose id an earlier node already has."""
    seen: set[str] = set()
    issues: list[tuple[str, str]] = []
    for node in nodes:
        if node.id in seen:
            issues.append((f"the id {shown(node.id, limit)} is used more than once", node.id))
        seen.add(node.id)
    return issues


def root_issue(nodes: Sequence[MapNode]) -> str | None:
    """Why the map does not have exactly one level 1 root, or None."""
    roots = sum(1 for node in nodes if node.level == 1)
    if roots == 1:
        return None
    return f"there must be exactly one level 1 root; there are {roots}"


def parent_issue(
    node: MapNode, by_id: Mapping[str, MapNode], limit: int | None = None
) -> str | None:
    """Why the node's parent is wrong, or None: a level 1 node has none, any other node has one
    that exists exactly one level above it."""
    if node.level == 1:
        return "a level 1 node has no parent" if node.parent_id is not None else None
    if node.parent_id is None:
        return "a node below level 1 needs a parent"
    parent = by_id.get(node.parent_id)
    if parent is None:
        return f"its parent {shown(node.parent_id, limit)} does not exist"
    if parent.level != node.level - 1:
        return f"its parent {shown(node.parent_id, limit)} is not exactly one level above it"
    return None


def why_issue(node: MapNode) -> str | None:
    """Why the node's reason for being on the map is missing, or None."""
    return NO_REASON_REASON if not node.why.strip() else None


def duplicate_name_ids(nodes: Sequence[MapNode]) -> list[str]:
    """The id of every node that shares its name (compared with `norm`) with another node under
    the same parent, in node order."""
    siblings: Counter[tuple[str | None, str]] = Counter(
        (node.parent_id, norm(node.name)) for node in nodes
    )
    return [node.id for node in nodes if siblings[(node.parent_id, norm(node.name))] > 1]


def structure_four_levels(nodes: Sequence[MapNode]) -> list[Finding]:
    """A capability map has exactly four levels, one level 1 root, unique ids, every other node
    one level below an existing parent, no repeated name under one parent, and a reason on every
    node (spec 02 section 4.3; spec 04 FRM-11)."""
    found: list[Finding] = []

    def reject(reason: str, ref: str | None = None) -> None:
        found.append(Finding("structure_four_levels", reason, ref))

    by_id = index_by_id(nodes)
    for reason, ref in duplicate_id_issues(nodes):
        reject(reason, ref)
    present = {node.level for node in nodes}
    outside = sorted(level for level in present if level not in LEVELS)
    if outside:
        reject(f"level {outside[0]} is not one of the four levels")
    missing = [level for level in LEVELS if level not in present]
    if missing and nodes:
        reject(f"there is no node at level {missing[0]}, so the map does not reach four levels")
    problem = root_issue(nodes)
    if problem is not None:
        reject(problem)
    for node in nodes:
        problem = parent_issue(node, by_id)
        if problem is not None:
            reject(problem, node.id)
        problem = why_issue(node)
        if problem is not None:
            reject(problem, node.id)
    for node_id in duplicate_name_ids(nodes):
        reject(SIBLING_NAME_REASON, node_id)
    return found
