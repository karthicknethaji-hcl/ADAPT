"""Step verifiers for p03.extract_steps and p12.refine_process (M5; spec 05 DIS-10 to DIS-13;
M5 plan sections 2 (R11) and 6).

They work on words, ids and the shape of the order, never on meaning. A lane can be in the list and
still be the wrong role for the step; a unit can hold a control word and not make the step a
control; an order can be cycle-free and still wrong. The limit is shown to the user.

Decisions taken here, each [P] (a proposal, not agreed):
- [P] `lane_in_list` accepts the one value "Not stated in source" (the prompt's rule 4) unless the
  caller says it is not allowed (a refine proposal that moves a step to a named lane). A lane name
  is compared exactly, with only repeated spaces ignored: a lane is the source's own word for a
  role.
- [P] `stage_in_list` accepts null (the prompt's rule 5) unless the caller says it is not allowed.
- [P] `floated_has_no_order`: a floated step has no `order_from` and a non-blank `dispute_note`; a
  position that is neither "placed" nor "floated" is rejected. A placed step is not checked here.
- [P] `cut_keeps_negation` is the negation part of `label_is_substring_of_cited_unit`, reported
  under the name the prompt uses. It reports only a dropped negation, only for review, and never
  repeats that check's own rejection (a label that is not in the quote): the caller runs
  `label_is_substring_of_cited_unit` for that. No logic is copied.
- [P] `control_unit_cites_control_word` is REVIEW level throughout: a step set as a control point
  needs a `control_unit_id` that is one of the step's cited units, and that unit's text must hold a
  control word of `CONTROL_WORDS`. The list is a proposal; a unit can state a control in words that
  are not on it, so the script flags and a person decides. A step that is not a control needs
  nothing.
- [P] `low_if_only_unchecked_vision`: a step all of whose cited units are image-read and still wait
  for the spot check must have confidence "Low". A cited unit that is unknown is left to
  `id_resolves`, and the step is judged on the units that are known.
- [P] `order_has_no_cycle`: the steps and their stated orders form no loop. Each loop is one finding
  that names its first step by id; the order between steps is not otherwise judged (the stage
  check is `flow_runs_left_to_right`, for proposals).
- [P] (23 Nov 2026, p03.extract_steps version 3) An order the source draws BACK to an earlier
  step (a loop: "No" returns to a step, a renewal returns to the work) is given as a return and
  is left out of the loop search; the other orders must still form no loop. A return that
  closes no loop (no path of the other orders leads from the step back to the one it follows)
  is flagged for review, not rejected.
- [P] `steps_account_for_units`: every unit that is a step, and every unit that is an arrow
  line, is cited by a step (as evidence or as the unit that states an order) or is listed as
  not placed with a coded reason. Nothing is dropped silently. A miss is for review; the
  caller may ask again. A unit that is both cited and listed, and a listed unit that was
  not supplied, are for review too.
"""

import re
from collections import defaultdict
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Final

from ai.verifiers.discover_units import VISION_SPOT_CHECK_PENDING, UnitStatus
from ai.verifiers.findings import REVIEW, Finding
from ai.verifiers.steps import NEGATION_NAME, OrderEdge, label_is_substring_of_cited_unit
from ai.verifiers.structure import shown

NOT_STATED_IN_SOURCE: Final = "Not stated in source"
MAX_ID_SHOWN: Final = 40

