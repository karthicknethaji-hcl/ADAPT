"""Pure rules for Refine with AI on the capability map (spec 04 FRM-16; spec 02 AIS-18, AIS-19; the
p12.refine_map prompt).

The model PROPOSES, scripts VERIFY, a person APPLIES. Nothing here reads a file, the clock or the
network, and nothing changes the map on its own: `apply_proposal` takes the nodes and returns new
nodes, and the caller keeps them only after the person chose Apply.

A proposal is checked against the map as it WOULD be after Apply (a copy), by the verifiers the
prompt names, and by the structure check of the whole map (four levels, DR-3). A proposal that fails
any of them is not offered. A reason names the rule and the node ids, and never repeats text the
model wrote (backend rules; mapchecks.py).

Evidence is never offered in Frame: no document exists to verify a quote against, so a proposal that
carries any is rejected by `evidence_quotes_verified_if_present` with no sources.
"""

from collections.abc import Collection, Mapping, Sequence
from typing import Final

from ai.verifiers import (
    DEFAULT_FORBIDDEN_TERMS,
    Finding,
    MapNode,
    evidence_quotes_verified_if_present,
    forbidden_terms_absent,
    levels_preserved,
    no_duplicate_names_under_one_parent,
    parents_exist_one_level_up,
    removes_node_count_matches,
    structure_four_levels,
    targets_within_scope,
)
from ai.verifiers.ran import VerifierRun
from ai.verifiers.structure import shown
from frame import tree
from frame.chat import StoredNewNode, StoredProposal
from frame.models import CapabilityNode, NodeSource

WHOLE_MAP: Final = "Whole map"
#: A model-written id shown in a reason is cut at this length, as the verifiers do.
_ID_SHOWN: Final = 40
_NUMBER_WORDS: Final = (
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
)
_BELOW: Final = {
    2: ("group", "groups"),
    3: ("capability", "capabilities"),
    4: ("sub-capability", "sub-capabilities"),
}
_NAMES_SHOWN: Final = 8


class ProposalError(Exception):
    """A proposal cannot be applied as it stands. The message names the rule, never the model's
    text. `check_proposal` finds these first, so Apply meets one only if the map moved."""


# --- the scope the model is given -----------------------------------------------------------------


def root_ids(nodes: Sequence[CapabilityNode]) -> list[str]:
    return [node.id for node in nodes if node.level == 1]


def scope_label(nodes: Sequence[CapabilityNode], scope_ids: Sequence[str]) -> str:
    """ "Whole map" when the scope is the root (or nothing was chosen), else each chosen node as
    "<id> <name>"."""
    roots = root_ids(nodes)
    if not scope_ids or (len(roots) == 1 and list(scope_ids) == roots):
        return WHOLE_MAP
    lookup = tree.by_id(nodes)
    return "; ".join(
        f"{node_id} {lookup[node_id].name}" if node_id in lookup else node_id
        for node_id in scope_ids
    )


def nodes_for_prompt(
    nodes: Sequence[CapabilityNode], scope_ids: Sequence[str]
) -> list[CapabilityNode]:
    """The nodes in scope (each scope node and everything below it) and their ancestors for
    context, parents before children. An empty scope is the whole map."""
    if not scope_ids:
        return tree.tree_order(nodes)
    lookup = tree.by_id(nodes)
    wanted: set[str] = set()
    for scope_id in scope_ids:
        if scope_id not in lookup:
            continue
        wanted.add(scope_id)
        wanted.update(tree.descendants(nodes, scope_id))
        seen: set[str] = set()
        current = lookup[scope_id].parent_id
        while current is not None and current in lookup and current not in seen:
            seen.add(current)
            wanted.add(current)
            current = lookup[current].parent_id
    return [node for node in tree.tree_order(nodes) if node.id in wanted]


# --- the shape of a proposal ----------------------------------------------------------------------


def _clean(text: str) -> str:
    return " ".join(text.split())


