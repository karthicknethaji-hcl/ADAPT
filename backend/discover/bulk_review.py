"""Accept or reset many units in one go (bulk review change request of 23 Nov 2026: BRV-01 to
BRV-18; spec 05 DIS-25 for the letters, and, once the spec change is accepted, DIS-26 and DIS-27 for
roles and rules). Pure: it takes stored units and returns the units to keep; nothing here reads a
file, asks a clock or writes. The review module (`app/services/review.py`) owns the history entries,
one for every unit.

The rules, each tested:
- Only a unit that is `not_reviewed` is a candidate. One that is already accepted, edited or
  rejected by a person is left as it is and counted as `already`.
- A candidate a verifier rejected is skipped (`skipped_other`): a failed unit is never accepted
  (FND-10).
- A candidate that still waits for an image spot-check is skipped (`skipped_pending`). It waits when
  its stored verification says so AND at least one image-read unit it rests on still waits. A page
  a person has checked ("Mark This Page as Checked", DIS-15) lifts it, because roles, rules and
  letters keep the state they were given at extraction (found 23 Nov 2026, R1 of the change
  request). A unit with any cited evidence unit that cannot be found stays pending: nothing is
  assumed.
- A letter that is inferred with Low confidence is skipped (`skipped_low`): it is for a person to
  read (Review Next).
- Reset puts back exactly the units asked for that a person accepted, and nothing else.
"""

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from typing import Final

from app.services import review
from discover import live_views
from discover.edit_errors import EditConflict
from repository.clock import Clock
from repository.models import Unit

#: The keys under which a stored unit names the evidence units it rests on.
_CITES: Final = ("unit_ids", "unit_id", "trigger_unit_id")


@dataclass(frozen=True, slots=True)
class BulkOutcome:
    """What a bulk accept (or reset) did to a set of units."""

    changed: tuple[Unit, ...]
    skipped_low: int = 0
    skipped_pending: int = 0
    skipped_other: int = 0
    already: int = 0


def cited_ids(unit: Unit) -> list[str]:
    """The evidence units a role, rule or letter rests on, in the order it names them."""
    extra = live_views.extra_of(unit)
    found: list[str] = []
    for key in _CITES:
        value = extra.get(key)
        if isinstance(value, str):
            found.append(value)
        elif isinstance(value, list):
            found.extend(item for item in value if isinstance(item, str))
    return list(dict.fromkeys(found))


def still_waits_for_a_page_check(unit: Unit, evidence: Mapping[str, Unit]) -> bool:
    """True when the unit was stored as waiting for an image spot-check and no check was done."""
    if unit.verification != review.PENDING_PAGE_CHECK:
        return False
    cited = cited_ids(unit)
    if not cited or any(unit_id not in evidence for unit_id in cited):
        return True  # a unit it rests on cannot be read, so it cannot count as checked
    return any(evidence[unit_id].verification == review.PENDING_PAGE_CHECK for unit_id in cited)


def is_low_inferred(unit: Unit) -> bool:
    return unit.basis == "Inferred" and unit.confidence == "Low"


def accept_shown(
    units: Sequence[Unit],
    evidence: Mapping[str, Unit],
    clock: Clock,
    *,
    skip_low_inferred: bool,
) -> BulkOutcome:
    """Accept every unit that may be accepted without a person reading it first."""
    changed: list[Unit] = []
    low = pending = other = already = 0
    for unit in sorted(units, key=lambda item: item.id):
        if unit.review == "rejected" or (
            unit.review == "not_reviewed" and unit.verification == "rejected"
        ):
            other += 1  # rejected by a person or by a check
        elif unit.review != "not_reviewed":
            already += 1  # accepted or edited: left as it is
        elif still_waits_for_a_page_check(unit, evidence):
            pending += 1
        elif skip_low_inferred and is_low_inferred(unit):
            low += 1
        else:
            try:
                changed.append(review.accept(unit, clock=clock))
            except review.ReviewRuleViolation as error:
                raise EditConflict(str(error)) from None
    return BulkOutcome(tuple(changed), low, pending, other, already)


def reset_accepted(units: Sequence[Unit], clock: Clock) -> BulkOutcome:
    """Reset the units a person accepted; any other unit is left as it is (and counted)."""
    changed: list[Unit] = []
    other = 0
    for unit in sorted(units, key=lambda item: item.id):
        if unit.review == "accepted":
            try:
                changed.append(review.reset(unit, clock=clock))
            except review.ReviewRuleViolation as error:
                raise EditConflict(str(error)) from None
        else:
            other += 1
    return BulkOutcome(tuple(changed), skipped_other=other)


def ids_missing(wanted: Collection[str], units: Sequence[Unit]) -> list[str]:
    """The ids asked for that no stored unit has, sorted."""
    have = {unit.id for unit in units}
    return sorted(set(wanted) - have)


__all__ = [
    "BulkOutcome",
    "accept_shown",
    "cited_ids",
    "ids_missing",
    "is_low_inferred",
    "reset_accepted",
    "still_waits_for_a_page_check",
]
