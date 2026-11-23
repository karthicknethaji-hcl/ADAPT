"""Real ids, assigned by code only (M5 plan section 3c; spec 02 4.3, plan A1, A2, A4).

The model returns temporary ids (u-1, s-1, l-1, t-1). A temporary id means something only inside
one call; the model never creates a real id. After a reply passes its schema check, code gives each
item its real id once, in the order the reply returned them, and an id is never renumbered or reused
(a rejected unit has its id too).

- evidence unit  EU-<source id>-<page, 3 digits>-<sequence on the page, 2 digits, or 3 from the
                 hundredth unit>, for example EU-S1-006-01 and EU-S1-006-100 (the reference's own
                 form is EU-1A-004-01). A page with 99 units or fewer has the ids it always had.
- process step   ST-01, ST-02 ... in the order returned.
- stage, lane    STG-01 ... and LN-01 ... in the order returned. [P] The names are mine: the plan
                 says only "stable ids from their order".
- flow           FL-<from step>-<to step>, for example FL-ST-01-ST-02: the same two steps always
                 give the same id, and one pair gives one flow, so no duplicate can exist.

Every real id is a unit id the repository accepts (letters, digits, dots, hyphens, underscores).

A1: `line_index` is the index of the line, within the serialised page text, where a unit's quote
starts. It is a reviewer aid shown in Details, and it is never the unit's location (that is the
page). A2: when that line came from a drawn arrow, the unit says "relation read from a drawn arrow".
"""

import re
from bisect import bisect_right
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from typing import Final

from ai.verifiers.discover_units import UnitLocation, unit_id_page_matches_location
from ai.verifiers.findings import Finding
from ai.verifiers.text import norm, quote_parts
from discover.serialise import CONNECTOR_KIND, SerialisedPage
from repository.paths import unit_id_problem

#: A page holds at most this many units. The sequence is two digits up to 99 and three from 100
#: (23 Nov 2026: a dense page of a form held more than 99 statements), and the id form is checked
#: by `unit_id_page_matches_location`. A reply with more is a failed ask. [P]
MAX_UNITS_PER_PAGE: Final = 999
_UNIT_ID: Final = re.compile(r"EU-(?P<source>.+)-(?P<page>[0-9]{3})-(?P<sequence>[0-9]{2,3})")


class IdCapacityExceeded(Exception):
    """A page was given more units than its id form can number. Nothing was assigned."""

    def __init__(self, source_id: str, page_no: int) -> None:
        super().__init__(
            f"page {page_no} of {source_id} holds more than {MAX_UNITS_PER_PAGE} units, which the "
            "id form cannot number"
        )
        self.source_id = source_id
        self.page_no = page_no


def unit_id(source_id: str, page_no: int, sequence: int) -> str:
    """EU-S1-006-01. The page is three digits and the sequence two (three from 100)."""
    return f"EU-{source_id}-{page_no:03d}-{sequence:02d}"


def step_id(number: int) -> str:
    return f"ST-{number:02d}"


def stage_id(number: int) -> str:
    return f"STG-{number:02d}"


def lane_id(number: int) -> str:
    return f"LN-{number:02d}"


def flow_id(from_step: str, to_step: str) -> str:
    """FL-ST-01-ST-02: deterministic, one per pair of steps."""
    return f"FL-{from_step}-{to_step}"


def id_is_valid(candidate: str) -> bool:
    """True if the repository accepts the id as a unit id."""
    return unit_id_problem(candidate) is None


class UnitIdAllocator:
    """Gives evidence units their ids. Seeded with the ids already stored (rejected ones too), so an
    id is never reused, even when a retry adds units to a page that already has some."""

    def __init__(self, existing: Iterable[str] = ()) -> None:
        self._count: Counter[tuple[str, int]] = Counter()
        for existing_id in existing:
            parsed = _UNIT_ID.fullmatch(existing_id)
            if parsed is not None:
                key = (parsed["source"], int(parsed["page"]))
                self._count[key] = max(self._count[key], int(parsed["sequence"]))

    def next(self, source_id: str, page_no: int) -> str:
        """The next id on the page. Raises IdCapacityExceeded when the page is full."""
        key = (source_id, page_no)
        if self._count[key] >= MAX_UNITS_PER_PAGE:
            raise IdCapacityExceeded(source_id, page_no)
        self._count[key] += 1
        return unit_id(source_id, page_no, self._count[key])

    def assign(self, pages: Sequence[tuple[str, int]]) -> list[str]:
        """Ids for units on the given (source, page) pairs, in the order given. All or none: if one
        page is full, nothing is taken."""
        saved = Counter(self._count)
        try:
            return [self.next(source, page) for source, page in pages]
        except IdCapacityExceeded:
            self._count = saved
            raise


def capacity_findings(pages: Sequence[tuple[str, int]], taken: Iterable[str] = ()) -> list[Finding]:
    """A finding for each page that would hold more than 99 units once the units are added. A
    reply with such a page is a failed ask (reply level, so it names no unit)."""
    allocator = UnitIdAllocator(taken)
    found: list[Finding] = []
    reported: set[tuple[str, int]] = set()
    for source, page in pages:
        try:
            allocator.next(source, page)
        except IdCapacityExceeded:
            if (source, page) not in reported:
                reported.add((source, page))
                found.append(
                    Finding(
                        "unit_id_capacity",
                        f"page {page} of {source} would hold more than {MAX_UNITS_PER_PAGE} units",
                        f"{source}/p. {page}",
                    )
                )
    return found


def line_index_of(quote: str, page: SerialisedPage) -> int | None:
    """A1: the index of the line of the page text where the quote starts, or None if it cannot be
    placed. The match is the one the quote check makes: letters and digits only, the first part of
    a quote cut with an ellipsis, the first place it is found."""
    parts = quote_parts(quote)
    if not parts:
        return None
    normalised = [norm(line.text) for line in page.lines]
    starts = [0]
    for text in normalised:
        starts.append(starts[-1] + len(text))
    offset = "".join(normalised).find(parts[0])
    if offset < 0:
        return None
    return bisect_right(starts, offset) - 1


def relation_from_arrow(index: int | None, page: SerialisedPage) -> bool:
    """A2: True when the line the quote starts on came from a drawn arrow (a connector)."""
    return page.kind_at(index) == CONNECTOR_KIND


def unit_id_matches(unit_ids: Mapping[str, tuple[str, str]]) -> list[Finding]:
    """The page-equals-location check over {unit id: (source id, location)}: a thin call to the
    verifier so every id this module hands out is checked the same way the library checks it."""
    return unit_id_page_matches_location(
        [UnitLocation(uid, source, location) for uid, (source, location) in unit_ids.items()]
    )


__all__ = [
    "MAX_UNITS_PER_PAGE",
    "IdCapacityExceeded",
    "UnitIdAllocator",
    "capacity_findings",
    "flow_id",
    "id_is_valid",
    "lane_id",
    "line_index_of",
    "relation_from_arrow",
    "stage_id",
    "step_id",
    "unit_id",
    "unit_id_matches",
]