def _text_problem(text: str, what: str, limit: int) -> str | None:
    cleaned = _clean(text)
    if not cleaned:
        return f"{what} is blank"
    if len(cleaned) > limit:
        return f"{what} is longer than {limit} characters"
    if not cleaned.isprintable():
        return f"{what} has a character that cannot be shown"
    return None


def new_roots(proposal: StoredProposal) -> list[StoredNewNode]:
    """The new nodes that hang from a node already on the map: the nodes the proposal adds first,
    in the order written. Their own children are the other new nodes."""
    temps = {new.temp_id for new in proposal.new_nodes}
    return [new for new in proposal.new_nodes if new.parent_id not in temps]


def proposal_problems(nodes: Sequence[CapabilityNode], proposal: StoredProposal) -> list[str]:
    """Why a proposal cannot be applied however the map looks: a field its operation needs is
    missing, or it changes nothing. These are failures of the unit's own form."""
    lookup = tree.by_id(nodes)
    op, targets = proposal.op, proposal.target_ids
    problems: list[str] = []
    if op in ("rename", "move", "split") and len(targets) != 1:
        problems.append(f"a {op} proposal needs exactly one target")
    elif op == "merge" and len(targets) < 2:
        problems.append("a merge proposal needs at least two targets")
    elif op == "remove" and not targets:
        problems.append("a remove proposal needs at least one target")
    only = lookup.get(targets[0]) if len(targets) == 1 else None
    if op == "rename":
        if proposal.new_name is None:
            problems.append("a rename proposal needs a new name")
        else:
            problem = _text_problem(proposal.new_name, "the new name", tree.MAX_NAME_CHARS)
            if problem is not None:
                problems.append(problem)
            elif only is not None and _clean(proposal.new_name) == only.name:
                problems.append("the new name is the same as the current name")
    if op == "move":
        if proposal.new_parent_id is None:
            problems.append("a move proposal needs a new parent")
        elif only is not None and only.parent_id == proposal.new_parent_id:
            problems.append("the item is already under that parent")
    if op in ("add", "split", "merge"):
        if not proposal.new_nodes:
            problems.append(f"a {op} proposal needs new items")
        elif op == "split" and len(proposal.new_nodes) < 2:
            problems.append("a split proposal needs at least two new items")
    elif proposal.new_nodes:
        problems.append(f"a {op} proposal must not carry new items")
    temps = [new.temp_id for new in proposal.new_nodes]
    if len(set(temps)) != len(temps):
        problems.append("two new items share a temporary id")
    for new in proposal.new_nodes:
        ref = shown(new.temp_id, _ID_SHOWN)
        for what, text, limit in (
            (f"the name of new item {ref}", new.name, tree.MAX_NAME_CHARS),
            (f"the reason for new item {ref}", new.why, tree.MAX_WHY_CHARS),
        ):
            problem = _text_problem(text, what, limit)
            if problem is not None:
                problems.append(problem)
    return problems


# --- applying -------------------------------------------------------------------------------------


def _assign_new_nodes(
    pool: list[CapabilityNode],
    proposal: StoredProposal,
    run_id: str,
    prompt_ref: str,
    retired: Collection[str],
) -> list[CapabilityNode]:
    """The proposal's new nodes with real ids: `<parent id>.<next free number>`, parents first, so
    a new node under another new node gets that node's real id as its parent. `pool` holds every id
    that is taken (the nodes before the change, removed ones included, so no id is used again) and
    is extended as ids are given out. A new node whose parent is neither on the map nor another new
    node keeps its parent as written and its temporary id, and the structure check names it."""
    temps = {new.temp_id for new in proposal.new_nodes}
    assigned: dict[str, str] = {}
    created: list[CapabilityNode] = []
    waiting = list(proposal.new_nodes)

    def make(new: StoredNewNode, node_id: str, parent_id: str) -> CapabilityNode:
        return CapabilityNode(
            id=node_id,
            level=new.level,
            name=_clean(new.name),
            parent_id=parent_id,
            why=_clean(new.why),
            status="refined",
            origin="generated",
            basis="Inferred",
            provenance="Edited",
            verification="verified",
            source=NodeSource(kind="run", ref=run_id, location=prompt_ref),
        )

    progressed = True
    while waiting and progressed:
        progressed = False
        for new in list(waiting):
            if new.parent_id in temps and new.parent_id not in assigned:
                continue  # its parent is a new node that has no id yet
            parent_id = assigned.get(new.parent_id, new.parent_id)
            node = make(new, tree.next_child_id(pool, parent_id, retired), parent_id)
            pool.append(node)
            created.append(node)
            assigned[new.temp_id] = node.id
            waiting.remove(new)
            progressed = True
    for new in waiting:  # a cycle, or a parent that never gets an id
        node = make(new, new.temp_id, new.parent_id)
        created.append(node)
    return created


