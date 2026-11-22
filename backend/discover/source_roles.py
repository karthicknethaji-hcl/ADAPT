"""Which sources count as evidence of today's practice (spec 05 5.2; spec 10 REF-07 and R3).

Units from a source whose role is not As-Is never count as as-is evidence. A live source carries its
role in its record. The reference initiative's sources carry no role in the loaded data, so the
roles
of spec 10 section 4 are used [F: "use" text of the v0.8 file, as that spec records it]:
1A, CW, HW and CS are As-Is; QA is Reference; 1C and SWIFT are Target; BRIEF is the Brief. This
gives the 311 as-is units of story R3 (239 + 43 + 29).
"""

from collections.abc import Mapping
from typing import Final

AS_IS: Final = "As-Is"
REFERENCE_SOURCE_ROLES: Final[Mapping[str, str]] = {
    "1A": "As-Is",
    "CW": "As-Is",
    "HW": "As-Is",
    "CS": "As-Is",
    "QA": "Reference",
    "1C": "Target",
    "SWIFT": "Target",
    "BRIEF": "Brief",
}


def as_is_source_ids(roles: Mapping[str, str | None]) -> frozenset[str]:
    """The ids of the sources whose role is As-Is. A source with no recorded role is not counted:
    nothing is assumed about it."""
    return frozenset(source_id for source_id, role in roles.items() if role == AS_IS)
