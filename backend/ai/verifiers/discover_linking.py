"""Linking verifiers for p06.map_units_to_capabilities (M5; spec 05 DIS-14; M5 plan section 6).

`one_parent` (structure.py) already holds the rest of the placement rules: a unit sits on exactly
one level 3 capability, may stay unplaced with a reason, and a level 4 tag is a child of its
level 3. These two add the accounting of units and the rule that a level 4 needs a level 3.

Words and ids only, never meaning: a unit can be placed under a capability that exists and still be
the wrong reading. The limit is shown to the user.

Decisions taken here, each [P] (a proposal, not agreed):
- [P] `units_accounted` reads one `Placement` per entry of the model's list. A unit with two entries
  (two level 3 placements, the planted fault of the prompt) appears more than once and is rejected;
  a unit with no entry is rejected; an entry for a unit that was not an input is rejected. An entry
  is accounted if it names a level 3 or gives a non-blank unplaced_reason.
- [P] `l4_requires_l3` keeps the imported-unit exemption of `one_parent`: a unit loaded from the
  reference data (origin reference_import) is not checked. The live pipeline keeps the rule.
"""

from collections import Counter
from collections.abc import Collection, Sequence
from typing import Final

from ai.verifiers.findings import Finding
from ai.verifiers.structure import Placement, shown

MAX_ID_SHOWN: Final = 40


def units_accounted(
    input_unit_ids: Collection[str], placements: Sequence[Placement]
) -> list[Finding]:
    """Every input unit appears exactly once in the placements, either on a level 3 or with an
    unplaced_reason. Nothing is dropped silently, doubled, or invented."""
    counts = Counter(placement.unit_id for placement in placements)
    found: list[Finding] = []
    for unit_id in sorted(input_unit_ids):
        if counts[unit_id] == 0:
            found.append(
                Finding(
                    "units_accounted",
                    "the unit is in the input but not in the placements",
                    shown(unit_id, MAX_ID_SHOWN),
                )
            )
    known = set(input_unit_ids)
    reported: set[str] = set()
    for placement in placements:
        ref = shown(placement.unit_id, MAX_ID_SHOWN)
        if placement.unit_id not in known:
            if placement.unit_id not in reported:
                found.append(
                    Finding(
                        "units_accounted", "the placement is for a unit that was not supplied", ref
                    )
                )
                reported.add(placement.unit_id)
            continue
        if counts[placement.unit_id] > 1 and placement.unit_id not in reported:
            found.append(
                Finding(
                    "units_accounted",
                    f"the unit has {counts[placement.unit_id]} placements, not one",
                    ref,
                )
            )
            reported.add(placement.unit_id)
        if placement.l3_id is None and not (placement.unplaced_reason or "").strip():
            found.append(
                Finding(
                    "units_accounted",
                    "the unit is on no level 3 capability and gives no unplaced reason",
                    ref,
                )
            )
    return found


def l4_requires_l3(placements: Sequence[Placement]) -> list[Finding]:
    """A level 4 capability with no level 3 is refused. A unit from the reference data is exempt."""
    return [
        Finding(
            "l4_requires_l3",
            "the unit has a level 4 capability but no level 3",
            shown(placement.unit_id, MAX_ID_SHOWN),
        )
        for placement in placements
        if placement.origin != "reference_import" and placement.l3_id is None and placement.l4_ids
    ]