def _removed_ids(nodes: Sequence[CapabilityNode], target_ids: Sequence[str]) -> list[str]:
    """Each target and everything below it, in the order written, each id once."""
    lookup = tree.by_id(nodes)
    found: dict[str, None] = {}
    for target in target_ids:
        if target in lookup:
            found[target] = None
            for below in tree.descendants(nodes, target):
                found[below] = None
    return list(found)


def apply_proposal(
    nodes: Sequence[CapabilityNode],
    proposal: StoredProposal,
    run_id: str,
    prompt_ref: str,
    retired: Collection[str] = (),
) -> tuple[list[CapabilityNode], list[str], list[str]]:
    """The map as it is after the proposal is applied: (new nodes, touched ids, removed ids).
    `retired` are ids used once and gone; a new node never takes one.

    Touched ids are the nodes created or changed, which are marked refined with provenance Edited
    (FRM-16). Removed ids are every node taken out, a target and everything below it. A rename or
    move keeps the node's id and level; a new node gets `<parent id>.<next free number>`; a split or
    merge removes its targets with their subtrees and adds its new nodes, and the children are
    divided as the new nodes say. Raises ProposalError if the proposal cannot be applied to these
    nodes; nothing is changed then."""
    problems = proposal_problems(nodes, proposal)
    if problems:
        raise ProposalError(problems[0])
    lookup = tree.by_id(nodes)
    if any(target not in lookup for target in proposal.target_ids):
        raise ProposalError("a target is not on the map")
    op = proposal.op

    def revised(node: CapabilityNode, **changes: object) -> CapabilityNode:
        return node.model_copy(
            update={
                **changes,
                "status": "refined",
                "provenance": "Edited",
                "version": node.version + 1,
            }
        )

    if op in ("rename", "move"):
        target = lookup[proposal.target_ids[0]]
        if op == "rename":
            assert proposal.new_name is not None  # proposal_problems checked it
            changed = revised(target, name=_clean(proposal.new_name))
        else:
            if proposal.new_parent_id is None or proposal.new_parent_id not in lookup:
                raise ProposalError("the new parent is not on the map")
            changed = revised(target, parent_id=proposal.new_parent_id)
        return [changed if node.id == target.id else node for node in nodes], [target.id], []
    removed = _removed_ids(nodes, proposal.target_ids) if op in ("remove", "split", "merge") else []
    gone = set(removed)
    kept = [node for node in nodes if node.id not in gone]
    created = (
        _assign_new_nodes(list(nodes), proposal, run_id, prompt_ref, retired)
        if op in ("add", "split", "merge")
        else []
    )
    return [*kept, *created], [node.id for node in created], removed


# --- checking -------------------------------------------------------------------------------------


def _proposal_texts(proposal: StoredProposal) -> dict[str, str]:
    """Every string the model wrote in a proposal, by where it is."""
    texts: dict[str, str] = {"reason": proposal.reason}
    if proposal.new_name is not None:
        texts["new_name"] = proposal.new_name
    for new in proposal.new_nodes:
        ref = shown(new.temp_id, _ID_SHOWN)
        texts[f"new item {ref} name"] = new.name
        texts[f"new item {ref} why"] = new.why
    return texts


