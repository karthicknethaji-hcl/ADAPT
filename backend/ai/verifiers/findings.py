"""What a verifier returns (spec 02 AIS-08, AIS-09).

A verifier is a pure function: the same input gives the same output, it reads no file, makes no call
and imports nothing from the model call (the gateway or the prompt loader). It returns a list of
findings. An empty list means the unit passed.

A finding has an action. "reject" means the unit failed and is rejected with the reason, never
repaired (non-negotiable 3). "review" means the script cannot decide and a person should look: the
unit is not rejected, and the run record lists it. A reason names the rule and the position, never
the text of a document, so it is safe to show and to store.
"""

from dataclasses import dataclass
from typing import Final, Literal

Action = Literal["reject", "review"]

REJECT: Final[Action] = "reject"
REVIEW: Final[Action] = "review"


@dataclass(frozen=True)
class Finding:
    verifier: str
    reason: str
    #: The unit, step, node or page the finding is about. None for a finding about the whole reply.
    unit_ref: str | None = None
    action: Action = "reject"


def rejections(findings: list[Finding]) -> list[Finding]:
    return [finding for finding in findings if finding.action == REJECT]


def reviews(findings: list[Finding]) -> list[Finding]:
    return [finding for finding in findings if finding.action == REVIEW]
