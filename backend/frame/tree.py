"""Pure rules for changing a capability map (spec 04 FRM-17, FRM-11; M4 plan DR-3).

Nothing here reads a file or the clock. Every change takes the nodes and returns new nodes, and
refuses with a TreeError that says why and that nothing changed. The caller runs the structure check
on the result before it keeps it (DR-3: a change that would break the structure is refused).

Ids are identities. A new node gets `<parent id>.<next free number>`, a moved node keeps its id, and
nothing is renumbered (M4 plan, section 4).
"""

from collections.abc import Collection, Sequence
from typing import Final, Literal

from ai.verifiers import Finding, MapNode, norm, structure_four_levels
from app.actor import LOCAL_ACTOR
from frame.models import CapabilityNode, NodeSource

MAX_NAME_CHARS: Final = 120
MAX_WHY_CHARS: Final = 300
LOWEST_LEVEL: Final = 4
_LEVEL_BELOW: Final[dict[int, Literal[2, 3, 4]]] = {1: 2, 2: 3, 3: 4}


class TreeError(Exception):
    """A change was refused. The message says why and that nothing was changed."""


def by_id(nodes: Sequence[CapabilityNode]) -> dict[str, CapabilityNode]:
    return {node.id: node for node in nodes}


def children_ids(nodes: Sequence[CapabilityNode]) -> dict[str | None, list[str]]:
    """Each parent's children, in the order the nodes are stored."""
    found: dict[str | None, list[str]] = {}
    for node in nodes:
        found.setdefault(node.parent_id, []).append(node.id)
    return found


def descendants(nodes: Sequence[CapabilityNode], node_id: str) -> list[str]:
    """The ids below a node, depth first, parents before children."""
    children = children_ids(nodes)
    found: list[str] = []
    stack = list(reversed(children.get(node_id, [])))
    while stack:
        current = stack.pop()
        found.append(current)
        stack.extend(reversed(children.get(current, [])))
    return found


def level_counts(nodes: Sequence[CapabilityNode]) -> dict[int, int]:
    counts = {1: 0, 2: 0, 3: 0, 4: 0}
    for node in nodes:
        counts[node.level] += 1
    return counts


def tree_order(nodes: Sequence[CapabilityNode]) -> list[CapabilityNode]:
    """Parents before children, siblings in stored order. A node whose parent is missing is left
    out here and is found by the structure check."""
    lookup = by_id(nodes)
    children = children_ids(nodes)
    ordered: list[CapabilityNode] = []
    for root_id in children.get(None, []):
        ordered.append(lookup[root_id])
        ordered.extend(lookup[child] for child in descendants(nodes, root_id))
    return ordered


def verifier_nodes(nodes: Sequence[CapabilityNode]) -> list[MapNode]:
    """The nodes as the verifiers read them. A supplied node has no reason of its own, so it is
    given a stand-in reason and a name made unique by its id for this check only: a supplied model
    is kept as supplied, and neither the missing reason nor a repeated sibling name may block it.
    Nothing here is stored."""
    checked: list[MapNode] = []
    for node in nodes:
        supplied = node.origin == "supplied"
        why = node.why if node.why and node.why.strip() else ("supplied" if supplied else "")
        name = f"{node.name}\u0000{node.id}" if supplied else node.name
        checked.append(MapNode(node.id, node.level, name, node.parent_id, why))
    return checked


def structure_findings(nodes: Sequence[CapabilityNode]) -> list[Finding]:
    """The structure check over a stored map (FRM-11). An empty list is a pass."""
    return structure_four_levels(verifier_nodes(nodes))


def describe_findings(findings: Sequence[Finding], limit: int = 3) -> str:
    """The first findings in words, with node ids and rules only, never a node's text."""
    shown = [
        f"{finding.reason} ({finding.unit_ref})" if finding.unit_ref else finding.reason
        for finding in findings[:limit]
    ]
    more = len(findings) - len(shown)
    return "; ".join(shown) + (f"; and {more} more" if more > 0 else "")


# --- changes --------------------------------------------------------------------------------


def _clean_name(name: str) -> str:
    cleaned = " ".join(name.split())
    if not cleaned:
        raise TreeError("Enter a name. Nothing was changed.")
    if len(cleaned) > MAX_NAME_CHARS:
        raise TreeError(
            f"The name is longer than {MAX_NAME_CHARS} characters. Nothing was changed."
        )
    if not cleaned.isprintable():
        raise TreeError("The name has a character that cannot be shown. Nothing was changed.")
    return cleaned


def _clean_why(why: str) -> str:
    cleaned = " ".join(why.split())
    if len(cleaned) > MAX_WHY_CHARS:
        raise TreeError(
            f"The reason it is here is longer than {MAX_WHY_CHARS} characters. Nothing was changed."
        )
    if cleaned and not cleaned.isprintable():
        raise TreeError("The text has a character that cannot be shown. Nothing was changed.")
    return cleaned


def _get(nodes: Sequence[CapabilityNode], node_id: str) -> CapabilityNode:
    node = by_id(nodes).get(node_id)
    if node is None:
        raise TreeError("That item is not on the map. Nothing was changed.")
    return node