def _for_proposal(
    findings: Sequence[Finding], proposal_id: str, *, name_ref: bool = False, node_ref: bool = False
) -> list[Finding]:
    """The findings as findings about the proposal: its id is the unit, and the node or the text
    the finding was about is put into the reason, so the reason still says where."""
    out: list[Finding] = []
    for finding in findings:
        reason = finding.reason
        if finding.unit_ref is not None and (name_ref or node_ref):
            where = f"node {finding.unit_ref}" if node_ref else finding.unit_ref
            reason = f"{where}: {reason}"
        out.append(Finding(finding.verifier, reason, proposal_id, finding.action))
    return out


def _scope_checked_ids(proposal: StoredProposal, nodes: Sequence[CapabilityNode]) -> list[str]:
    """The ids the scope check covers: the targets, the new parent, and for an add, split or merge
    the existing parent of each new node. A split or merge replaces its targets, so the new items
    sit where the targets sat: the targets' own parent is allowed even above the scope."""
    lookup = tree.by_id(nodes)
    ids = [*proposal.target_ids]
    if proposal.new_parent_id is not None and proposal.op not in ("rename", "remove"):
        ids.append(proposal.new_parent_id)
    if proposal.op in ("add", "split", "merge"):
        temps = {new.temp_id for new in proposal.new_nodes}
        replaced = (
            {lookup[t].parent_id for t in proposal.target_ids if t in lookup}
            if proposal.op in ("split", "merge")
            else set()
        )
        ids.extend(
            new.parent_id
            for new in proposal.new_nodes
            if new.parent_id not in temps and new.parent_id not in replaced
        )
    return list(dict.fromkeys(ids))


def _levels(nodes: Sequence[CapabilityNode]) -> dict[str, int]:
    return {node.id: node.level for node in nodes}


def _as_checked(nodes: Sequence[CapabilityNode]) -> list[MapNode]:
    """The nodes with the names as they are. A supplied map may repeat a sibling name and is kept as
    supplied (tree.verifier_nodes), so a NEW repeat is found by comparing with the map before."""
    return [MapNode(n.id, n.level, n.name, n.parent_id, n.why or "") for n in nodes]


def check_proposal(
    nodes: Sequence[CapabilityNode],
    proposal: StoredProposal,
    scope_ids: Sequence[str],
    *,
    evidence: Sequence[Mapping[str, str]] = (),
    forbidden: Sequence[str] = DEFAULT_FORBIDDEN_TERMS,
    run: VerifierRun | None = None,
) -> list[Finding]:
    """Every check the p12.refine_map prompt names, over one proposal. An empty list is a pass.

    The proposal is applied to a COPY, and the result is checked: parents one level up, levels
    preserved, no repeated sibling name, the structure of the whole map (four levels), and for a
    remove the number of nodes it says it removes. The targets and the new parent must lie inside
    `scope_ids` ([] or the root means the whole map). The text the model wrote must hold no
    excluded term, and no evidence may be present (nothing in Frame can verify a quote).

    Every verifier is called, so `run.names` says what ran: one that does not apply to this
    operation is called on nothing. A finding's unit is the proposal id."""
    ran = run if run is not None else VerifierRun()
    lookup = tree.by_id(nodes)
    found: list[Finding] = []

    problems = proposal_problems(nodes, proposal)
    found.extend(Finding("schema_valid", problem, proposal.id) for problem in problems)
    parent_of = {node.id: node.parent_id for node in nodes}
    found.extend(
        _for_proposal(
            ran.run(
                targets_within_scope, _scope_checked_ids(proposal, nodes), scope_ids, parent_of
            ),
            proposal.id,
        )
    )

    needs_parent = proposal.op == "move" and proposal.new_parent_id not in lookup
    appliable = not problems and not needs_parent and all(t in lookup for t in proposal.target_ids)
    if appliable:
        result, _touched, removed = apply_proposal(nodes, proposal, "check", "check")
    else:
        # Nothing to apply. The verifiers still run, on the map as it is, so the run says they ran;
        # what they find there is not about this proposal and is left out.
        result, removed = list(nodes), []

    def own(findings: list[Finding], **how: bool) -> list[Finding]:
        return _for_proposal(findings, proposal.id, **how) if appliable else []

    after = tree.verifier_nodes(result)
    found.extend(own(ran.run(parents_exist_one_level_up, after), node_ref=True))
    found.extend(own(ran.run(levels_preserved, _levels(nodes), _levels(result)), node_ref=True))
    already_repeated = {f.unit_ref for f in no_duplicate_names_under_one_parent(_as_checked(nodes))}
    repeated = ran.run(no_duplicate_names_under_one_parent, _as_checked(result))
    found.extend(own([f for f in repeated if f.unit_ref not in already_repeated], node_ref=True))
    if proposal.op == "remove" and appliable:
        found.extend(
            _for_proposal(
                ran.run(removes_node_count_matches, proposal.removes_node_count, removed),
                proposal.id,
            )
        )
    else:
        ran.run(removes_node_count_matches, None, [])
    found.extend(
        _for_proposal(
            ran.run(forbidden_terms_absent, _proposal_texts(proposal), forbidden),
            proposal.id,
            name_ref=True,
        )
    )
    found.extend(
        _for_proposal(ran.run(evidence_quotes_verified_if_present, evidence, {}), proposal.id)
    )
    found.extend(own(ran.run(structure_four_levels, after), node_ref=True))
    return found


