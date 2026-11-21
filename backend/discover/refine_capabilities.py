"""What Refine with AI on the Process Map can offer under each prompt version (M5 plan A5, V2).

The product's rule (V2) refuses a model `add_step` or `add_flow` that does not cite an existing
As-Is evidence unit. The v1 prompt tells the model that an added step "carries no quote" and lets
it send a flow with no unit, so under v1 neither operation can pass. A suggested request (a pill)
that relies on an operation that cannot pass would only ever end in "I could not offer that
change", so it is not shown (A5, plan section 2).

The table is keyed by prompt version and is data, not logic: a later prompt version gets a new row
when it has been evaluated, and nothing else changes. A version with no row has no pills (fail
closed): what it can pass is not known.

Small decisions taken here, each [P] (a proposal, not agreed):
- [P] The pills are the prototype's three for the process scope. The operations each one relies on
  are my reading of its words: "Merge duplicate steps" asks for a duplicate to be rejected and the
  step it duplicates to be named in a comment (reject_step and add_comment: the model cannot rewrite
  or fuse steps, and V2 forbids inventing one); "Check the roles" asks for steps to move to another
  role and for a note where the role is unclear (reassign_lane and add_comment); "Suggest missing
  handovers" asks for flows (add_flow).
- [P] An unknown prompt version shows no pills.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final

REASSIGN_LANE: Final = "reassign_lane"
REASSIGN_STAGE: Final = "reassign_stage"
ADD_FLOW: Final = "add_flow"
REMOVE_FLOW: Final = "remove_flow"
ADD_STEP: Final = "add_step"
REJECT_STEP: Final = "reject_step"
ADD_COMMENT: Final = "add_comment"

ALL_OPERATIONS: Final = frozenset(
    {REASSIGN_LANE, REASSIGN_STAGE, ADD_FLOW, REMOVE_FLOW, ADD_STEP, REJECT_STEP, ADD_COMMENT}
)

#: Prompt version -> the operations that can pass the V2 rule under it.
CAPABILITIES: Final[Mapping[int, frozenset[str]]] = {
    1: frozenset({REASSIGN_LANE, REASSIGN_STAGE, REMOVE_FLOW, REJECT_STEP, ADD_COMMENT}),
}


@dataclass(frozen=True, slots=True)
class Pill:
    """A suggested request and the operations it relies on."""

    label: str
    relies_on: frozenset[str]


PILLS: Final[tuple[Pill, ...]] = (
    Pill("Merge duplicate steps", frozenset({REJECT_STEP, ADD_COMMENT})),
    Pill("Check the roles", frozenset({REASSIGN_LANE, ADD_COMMENT})),
    Pill("Suggest missing handovers", frozenset({ADD_FLOW})),
)


def visible_pills(
    version: int | None,
    table: Mapping[int, frozenset[str]] = CAPABILITIES,
    pills: tuple[Pill, ...] = PILLS,
) -> list[str]:
    """The pills to show under a prompt version: those whose every operation can pass. A version
    that is not in the table, or not known, has none."""
    if version is None or version not in table:
        return []
    can = table[version]
    return [pill.label for pill in pills if pill.relies_on <= can]


__all__ = [
    "ADD_COMMENT",
    "ADD_FLOW",
    "ADD_STEP",
    "ALL_OPERATIONS",
    "CAPABILITIES",
    "PILLS",
    "REASSIGN_LANE",
    "REASSIGN_STAGE",
    "REJECT_STEP",
    "REMOVE_FLOW",
    "Pill",
    "visible_pills",
]