def _no_sibling_with_name(
    nodes: Sequence[CapabilityNode], parent_id: str | None, name: str, *, ignoring: str | None
) -> None:
    wanted = norm(name)
    for node in nodes:
        if node.parent_id == parent_id and node.id != ignoring and norm(node.name) == wanted:
            raise TreeError(
                "Another item under the same parent already has that name. Nothing was changed."
            )


def _replace(
    nodes: Sequence[CapabilityNode], updates: dict[str, CapabilityNode]
) -> list[CapabilityNode]:
    return [updates.get(node.id, node) for node in nodes]


def edited(node: CapabilityNode, **changes: object) -> CapabilityNode:
    """The node after a person changed it: status edited, provenance Edited, revision up by one."""
    return node.model_copy(
        update={**changes, "status": "edited", "provenance": "Edited", "version": node.version + 1}
    )


def edit_node(
    nodes: Sequence[CapabilityNode], node_id: str, *, name: str | None, why: str | None
) -> list[CapabilityNode]:
    """Change a node's name and, or, its reason (FRM-17). At least one must change."""
    node = _get(nodes, node_id)
    new_name = node.name if name is None else _clean_name(name)
    new_why = node.why if why is None else (_clean_why(why) or None)
    if new_name == node.name and new_why == node.why:
        raise TreeError("Nothing about this item changed. Nothing was changed.")
    if new_name != node.name:
        _no_sibling_with_name(nodes, node.parent_id, new_name, ignoring=node.id)
    return _replace(nodes, {node.id: edited(node, name=new_name, why=new_why)})


def next_child_id(
    nodes: Sequence[CapabilityNode], parent_id: str, retired: Collection[str] = ()
) -> str:
    """`<parent id>.<n>` with the next free number under the parent. `retired` holds ids that were
    used once and are gone (removed items): they are never given out again, so the change log and
    later links to an id keep meaning the item they named."""
    taken = {node.id for node in nodes} | set(retired)
    prefix = f"{parent_id}."
    highest = 0
    for used in taken:
        if used.startswith(prefix):
            tail = used[len(prefix) :]
            if tail.isdecimal():
                highest = max(highest, int(tail))
    number = highest + 1
    while f"{prefix}{number}" in taken:
        number += 1
    return f"{prefix}{number}"


def add_node(
    nodes: Sequence[CapabilityNode],
    parent_id: str,
    *,
    name: str,
    why: str,
    retired: Collection[str] = (),
) -> tuple[list[CapabilityNode], CapabilityNode]:
    """Add a child under a node (FRM-17). The new node is a person's own: origin added, basis
    Stated (the consultant states it), provenance Manual, status edited."""
    parent = _get(nodes, parent_id)
    if parent.level >= LOWEST_LEVEL:
        raise TreeError(
            "Level 4 is the lowest level, so nothing can be added below it. Nothing was changed."
        )
    clean = _clean_name(name)
    reason = _clean_why(why)
    if not reason:
        raise TreeError("Say why the item belongs on the map. Nothing was changed.")
    _no_sibling_with_name(nodes, parent.id, clean, ignoring=None)
    created = CapabilityNode(
        id=next_child_id(nodes, parent.id, retired),
        level=_LEVEL_BELOW[parent.level],
        name=clean,
        parent_id=parent.id,
        why=reason,
        status="edited",
        origin="added",
        basis="Stated",
        provenance="Manual",
        verification="Not recorded",
        source=NodeSource(kind="person", ref=LOCAL_ACTOR),
    )
    return [*nodes, created], created


def move_node(
    nodes: Sequence[CapabilityNode], node_id: str, new_parent_id: str
) -> list[CapabilityNode]:
    """Move a node, with everything below it, under another parent one level above it (FRM-17).
    The node keeps its id and its level."""
    node = _get(nodes, node_id)
    parent = _get(nodes, new_parent_id)
    if node.level == 1:
        raise TreeError("The top level cannot be moved. Nothing was changed.")
    if parent.id == node.parent_id:
        raise TreeError("It is already under that parent. Nothing was changed.")
    if parent.level != node.level - 1:
        raise TreeError(
            f"A level {node.level} item can only sit under a level {node.level - 1} item. "
            "Nothing was changed."
        )
    if parent.id == node.id or parent.id in descendants(nodes, node.id):
        raise TreeError("An item cannot be moved under itself. Nothing was changed.")
    _no_sibling_with_name(nodes, parent.id, node.name, ignoring=node.id)
    return _replace(nodes, {node.id: edited(node, parent_id=parent.id)})


def remove_node(
    nodes: Sequence[CapabilityNode], node_id: str
) -> tuple[list[CapabilityNode], list[str]]:
    """Remove a node and everything below it (FRM-17). Returns the nodes left and the ids removed,
    the node first. The top level cannot be removed."""
    node = _get(nodes, node_id)
    if node.level == 1:
        raise TreeError("The top level cannot be removed. Nothing was changed.")
    removed = [node.id, *descendants(nodes, node.id)]
    gone = set(removed)
    return [kept for kept in nodes if kept.id not in gone], removed


def confirmed(nodes: Sequence[CapabilityNode]) -> list[CapabilityNode]:
    """Every node as part of a confirmed baseline (FRM-18)."""
    return [node.model_copy(update={"status": "confirmed"}) for node in nodes]