def check_reply_texts(
    texts: Mapping[str, str], forbidden: Sequence[str], run: VerifierRun
) -> list[Finding]:
    """The excluded-term check over the reply's own words (its message and its question). A finding
    here is a REVIEW, not a rejection: the message that explains why a request was refused has to
    name what was asked for ("I did not add a maturity score"), so it is kept, and the finding is
    recorded on the run for whoever reviews it (the chat does not show it). It is a finding about
    the reply, not about one proposal."""
    return [
        Finding(f.verifier, f"{f.unit_ref}: {f.reason}", f.unit_ref, "review")
        for f in run.run(forbidden_terms_absent, texts, forbidden)
    ]


def record_without_proposals(run: VerifierRun, nodes: Sequence[CapabilityNode]) -> None:
    """A reply with no proposal to check still ran the verifiers, on nothing: they are called on the
    map as it is, so `run.names` is what was called and never a list typed by hand. What they find
    in an unchanged map is not this reply's doing, so it is not kept."""
    run.run(targets_within_scope, [], [], {node.id: node.parent_id for node in nodes})
    run.run(parents_exist_one_level_up, tree.verifier_nodes(nodes))
    run.run(levels_preserved, _levels(nodes), _levels(nodes))
    run.run(no_duplicate_names_under_one_parent, _as_checked(nodes))
    run.run(removes_node_count_matches, None, [])
    run.run(evidence_quotes_verified_if_present, [], {})
    run.run(structure_four_levels, tree.verifier_nodes(nodes))


# --- describing -----------------------------------------------------------------------------------


def _quoted(names: Sequence[str]) -> str:
    quoted = [f"“{name}”" for name in names]
    if len(quoted) <= 1:
        return "".join(quoted)
    return f"{', '.join(quoted[:-1])} and {quoted[-1]}"


def _number(count: int) -> str:
    return _NUMBER_WORDS[count] if count < len(_NUMBER_WORDS) else str(count)


def _name_of(lookup: Mapping[str, CapabilityNode], node_id: str) -> str:
    node = lookup.get(node_id)
    return node.name if node is not None else node_id


def _label_of(lookup: Mapping[str, CapabilityNode], node_id: str) -> str:
    node = lookup.get(node_id)
    return f"{node.id} {node.name}" if node is not None else node_id


