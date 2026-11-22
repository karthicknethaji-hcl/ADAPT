"""Confirming the fit-gap (spec 06 DSV-19, spec 04 FRM-18 and FRM-19 are the pattern). Pure: the
gate,
the wording and the version record are built here from facts the service reads.

DSV-19, quoted: "The Design and validate gate ("requirements and fit confirmed") freezes a version
with a version record, as in spec 04 (FRM-18). It is blocked while any Must-Have requirement has no
recorded disposition."

Rules, each tested:
- The gate refuses, with a plain reason and nothing changed, when: the version is already confirmed
  and frozen; a run is going; there is no requirement; no target was chosen; the fit-gap has not
  been made (neither by a run nor by the deterministic path); a Must-Have requirement has no
  recorded disposition (the ids are named).
- With no target document the fit-gap is made without a model (every line is Not Evidenced). Not
  Evidenced is a recorded disposition, so that case never blocks the gate (M7 amendment C). It is
  not a conflict with DSV-19: the line has a disposition, and it says so.
- Once confirmed, every change is refused with one sentence until the next version is opened as a
  draft; the earlier record stays; the next confirmation writes the next label.
- A confirmed version is "stale" when Discover's baseline moved on since the fit-gap was made, or
  the target was changed after (spec 06 5.5).

Small decisions taken here, each [P]:
- [P] A fit-gap that was never made blocks the gate ("The fit-gap has not been made"): otherwise a
  set of requirements with no Must-Have would confirm with nothing evidenced.
- [P] The version label follows Discover's: 0.1 first, then one more than the highest.
- [P] These label functions are written here and not shared with Discover's `approve` module, so
  Discover's code is untouched (M7 rule 3). Two uses, not three.
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Final

from app.actor import LOCAL_ACTOR
from design.models import (
    NOT_RECORDED,
    DesignCounts,
    DesignVersionRecord,
    DesignVersionsFile,
    Generated,
)
from discover.edit_errors import EditConflict

FIRST_VERSION: Final = "0.1"
CONFIRM_LABEL: Final = "Confirm Fit-Gap"

#: What a version freezes, and what this version does not build (DSV-22 and the spec's non-goals).
FROZEN: Final = (
    "Target Solution Profile",
    "Target documents and the units read from them",
    "Requirements and their source rules",
    "Fit-gap lines: disposition, gap type and target evidence",
    "Edits and their reasons",
)
NOT_BUILT: Final = (
    "Acceptance criteria and test scripts (not in v1)",
    "Retain, standardise or retire; origin classes; effect fields (not in v1)",
    "Reviewer agreement on the sample: Not recorded",
)

ALREADY_CONFIRMED: Final = "The fit-gap is already confirmed. Nothing was changed."
RUN_ACTIVE: Final = "A run is going, so the fit-gap cannot be confirmed now. Nothing was changed."
NO_REQUIREMENTS: Final = (
    "There is no requirement yet. Send rules to requirements first. Nothing was changed."
)
NO_TARGET: Final = "No target solution was chosen. Nothing was changed."
NOT_MADE: Final = "The fit-gap has not been made yet. Run the Fit-Gap first. Nothing was changed."
NOT_CONFIRMED: Final = (
    "There is no confirmed fit-gap to open a new version from. Nothing was changed."
)


class ConfirmRefused(EditConflict):
    """The fit-gap cannot be confirmed now, and why. Nothing was changed (HTTP 409)."""


def _minor(label: str) -> int | None:
    parts = label.split(".")
    return int(parts[1]) if len(parts) == 2 and parts[1].isdecimal() else None


def _highest(labels: Iterable[str]) -> int:
    return max((n for label in labels if (n := _minor(label)) is not None), default=0)


def latest_confirmed(file: DesignVersionsFile) -> str | None:
    if not file.versions:
        return None
    return f"0.{_highest(record.version for record in file.versions)}"


def next_label(file: DesignVersionsFile) -> str:
    if not file.versions:
        return FIRST_VERSION
    return f"0.{_highest(record.version for record in file.versions) + 1}"


def current_label(file: DesignVersionsFile) -> str:
    return file.draft or latest_confirmed(file) or FIRST_VERSION


def is_confirmed(file: DesignVersionsFile) -> bool:
    return bool(file.versions)


def is_frozen(file: DesignVersionsFile) -> bool:
    """Confirmed and no draft open: every change is refused."""
    return is_confirmed(file) and file.draft is None


def frozen_sentence(file: DesignVersionsFile) -> str:
    latest = latest_confirmed(file) or FIRST_VERSION
    return (
        f"Design and Validate version {latest} is confirmed and frozen. "
        f"Open version 0.{_highest([latest]) + 1} to change it."
    )


def footer_text(file: DesignVersionsFile) -> str | None:
    if file.draft is not None:
        earlier = latest_confirmed(file) or FIRST_VERSION
        return f"Version {file.draft} is a draft. Version {earlier} stays as it was confirmed."
    latest = latest_confirmed(file)
    return None if latest is None else f"Fit-gap confirmed. Version {latest} is frozen."


def chip_text(file: DesignVersionsFile) -> str | None:
    if file.draft is not None:
        return f"Draft, Version {file.draft}"
    latest = latest_confirmed(file)
    return None if latest is None else f"Confirmed, Version {latest}"


@dataclass(frozen=True, slots=True)
class Facts:
    requirements: int
    target_chosen: bool
    made: bool
    run_active: bool
    #: Must-Have requirements (proposed Yes) with no recorded disposition, by id.
    must_have_open: Sequence[str]


def blocker(facts: Facts) -> str | None:
    """The first reason the fit-gap cannot be confirmed now, in the order the gate checks."""
    if facts.run_active:
        return RUN_ACTIVE
    if not facts.target_chosen:
        return NO_TARGET
    if facts.requirements == 0:
        return NO_REQUIREMENTS
    if not facts.made:
        return NOT_MADE
    if facts.must_have_open:
        shown = ", ".join(facts.must_have_open[:3])
        more = len(facts.must_have_open) - 3
        names = f"{shown} and {more} more" if more > 0 else shown
        what = (
            "is a Must-Have with no recorded disposition"
            if len(facts.must_have_open) == 1
            else "are Must-Have requirements with no recorded disposition"
        )
        return f"{names} {what}. Nothing was changed."
    return None


def check_gate(file: DesignVersionsFile, facts: Facts) -> None:
    if is_frozen(file):
        raise ConfirmRefused(ALREADY_CONFIRMED)
    reason = blocker(facts)
    if reason is not None:
        raise ConfirmRefused(reason)


def check_can_open(file: DesignVersionsFile) -> None:
    if not is_confirmed(file):
        raise ConfirmRefused(NOT_CONFIRMED)
    if file.draft is not None:
        raise ConfirmRefused(
            f"Version {file.draft} is already open as a draft. Nothing was changed."
        )


def build_record(
    file: DesignVersionsFile,
    *,
    at: str,
    mode: str,
    discover_version: str | None,
    target: str,
    counts: DesignCounts,
    generated: Generated | None,
    checks_run: Sequence[str],
) -> DesignVersionRecord:
    """The version record for the next label. A blank is "Not recorded", never 0 or a guess."""
    return DesignVersionRecord(
        version=next_label(file),
        date=at[:10],
        confirmed_by=LOCAL_ACTOR,
        confirmed_at=at,
        mode="reference" if mode == "reference" else "live",
        discover_version=discover_version or NOT_RECORDED,
        target=target,
        counts=counts,
        generated=generated,
        frozen=list(FROZEN),
        not_built=list(NOT_BUILT),
        checks_run=list(checks_run) or [NOT_RECORDED],
    )


def confirmed_file(file: DesignVersionsFile, record: DesignVersionRecord) -> DesignVersionsFile:
    kept = [item for item in file.versions if item.version != record.version]
    return file.model_copy(update={"versions": [*kept, record], "draft": None})


def opened_file(file: DesignVersionsFile) -> DesignVersionsFile:
    return file.model_copy(update={"draft": next_label(file)})


__all__ = [
    "ALREADY_CONFIRMED",
    "CONFIRM_LABEL",
    "FIRST_VERSION",
    "FROZEN",
    "NOT_BUILT",
    "ConfirmRefused",
    "Facts",
    "blocker",
    "build_record",
    "check_can_open",
    "check_gate",
    "chip_text",
    "confirmed_file",
    "current_label",
    "footer_text",
    "frozen_sentence",
    "is_confirmed",
    "is_frozen",
    "latest_confirmed",
    "next_label",
    "opened_file",
]
