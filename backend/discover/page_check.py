"""Mark This Page as Checked (M5 plan R2, V8; spec 05 DIS-15). Pure: the rules take the stored
evidence units and return the units to keep; nothing here reads a file, asks a clock or writes.

The rules, each tested:
- Only image-read units that wait for a check (mode vision, verification
  `vision_spot_check_pending`) on that page of that source are marked. A unit a verifier rejected
  is never marked: it stays rejected, and is counted apart so the dialog can say so.
- A marked unit becomes `verified_by_human`, reviewed by `local` now, with ONE history entry whose
  action is `page_checked` (not accept). Nothing is stored on a step: a step that rested only on
  these units stops being "to check" by recomputation.
- The confidence of an image-read unit the analysis stored is rule-derived (`confidence_source:
  "rule"`): Low while the unit waits for a check, and worked out again by the same rule when a
  person's check verifies it (High) or Reset Review withdraws the check (Low). A recorded
  confidence (a loaded reference unit) is left as it is (M5 review, finding 10b).
- Reset Review of a step withdraws the checks of the units it cites that a person checked: each goes
  back to waiting, with a further history entry; both entries stay.

Small decision taken here, [P] (a proposal, not agreed): a unit's page is read from its location,
`p. N` for a live unit and `sN` for a slide of the reference initiative.
"""

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Final

from app.services import review
from discover.assemble import rule_confidence
from discover.coverage_report import slide_number
from discover.live_views import extra_of
from repository.clock import Clock
from repository.models import Unit

_PAGE: Final = re.compile(r"p\.\s*([0-9]+)")


def page_number(location: str) -> int | None:
    """6 for `p. 6`; 24 for the slide `s24`; None for anything else."""
    match = _PAGE.fullmatch(location.strip())
    return int(match.group(1)) if match else slide_number(location.strip())


@dataclass(frozen=True, slots=True)
class PageCount:
    """The units on one page of one source: `waiting` are the ones a confirm marks; `rejected` is
    how many a verifier rejected, which stay rejected."""

    waiting: tuple[Unit, ...]
    rejected: int
    checked: int


def _on_page(unit: Unit, source_id: str, page: int) -> bool:
    return unit.source_id == source_id and page_number(unit.location) == page


def count_page(evidence: Iterable[Unit], source_id: str, page: int) -> PageCount:
    waiting: list[Unit] = []
    rejected = 0
    checked = 0
    for unit in evidence:
        if not _on_page(unit, source_id, page) or extra_of(unit).get("mode") != "vision":
            continue
        if unit.verification == "rejected":
            rejected += 1
        elif review.awaits_page_check(unit):
            waiting.append(unit)
        elif review.was_page_checked(unit):
            checked += 1
    return PageCount(tuple(waiting), rejected, checked)


def _recomputed(unit: Unit) -> Unit:
    """The unit with its confidence worked out again from its new verification, when the stored
    confidence was derived by rule (a unit the analysis stored). A recorded confidence (a loaded
    reference unit) is a person's or a file's statement and is left as it is."""
    extra = extra_of(unit)
    if extra.get("confidence_source") != "rule":
        return unit
    mode = extra.get("mode")
    confidence = rule_confidence(mode if isinstance(mode, str) else "text", unit.verification)
    if confidence == unit.confidence:
        return unit
    return Unit.from_json({**unit.to_json(), "confidence": confidence})


def apply_page_check(
    evidence: Sequence[Unit], source_id: str, page: int, clock: Clock
) -> list[Unit]:
    """The evidence units after a person marks the page as checked: the waiting units on it are
    marked, every other unit is as it was, and the order is kept."""
    marked = {unit.id for unit in count_page(evidence, source_id, page).waiting}
    return [
        _recomputed(review.mark_page_checked(unit, clock=clock)) if unit.id in marked else unit
        for unit in evidence
    ]


def withdraw_for_step(
    evidence: Sequence[Unit], cited_ids: Iterable[str], step_id: str, clock: Clock
) -> list[Unit]:
    """The evidence units after Reset Review of a step: the cited units a person checked go back to
    waiting. Returns the list unchanged when there are none."""
    cited = set(cited_ids)
    note = f"The page check was withdrawn when the review of {step_id} was reset."
    return [
        _recomputed(review.withdraw_page_check(unit, note, clock=clock))
        if unit.id in cited and review.was_page_checked(unit)
        else unit
        for unit in evidence
    ]


def checked_cited_ids(evidence: Mapping[str, Unit], cited_ids: Iterable[str]) -> list[str]:
    """The cited units whose page a person checked."""
    return [
        unit_id
        for unit_id in cited_ids
        if unit_id in evidence and review.was_page_checked(evidence[unit_id])
    ]