#: What a cited unit has to hold for a step to be set as a control point: a check, test, approval,
#: signature, confirmation, verification, inspection or authorisation, as whole words in these
#: forms. "sign" alone does not match "signal" or "significant". The list is a proposal. [P]
CONTROL_WORDS: Final = (
    "check",
    "checks",
    "checked",
    "checking",
    "checklist",
    "test",
    "tests",
    "tested",
    "testing",
    "approve",
    "approves",
    "approved",
    "approving",
    "approval",
    "approvals",
    "sign",
    "signs",
    "signed",
    "signing",
    "signature",
    "signatures",
    "countersign",
    "countersigned",
    "countersignature",
    "confirm",
    "confirms",
    "confirmed",
    "confirming",
    "confirmation",
    "verify",
    "verifies",
    "verified",
    "verifying",
    "verification",
    "inspect",
    "inspects",
    "inspected",
    "inspecting",
    "inspection",
    "inspections",
    "authorise",
    "authorises",
    "authorised",
    "authorising",
    "authorisation",
    "authorize",
    "authorizes",
    "authorized",
    "authorizing",
    "authorization",
)
_CONTROL_PATTERN: Final = re.compile(
    r"\b(?:"
    + "|".join(re.escape(word) for word in sorted(CONTROL_WORDS, key=len, reverse=True))
    + r")\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class StepDraft:
    """One proposed step, as far as these verifiers read it."""

    temp_id: str
    label: str
    unit_ids: tuple[str, ...]
    #: "placed" or "floated".
    position: str
    #: The temporary ids of the steps this one follows.
    order_from: tuple[str, ...] = ()
    dispute_note: str | None = None
    is_control: bool = False
    control_unit_id: str | None = None
    confidence: str = "Medium"


def _id(text: str) -> str:
    return shown(text, MAX_ID_SHOWN)


def _tidy(text: str) -> str:
    return " ".join(text.split())


def lane_in_list(
    references: Iterable[tuple[str, str]],
    lane_names: Collection[str],
    *,
    allow_not_stated: bool = True,
) -> list[Finding]:
    """Each lane is a name in the lanes list or, when allowed, "Not stated in source". Each
    reference is (the step or proposal that names it, the lane it names)."""
    known = {_tidy(name) for name in lane_names}
    found: list[Finding] = []
    for owner, lane in references:
        name = _tidy(lane)
        if name in known or (allow_not_stated and name == NOT_STATED_IN_SOURCE):
            continue
        found.append(Finding("lane_in_list", "the lane is not in the lanes list", _id(owner)))
    return found


def stage_in_list(
    references: Iterable[tuple[str, str | None]],
    stage_names: Collection[str],
    *,
    allow_null: bool = True,
) -> list[Finding]:
    """Each stage is a name in the stages list or, when allowed, null. Each reference is (the step
    or proposal that names it, the stage it names)."""
    known = {_tidy(name) for name in stage_names}
    found: list[Finding] = []
    for owner, stage in references:
        if stage is None:
            if not allow_null:
                found.append(Finding("stage_in_list", "a stage is required here", _id(owner)))
        elif _tidy(stage) not in known:
            found.append(
                Finding("stage_in_list", "the stage is not in the stages list", _id(owner))
            )
    return found


def floated_has_no_order(steps: Sequence[StepDraft]) -> list[Finding]:
    """A floated step has no order_from and says why in dispute_note."""
    found: list[Finding] = []
    for step in steps:
        ref = _id(step.temp_id)
        if step.position not in ("placed", "floated"):
            found.append(
                Finding("floated_has_no_order", "the position is neither placed nor floated", ref)
            )
        elif step.position == "floated":
            if step.order_from:
                found.append(
                    Finding(
                        "floated_has_no_order",
                        "the step is floated but also says which steps it follows",
                        ref,
                    )
                )
            if not (step.dispute_note or "").strip():
                found.append(
                    Finding(
                        "floated_has_no_order", "the step is floated and gives no dispute note", ref
                    )
                )
    return found


def cut_keeps_negation(
    label: str, cited_quotes: Sequence[str], *, unit_ref: str | None = None
) -> list[Finding]:
    """A cut or a start or end left out of the label does not drop a negation. This is the negation
    part of `label_is_substring_of_cited_unit`, under the name the prompt uses, for review."""
    return [
        Finding("cut_keeps_negation", finding.reason, finding.unit_ref, finding.action)
        for finding in label_is_substring_of_cited_unit(label, cited_quotes, unit_ref=unit_ref)
        if finding.action == REVIEW and NEGATION_NAME in finding.reason
    ]


def control_unit_cites_control_word(
    steps: Sequence[StepDraft], unit_texts: Mapping[str, str]
) -> list[Finding]:
    """A step set as a control point cites, in control_unit_id, one of its own units, and that
    unit's text holds a control word. A failure is for review, not rejection."""
    found: list[Finding] = []

    def review(ref: str, reason: str) -> None:
        found.append(Finding("control_unit_cites_control_word", reason, ref, REVIEW))

    for step in steps:
        if not step.is_control:
            continue
        ref = _id(step.temp_id)
        if step.control_unit_id is None:
            review(ref, "the step is set as a control point but names no control unit")
        elif step.control_unit_id not in step.unit_ids:
            review(ref, "the control unit is not one of the units the step cites")
        elif step.control_unit_id not in unit_texts:
            review(ref, "the control unit is not among the supplied units")
        elif not _CONTROL_PATTERN.search(unit_texts[step.control_unit_id]):
            review(
                ref,
                "the control unit holds none of the control words (check, test, approval, "
                "signature, confirmation, verification, inspection, authorisation)",
            )
    return found


def low_if_only_unchecked_vision(
    steps: Sequence[StepDraft], unit_status: Mapping[str, UnitStatus]
) -> list[Finding]:
    """A step that rests only on image-read units that no person has checked has confidence Low."""
    found: list[Finding] = []
    for step in steps:
        known = [unit_status[unit_id] for unit_id in step.unit_ids if unit_id in unit_status]
        only_unchecked = bool(known) and all(
            unit.mode == "vision" and unit.verification == VISION_SPOT_CHECK_PENDING
            for unit in known
        )
        if only_unchecked and step.confidence != "Low":
            found.append(
                Finding(
                    "low_if_only_unchecked_vision",
                    f"the step rests only on image-read units that are not yet checked, so its "
                    f"confidence must be Low, not {step.confidence}",
                    _id(step.temp_id),
                )
            )
    return found


def _components(graph: Mapping[str, Sequence[str]]) -> list[list[str]]:
    """The strongly connected components of a directed graph (Tarjan, without recursion so a long
    chain of steps cannot exhaust the stack). Nodes and neighbours are visited in sorted order."""
    index: dict[str, int] = {}
    low: dict[str, int] = {}
    on_stack: set[str] = set()
    stack: list[str] = []
    components: list[list[str]] = []
    counter = 0
    for root in sorted(graph):
        if root in index:
            continue
        work: list[tuple[str, int]] = [(root, 0)]
        while work:
            node, position = work.pop()
            if position == 0:
                index[node] = low[node] = counter
                counter += 1
                stack.append(node)
                on_stack.add(node)
            neighbours = sorted(graph.get(node, ()))
            descended = False
            for at in range(position, len(neighbours)):
                neighbour = neighbours[at]
                if neighbour not in index:
                    work.append((node, at + 1))
                    work.append((neighbour, 0))
                    descended = True
                    break
                if neighbour in on_stack:
                    low[node] = min(low[node], index[neighbour])
            if descended:
                continue
            if low[node] == index[node]:
                component: list[str] = []
                while True:
                    member = stack.pop()
                    on_stack.discard(member)
                    component.append(member)
                    if member == node:
                        break
                components.append(sorted(component))
            if work:
                parent = work[-1][0]
                low[parent] = min(low[parent], low[node])
    return components


def order_has_no_cycle(
    edges: Sequence[OrderEdge], returns: Collection[tuple[str, str]] = ()
) -> list[Finding]:
    """The orders between steps form no loop: no step comes, through the stated orders, before
    itself. Each loop is one finding that names its first step. `returns` are the (step,
    follows) pairs the source draws back to an earlier step: they are not searched, and one
    that closes no loop is flagged for review."""
    forward = [e for e in edges if (e.step_id, e.follows_step_id) not in returns]
    found = _loops(forward)
    found.extend(_returns_without_a_loop(forward, edges, returns))
    return found


def _returns_without_a_loop(
    forward: Sequence[OrderEdge], edges: Sequence[OrderEdge], returns: Collection[tuple[str, str]]
) -> list[Finding]:
    ahead: dict[str, list[str]] = defaultdict(list)
    for edge in forward:
        ahead[edge.follows_step_id].append(edge.step_id)
    found: list[Finding] = []
    for edge in edges:
        if (edge.step_id, edge.follows_step_id) not in returns:
            continue
        if not _reaches(ahead, edge.step_id, edge.follows_step_id):
            found.append(
                Finding(
                    "order_has_no_cycle",
                    "an order marked as a return closes no loop: no path of the other orders "
                    "leads from this step to the one it follows",
                    _id(edge.step_id),
                    REVIEW,
                )
            )
    return found


def _reaches(ahead: Mapping[str, Sequence[str]], start: str, goal: str) -> bool:
    seen = {start}
    todo = [start]
    while todo:
        node = todo.pop()
        if node == goal:
            return True
        for nxt in ahead.get(node, ()):
            if nxt not in seen:
                seen.add(nxt)
                todo.append(nxt)
    return False


def _loops(edges: Sequence[OrderEdge]) -> list[Finding]:
    graph: dict[str, list[str]] = defaultdict(list)
    for edge in edges:
        graph[edge.follows_step_id].append(edge.step_id)
        graph.setdefault(edge.step_id, [])
    self_loops = {edge.step_id for edge in edges if edge.step_id == edge.follows_step_id}
    found: list[Finding] = []
    for component in _components(graph):
        if len(component) > 1:
            found.append(
                Finding(
                    "order_has_no_cycle",
                    f"{len(component)} steps follow each other in a loop",
                    _id(component[0]),
                )
            )
        elif component[0] in self_loops:
            found.append(
                Finding("order_has_no_cycle", "the step follows itself", _id(component[0]))
            )
    return found


#: The coded reasons a step or arrow unit may be left unplaced (p03.extract_steps version 3).
UNPLACED_REASONS: Final = (
    "duplicate",
    "not_an_action",
    "form_tick_box",
    "rule_only",
    "other_kind_of_work",
    "outside_this_process",
    "arrow_not_used",
)
STEPS_ACCOUNT_RULE: Final = "steps_account_for_units"


def steps_account_for_units(
    required: Collection[str],
    cited: Collection[str],
    unplaced: Sequence[tuple[str, str]],
    supplied: Collection[str],
) -> list[Finding]:
    """Every required unit (a unit of kind step, or an arrow line) is cited by a step or listed as
    not placed with one of the coded reasons. Nothing is dropped silently, all for review."""
    listed = {unit_id for unit_id, _ in unplaced}
    known = set(supplied)
    found = [
        Finding(
            STEPS_ACCOUNT_RULE,
            "the unit is a step or an arrow, no step cites it, and it is not listed as not placed",
            shown(unit_id, MAX_ID_SHOWN),
            REVIEW,
        )
        for unit_id in sorted(set(required) - set(cited) - listed)
    ]
    for unit_id, reason in unplaced:
        ref = shown(unit_id, MAX_ID_SHOWN)
        if unit_id not in known:
            found.append(
                Finding(
                    STEPS_ACCOUNT_RULE, "a unit listed as not placed was not supplied", ref, REVIEW
                )
            )
        elif unit_id in set(cited):
            found.append(
                Finding(
                    STEPS_ACCOUNT_RULE,
                    "the unit is cited by a step and also listed as not placed",
                    ref,
                    REVIEW,
                )
            )
        if reason not in UNPLACED_REASONS:
            found.append(
                Finding(
                    STEPS_ACCOUNT_RULE,
                    "a unit is listed as not placed with an unknown reason",
                    ref,
                    REVIEW,
                )
            )
    return found