def _below(proposal: StoredProposal, roots: Sequence[StoredNewNode]) -> str | None:
    """ "With two sub-capabilities: A, B." for what a proposal adds below its first new nodes."""
    root_temps = {root.temp_id for root in roots}
    children = [new for new in proposal.new_nodes if new.parent_id in root_temps]
    if not children:
        return None
    nouns = _BELOW.get(children[0].level, ("item", "items"))
    names = [_clean(child.name) for child in children[:_NAMES_SHOWN]]
    more = len(children) - len(names)
    listed = ", ".join(names) + (f" and {more} more" if more > 0 else "")
    noun = nouns[0] if len(children) == 1 else nouns[1]
    return f"With {_number(len(children))} {noun}: {listed}."


def _division(proposal: StoredProposal, roots: Sequence[StoredNewNode]) -> str | None:
    """How a split divides the children, "A: x, y. B: z."; None when no new node has children."""
    parts: list[str] = []
    for root in roots:
        children = [_clean(c.name) for c in proposal.new_nodes if c.parent_id == root.temp_id]
        if children:
            parts.append(f"{_clean(root.name)}: {', '.join(children)}.")
    return " ".join(parts) or None


def _removal_note(nodes: Sequence[CapabilityNode], proposal: StoredProposal) -> str:
    """A split or a merge takes out its targets with everything below them, and the person must be
    told before they agree. The number is counted from the map by this code, never by the model."""
    lookup = tree.by_id(nodes)
    below = len(_removed_ids(nodes, proposal.target_ids)) - len(
        {target for target in proposal.target_ids if target in lookup}
    )
    if below <= 0:
        return ""
    noun = "item" if below == 1 else "items"
    pronoun = "it" if len(proposal.target_ids) == 1 else "them"
    return f" The {below} existing {noun} below {pronoun} will be removed."


def describe_proposal(nodes: Sequence[CapabilityNode], proposal: StoredProposal) -> tuple[str, str]:
    """The card's title and detail, in the prototype's words: Add “X” to 1.3 Control the work (With
    two sub-capabilities: A, B.); Rename “Old” to “New”; Move “X” under 1.2 Y; Remove “X” and the 2
    items below it; Split “X” into “A” and “B”; Merge “A” and “B” into “C”. The detail is the
    reason when there is nothing better. Names are text only."""
    lookup = tree.by_id(nodes)
    targets = proposal.target_ids
    roots = new_roots(proposal)
    root_names = [_clean(root.name) for root in roots]
    reason = _clean(proposal.reason)
    first = _name_of(lookup, targets[0]) if targets else ""
    match proposal.op:
        case "add":
            title = f"Add {_quoted(root_names)}" if root_names else "Add an item"
            parents = list(dict.fromkeys(root.parent_id for root in roots))
            if len(parents) == 1 and parents[0] in lookup:
                title += f" to {_label_of(lookup, parents[0])}"
            return title, _below(proposal, roots) or reason
        case "rename":
            return f"Rename “{first}” to “{_clean(proposal.new_name or '')}”", reason
        case "move":
            parent = _label_of(lookup, proposal.new_parent_id or "")
            return f"Move “{first}” under {parent}", reason
        case "remove":
            below = len(_removed_ids(nodes, targets)) - sum(1 for t in targets if t in lookup)
            names = _quoted([_name_of(lookup, t) for t in targets])
            pronoun = "it" if len(targets) == 1 else "them"
            tail = (
                ""
                if below <= 0
                else f" and the item below {pronoun}"
                if below == 1
                else f" and the {below} items below {pronoun}"
            )
            return f"Remove {names}{tail}", reason
        case "split":
            return f"Split “{first}” into {_quoted(root_names)}", (
                _division(proposal, roots) or reason
            ) + _removal_note(nodes, proposal)
        case "merge":
            names = _quoted([_name_of(lookup, t) for t in targets])
            return f"Merge {names} into {_quoted(root_names)}", (
                _below(proposal, roots) or reason
            ) + _removal_note(nodes, proposal)
    return "Change the map", reason  # unreachable: every operation is listed above
