"""Open-item verifiers for p07.derive_open_items (M5; spec 05 DIS-42; M5 plan sections 2 and 6).

They compare ids and ranks, never meaning. Two different unit ids can still say the same thing, and
two units can come from one source. A difference that passes is still only proposed by the model.

Decisions taken here, each [P] (a proposal, not agreed):
- [P] `two_distinct_units` checks that unit_a and unit_b are different unit ids. It does not check
  that they come from different sources or issues: that needs the units, and the plan lists it as a
  known limit (a legitimate difference between variants can be reported as a conflict).
- [P] A rank in the sources table is a whole number where a LOWER number takes precedence (rank 1 is
  the most current). A source with no rank has no precedence. `current_per_precedence` is "a" when
  unit_a's source has the better rank, "b" for unit_b, and "none" when no rank is set for either
  source, the two ranks are equal, one source has none, or both units are from one source.
- [P] `precedence_inputs_present` (V6): when no precedence or issue was given to the model (the
  prompt received "Not provided"), every difference must say "none". It is the cheaper check of
  the two and does not need the table.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Final

from ai.verifiers.findings import Finding
from ai.verifiers.structure import shown

MAX_ID_SHOWN: Final = 40
PRECEDENCE_VALUES: Final = ("a", "b", "none")


@dataclass(frozen=True)
class DifferenceClaim:
    """A difference as far as these verifiers read it."""

    ref: str
    unit_a: str
    unit_b: str
    #: "a", "b" or "none".
    current_per_precedence: str


def two_distinct_units(differences: Sequence[DifferenceClaim]) -> list[Finding]:
    """A difference cites two different units, not one unit twice."""
    return [
        Finding(
            "two_distinct_units",
            "unit_a and unit_b are the same unit, so there is no difference between two units",
            shown(difference.ref, MAX_ID_SHOWN),
        )
        for difference in differences
        if difference.unit_a == difference.unit_b
    ]


def expected_precedence(
    unit_a: str,
    unit_b: str,
    unit_source: Mapping[str, str],
    source_rank: Mapping[str, int],
) -> str:
    """The value `current_per_precedence` must have, from the ranks of the two units' sources."""
    source_a = unit_source.get(unit_a)
    source_b = unit_source.get(unit_b)
    if source_a is None or source_b is None or source_a == source_b:
        return "none"
    rank_a = source_rank.get(source_a)
    rank_b = source_rank.get(source_b)
    if rank_a is None or rank_b is None or rank_a == rank_b:
        return "none"
    return "a" if rank_a < rank_b else "b"


def precedence_matches_table(
    differences: Sequence[DifferenceClaim],
    unit_source: Mapping[str, str],
    source_rank: Mapping[str, int],
) -> list[Finding]:
    """current_per_precedence agrees with the ranks in the sources table. With no ranks provided
    it must be "none"."""
    found: list[Finding] = []
    for difference in differences:
        ref = shown(difference.ref, MAX_ID_SHOWN)
        said = difference.current_per_precedence
        if said not in PRECEDENCE_VALUES:
            found.append(
                Finding("precedence_matches_table", "the precedence is not a, b or none", ref)
            )
            continue
        expected = expected_precedence(
            difference.unit_a, difference.unit_b, unit_source, source_rank
        )
        if said != expected:
            found.append(
                Finding(
                    "precedence_matches_table",
                    f"the precedence is {said} but the ranks in the sources table give {expected}",
                    ref,
                )
            )
    return found


def precedence_inputs_present(
    differences: Sequence[DifferenceClaim], *, inputs_provided: bool
) -> list[Finding]:
    """When no issue or precedence was provided to the model, any value other than "none" is
    refused (V6): the model has nothing to base it on."""
    if inputs_provided:
        return []
    return [
        Finding(
            "precedence_inputs_present",
            "no precedence or issue was provided, so the precedence must be none",
            shown(difference.ref, MAX_ID_SHOWN),
        )
        for difference in differences
        if difference.current_per_precedence != "none"
    ]
