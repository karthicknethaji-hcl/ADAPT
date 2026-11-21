"""Map-check verifiers for the Frame prompts (spec 02 section 4.3; spec 04 FRM-11, FRM-16, FRM-22).

A prompt's meta.json names its verifiers one by one, so each rule of `structure_four_levels` also
exists here as a narrow verifier under the name the prompt uses. The narrow ones call the same rule
functions as `structure_four_levels` (structure.py), so each rule has one definition.

p04.generate_capability_map: single_root, parent_exists_one_level_up, unique_ids,
no_duplicate_names_under_one_parent, why_present, framework_null_or_named_with_why.
p12.refine_map: parents_exist_one_level_up, levels_preserved, targets_within_scope,
removes_node_count_matches, evidence_quotes_verified_if_present.

A reason names the rule and the node id or position, and never repeats text a model wrote: not a
node name, not a quote. An id a model wrote is cut at 40 characters in a reason.
"""

from collections.abc import Iterable, Mapping, Sequence
from typing import Final

from pydantic import JsonValue

from ai.verifiers.findings import Finding
from ai.verifiers.structure import (
    SIBLING_NAME_REASON,
    MapNode,
    duplicate_id_issues,
    duplicate_name_ids,
    index_by_id,
    parent_issue,
    root_issue,
    shown,
    why_issue,
)
from ai.verifiers.text import quote_ok

#: An id a model wrote is shown in a reason at most this long.
MAX_ID_SHOWN: Final = 40
#: The longest framework name the schema allows (p04 schema, framework.name).
MAX_FRAMEWORK_NAME_CHARS: Final = 120
#: The only basis a framework may have: the model names it from general knowledge (FRM-22).
FRAMEWORK_BASIS: Final = "General knowledge"


def _id(text: str) -> str:
    return shown(text, MAX_ID_SHOWN)


def _parent_findings(verifier: str, nodes: Sequence[MapNode]) -> list[Finding]:
    by_id = index_by_id(nodes)
    found: list[Finding] = []
    for node in nodes:
        problem = parent_issue(node, by_id, MAX_ID_SHOWN)
        if problem is not None:
            found.append(Finding(verifier, problem, node.id))
    return found


# --- p04.generate_capability_map ----------------------------------------------------------------


def single_root(nodes: Sequence[MapNode]) -> list[Finding]:
    """There is exactly one level 1 node."""
    problem = root_issue(nodes)
    return [] if problem is None else [Finding("single_root", problem)]


def parent_exists_one_level_up(nodes: Sequence[MapNode]) -> list[Finding]:
    """A level 1 node has no parent; every other node has a parent that exists, exactly one level
    above it."""
    return _parent_findings("parent_exists_one_level_up", nodes)


def unique_ids(nodes: Sequence[MapNode]) -> list[Finding]:
    """No two nodes have the same id."""
    return [
        Finding("unique_ids", reason, node_id)
        for reason, node_id in duplicate_id_issues(nodes, MAX_ID_SHOWN)
    ]


def no_duplicate_names_under_one_parent(nodes: Sequence[MapNode]) -> list[Finding]:
    """No two nodes under one parent have the same name once compared with `norm` (case,
    spacing and punctuation ignored)."""
    return [
        Finding("no_duplicate_names_under_one_parent", SIBLING_NAME_REASON, node_id)
        for node_id in duplicate_name_ids(nodes)
    ]


def why_present(nodes: Sequence[MapNode]) -> list[Finding]:
    """Every node gives a reason for being on the map that is not blank."""
    found: list[Finding] = []
    for node in nodes:
        problem = why_issue(node)
        if problem is not None:
            found.append(Finding("why_present", problem, node.id))
    return found


def framework_null_or_named_with_why(framework: Mapping[str, JsonValue]) -> list[Finding]:
    """The framework block is honest (FRM-22): `name` is null (no recognised framework used) or a
    non-blank name of at most 120 characters; `why` is always a non-blank sentence; `basis` is
    "General knowledge"; `verify_externally` is true. Whether a named framework exists is not
    something a script can decide, so it is shown as "verify externally", never checked here."""
    found: list[Finding] = []

    def reject(reason: str) -> None:
        found.append(Finding("framework_null_or_named_with_why", reason, "framework"))

    if "name" not in framework:
        reject("framework.name is missing; it must be a name or null")
    else:
        name = framework["name"]
        if name is not None:
            if not isinstance(name, str):
                reject("framework.name is neither text nor null")
            elif not name.strip():
                reject("framework.name is blank; use null when no framework was used")
            elif len(name) > MAX_FRAMEWORK_NAME_CHARS:
                reject(f"framework.name is longer than {MAX_FRAMEWORK_NAME_CHARS} characters")
    why = framework.get("why")
    if not isinstance(why, str):
        reject("framework.why is missing; it must say why this framework, or none, was chosen")
    elif not why.strip():
        reject("framework.why is blank; it must say why this framework, or none, was chosen")
    if framework.get("basis") != FRAMEWORK_BASIS:
        reject(f'framework.basis must be "{FRAMEWORK_BASIS}"')
    if framework.get("verify_externally") is not True:
        reject("framework.verify_externally must be true")
    return found


