"""What Home shows about an initiative's progress, derived from what is stored (spec 03 section 5.2,
HOM-13; M2 change request decisions D3, D5, D12).

Pure and deterministic: the same facts give the same phases, next action, attention and count. None
of it is typed in by hand. The facts are what the stored data supports TODAY; a later milestone adds
a fact (a confirmed baseline in M4, an approved Discover in M5, a chosen target in M7) and the rules
below already say what it changes.

Phase states (spec 03 line 157, with the one addition of the M2 change request, section 4.3):
  done       the phase's gate is passed
  current    the phase is where the work is
  supplied   the phase's artefact was imported or supplied and has not been confirmed
             (shown as "Supplied (imported), not confirmed")
  todo       not started
"""

from dataclasses import dataclass
from typing import Final, Literal

PhaseState = Literal["done", "current", "supplied", "todo"]

PHASES: Final = ("Frame", "Discover", "Design and Validate", "Decide", "Deliver")

# The next-action chain of spec 03 line 162, in order. Each entry is the action and the fact that
# says it is met.
GENERATE_MAP: Final = "Generate the capability map"
CONFIRM_BASELINE: Final = "Confirm the baseline"
ADD_DOCUMENTS: Final = "Add documents"
ANALYSE_DOCUMENTS: Final = "Analyse the documents"
REVIEW_FINDINGS: Final = "Review the findings"
CHOOSE_TARGET: Final = "Choose a target solution"
REVIEW_FIT_GAP: Final = "Review the fit-gap"

# The actions the user decides or starts. An initiative whose next action is one of these appears in
# Needs Your Attention, naming it (spec 03 line 164). The rule is applied as written.
ATTENTION_ACTIONS: Final = frozenset(
    {CONFIRM_BASELINE, REVIEW_FINDINGS, CHOOSE_TARGET, REVIEW_FIT_GAP}
)


@dataclass(frozen=True)
class InitiativeFacts:
    """What the stored data says. Every fact is false or zero when nothing is stored for it."""

    has_map: bool = False
    #: the nodes of the stored map at levels 1 to 4 (level 0 is the root); None with no map
    capabilities: int | None = None
    #: the map was imported or supplied, not generated here
    map_supplied: bool = False
    #: a baseline version record exists (FRM-18). M4 writes it; nothing writes it in M2.
    baseline_confirmed: bool = False
    has_documents: bool = False
    has_evidence: bool = False
    findings_approved: bool = False
    target_chosen: bool = False
    fit_gap_reviewed: bool = False
    #: the number of open_item units. "Closed" is not defined (change request, D3), so none is
    #: excluded: the count will change in M5 and M6, when code-computed items arrive.
    open_items: int = 0
    #: A live initiative with no analysis stored and no open_item unit: nothing was recorded, so
    #: the count reads "Not recorded", not 0 (FND-06; M5 end-to-end check, O3).
    open_items_unrecorded: bool = False
    #: Not Read plus Outside the Map, derived on read and never stored (M5 plan R12). None until
    #: Discover has computed them; a computed zero is 0. It is separate from `open_items`, which
    #: stays the recorded count.
    computed_open_items: int | None = None


def phase_states(
    facts: InitiativeFacts,
) -> tuple[PhaseState, PhaseState, PhaseState, PhaseState, PhaseState]:
    """The state of each of the five phases."""
    if facts.baseline_confirmed:
        frame: PhaseState = "done"
    elif facts.has_map and facts.map_supplied:
        frame = "supplied"
    else:
        frame = "current"

    if facts.findings_approved:
        discover: PhaseState = "done"
    elif frame == "done" or facts.has_evidence:
        discover = "current"
    else:
        discover = "todo"

    if facts.fit_gap_reviewed:
        design: PhaseState = "done"
    elif facts.findings_approved or facts.target_chosen:
        design = "current"
    else:
        design = "todo"

    # Decide and Deliver are stubs labelled "Upcoming" (spec 07); nothing is ever stored for them.
    return frame, discover, design, "todo", "todo"


def next_action(facts: InitiativeFacts) -> str | None:
    """The first step of the chain that the stored data does not show as met. None when all are."""
    if not facts.has_map:
        return GENERATE_MAP
    if not facts.baseline_confirmed:
        return CONFIRM_BASELINE
    if not facts.has_documents:
        return ADD_DOCUMENTS
    if not facts.has_evidence:
        return ANALYSE_DOCUMENTS
    if not facts.findings_approved:
        return REVIEW_FINDINGS
    if not facts.target_chosen:
        return CHOOSE_TARGET
    if not facts.fit_gap_reviewed:
        return REVIEW_FIT_GAP
    return None


def attention(next_step: str | None) -> str | None:
    """The action to name in Needs Your Attention, or None if the initiative does not belong."""
    return next_step if next_step in ATTENTION_ACTIONS else None


def open_item_count(facts: InitiativeFacts, discover: PhaseState) -> int | None:
    """The open items to show, or None ("Not recorded") if the initiative has not reached Discover
    (spec 03 line 166). A recorded zero is a value and stays 0."""
    return None if discover == "todo" or facts.open_items_unrecorded else facts.open_items


def computed_open_item_count(facts: InitiativeFacts, discover: PhaseState) -> int | None:
    """The computed open items (Not Read plus Outside the Map), or None ("Not recorded") until they
    have been computed or while the initiative has not reached Discover. A computed zero is 0 and
    is shown as "None" on screen (M5 plan R12). The recorded count is `open_item_count`."""
    return None if discover == "todo" else facts.computed_open_items