# --- p12.refine_map -----------------------------------------------------------------------------


def parents_exist_one_level_up(nodes: Sequence[MapNode]) -> list[Finding]:
    """The same rule as `parent_exists_one_level_up`, reported under the name p12.refine_map uses.
    It is applied to the map as it would be after a proposal is applied."""
    return _parent_findings("parents_exist_one_level_up", nodes)


def levels_preserved(before: Mapping[str, int], after: Mapping[str, int]) -> list[Finding]:
    """Every node id in both maps is at the same level in both: a move keeps a node's level. An id
    in only one of the maps is not this verifier's concern (a node added or removed). Each changed
    id is reported, in the order of `before`."""
    return [
        Finding(
            "levels_preserved",
            f"the node would move from level {level} to level {after[node_id]}; "
            "a move keeps a node's level",
            node_id,
        )
        for node_id, level in before.items()
        if node_id in after and after[node_id] != level
    ]


def _inside_scope(target: str, scope: frozenset[str], parent_of: Mapping[str, str | None]) -> bool:
    """The target is a scope id, or has one among its ancestors. The walk stops on a cycle."""
    seen: set[str] = set()
    current: str | None = target
    while current is not None and current not in seen:
        if current in scope:
            return True
        seen.add(current)
        current = parent_of.get(current)
    return False


def targets_within_scope(
    target_ids: Sequence[str],
    scope_ids: Sequence[str],
    parent_of: Mapping[str, str | None],
) -> list[Finding]:
    """Each target is a node on the map and lies inside the scope the user chose.

    `parent_of` holds every node id on the map as a key, with its parent's id (None for the root).
    An empty `scope_ids` means the whole map. Otherwise a target must be a scope id or a descendant
    of one. An id that is not a key of `parent_of` is a finding. The caller may use this for a
    proposal's new_parent_id too, after taking out the temporary ids of nodes the proposal adds."""
    scope = frozenset(scope_ids)
    found: list[Finding] = []
    for target in target_ids:
        if target not in parent_of:
            found.append(
                Finding(
                    "targets_within_scope",
                    f"the target {_id(target)} is not a node on the map",
                    target,
                )
            )
        elif scope and not _inside_scope(target, scope, parent_of):
            found.append(
                Finding(
                    "targets_within_scope",
                    f"the target {_id(target)} is outside the scope of this request",
                    target,
                )
            )
    return found


def removes_node_count_matches(declared: int | None, removed_ids: Sequence[str]) -> list[Finding]:
    """The number of nodes a proposal says it removes equals the number the caller computed.

    `removed_ids` is every node the proposal takes out: each target and everything under it. A
    node counted twice counts once. A removal with no declared count is a finding, and so is a
    declared count with nothing removed (a remove, merge or split proposal that removes nothing
    is itself wrong)."""
    removed = len(set(removed_ids))
    if declared is None:
        if removed == 0:
            return []
        return [
            Finding(
                "removes_node_count_matches",
                f"the proposal removes {removed} node(s) but does not say how many",
            )
        ]
    if removed == 0:
        return [
            Finding(
                "removes_node_count_matches",
                f"the proposal says it removes {declared} node(s) but removes none",
            )
        ]
    if declared != removed:
        return [
            Finding(
                "removes_node_count_matches",
                f"the proposal says it removes {declared} node(s) but removes {removed}",
            )
        ]
    return []


def _evidence_findings(
    index: int, item: Mapping[str, str], sources: Mapping[str, str]
) -> Iterable[Finding]:
    ref = f"evidence item {index}"
    missing = [
        key for key in ("source_id", "location", "quote") if not isinstance(item.get(key), str)
    ]
    if missing:
        return [
            Finding(
                "evidence_quotes_verified_if_present",
                f"{ref} has no {', no '.join(missing)}",
                ref,
            )
        ]
    source_id = item["source_id"]
    if source_id not in sources:
        return [
            Finding(
                "evidence_quotes_verified_if_present",
                f"{ref} cites a source that was not supplied: no such source",
                ref,
            )
        ]
    return [
        Finding("evidence_quotes_verified_if_present", f"{ref}: {finding.reason}", ref)
        for finding in quote_ok(item["quote"], sources[source_id], unit_ref=ref)
    ]


def evidence_quotes_verified_if_present(
    evidence: Sequence[Mapping[str, str]], sources: Mapping[str, str]
) -> list[Finding]:
    """Evidence is optional; when a proposal carries it, each item has a source_id, a location and
    a quote, the source was supplied, and the quote is found in that source (`quote_ok`). With no
    evidence the check passes. Frame has no uploaded documents yet, so with `sources` empty any
    evidence fails: the model was told to cite only what it was given. Positions count from 1."""
    found: list[Finding] = []
    for index, item in enumerate(evidence, start=1):
        found.extend(_evidence_findings(index, item, sources))
    return found
