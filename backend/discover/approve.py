"""Approving the Process Map baseline (M5 plan R6; spec 05 DIS-37; spec 04 FRM-18 and FRM-19 are the
pattern). Pure: the gate, the wording and the version record are built here from facts the service
reads; nothing here reads a file, asks a clock or writes.

What approval means. The Process Map baseline is frozen as a version with a version record. It is
NOT the end of Discover: Roles and RACI, Map vs Evidence and Gaps and Questions are not frozen in
this version and the record says so (R6). Solution Options is not part of Discover (Nethaji, 22
Nov 2026): it belongs to Design, so this record never mentions it. The words "Discover is approved"
are
never written by this code, because they would say more than was approved.

Rules, each tested:
- The gate refuses, with a plain reason and nothing changed, when: the baseline is already approved
  and frozen; an analysis is running; there is no process map; the analysis of a live initiative
  did not finish all three of its stages (the map, the capability links and the open items: "Run
  Retry first"; the reference initiative's loaded data stands in for them); the map has no step
  that is not rejected; there is no confirmed Frame baseline (the reference initiative counts its
  supplied map, and is allowed); or an image-read step is still unchecked (the count is given).
- Once approved, every edit is refused with one sentence (`frozen_sentence`) until the next version
  is opened as a draft; the earlier version record stays; the next approval writes the next label.
- The record and the open draft live in one records file, so a record and the flip of the state are
  one atomic write: a failed write leaves the file as it was.

Small decisions taken here, each [P] (a proposal, not agreed):
- [P] The reference initiative's missing Frame confirmation is allowed: its map is supplied, and it
  carries its own map version. A live initiative needs a confirmed baseline (R9).
- [P] A step counts toward "has steps" and toward the counts when it is not rejected (by a person or
  by a verifier); a flow when it is not removed and neither end is a rejected step; an evidence unit
  when it is not rejected. Stages and lanes are the verified ones the map draws.
- [P] "Unchecked image-read step" is the step flag of spec 05 5.2: a cited unit read from an image
  that no person has checked. Accepting a step does not clear it; Mark This Page as Checked does.
- [P] The footer wording for unchecked image-read steps uses "Review" (R6) and keeps the quoted
  marker of the spec.
- [P] Which checks ran: the verifiers the analysis runs' prompts name (a stage that finished ran all
  of them: `RunContext.account` fails closed otherwise). Not recorded for the reference initiative,
  whose checks are not recorded.
- [P] The version record's `frozen` list is built from the stages that really completed, and
  anything that was not built is added to `not_built` with the words "not built in this version"
  (M5 review, finding 1). The gate makes that list empty for a live approval today; it is kept so a
  record can never claim more than was stored.
- [P] The version label after the first is the highest minor number plus one (as Frame does).
"""

from collections.abc import Collection, Iterable, Sequence
from dataclasses import dataclass
from typing import Final

from app.actor import LOCAL_ACTOR
from discover.edit_errors import EditConflict
from discover.stores import (
    NOT_RECORDED,
    Count,
    DiscoverVersionRecord,
    VersionCounts,
    VersionsFile,
)

FIRST_VERSION: Final = "0.1"

#: What the version freezes (R6). Handovers and control points are computed from the rest.
FROZEN: Final = (
    "Sources and page inventory",
    "Evidence units",
    "Stages and lanes",
    "Process steps and flows",
    "Capability links (with the map version used)",
    "Handovers and control points, computed from the above",
)
#: Built, but not frozen in this version (R6): the screen shows each as "not frozen in this
#: version".
NOT_BUILT: Final = ("Roles and RACI", "Map vs Evidence", "Gaps and Questions")
NOT_BUILT_TEXT: Final = "not frozen in this version"
#: A part the analysis did not finish: it was never built for this version.
ABSENT_TEXT: Final = "not built in this version"

#: What each stored stage of a live analysis makes, in words for the refusal and the record.
STAGE_WORDS: Final = {
    "assembled": "the process map",
    "linked": "the links to the capability map",
    "items": "the open items",
}
#: The stage a frozen part needs. None: it exists as soon as there is a map to approve.
_FROZEN_NEEDS: Final = (
    (FROZEN[0], None),
    (FROZEN[1], "assembled"),
    (FROZEN[2], "assembled"),
    (FROZEN[3], "assembled"),
    (FROZEN[4], "linked"),
    (FROZEN[5], "assembled"),
)
#: The part the "items" stage makes. It is not in FROZEN (the spec lists only the map's parts), so a
#: record that lacks it names it under `not_built`.
OPEN_ITEMS_PART: Final = "Open items (Not Supplied and Differences)"

ALREADY_APPROVED: Final = "The Process Map baseline is already approved. Nothing was changed."
RUN_ACTIVE: Final = (
    "An analysis is running, so the baseline cannot be approved now. Nothing was changed."
)
NO_MAP: Final = "There is no process map to approve yet. Nothing was changed."
NO_STEPS: Final = "The process map has no step that is not rejected. Nothing was changed."
NO_BASELINE: Final = (
    "Confirm the capability map baseline in Frame before approving. Nothing was changed."
)


def incomplete_text(missing: Sequence[str]) -> str:
    """The refusal when an analysis did not finish every stage (M5 review, finding 1)."""
    words = [STAGE_WORDS.get(stage, stage) for stage in missing]
    return (
        f"The analysis did not finish: {' and '.join(words)} "
        f"{'is' if len(words) == 1 else 'are'} missing. Run Retry first. Nothing was changed."
    )


NOT_APPROVED: Final = (
    "There is no approved Process Map baseline to open a new version from. Nothing was changed."
)


class ApprovalRefused(EditConflict):
    """The baseline cannot be approved now, and why. Nothing was changed (HTTP 409)."""


def image_steps_text(count: int) -> str:
    """The footer when image-read steps are still unchecked (DIS-37). The plan's wording: a
    spot-check is needed and the step is marked "Review" (the spec's "To check" is corrected)."""
    subject = "1 image-read step needs" if count == 1 else f"{count} image-read steps need"
    return f"{subject} a spot-check before approval. Select a step marked “Review”."


# --- versions -------------------------------------------------------------------------------------


def _minor(label: str) -> int | None:
    parts = label.split(".")
    return int(parts[1]) if len(parts) == 2 and parts[1].isdecimal() else None


def _highest(labels: Iterable[str]) -> int:
    return max((n for label in labels if (n := _minor(label)) is not None), default=0)


def latest_approved(file: VersionsFile) -> str | None:
    """The label of the latest approved version, or None before the first approval."""
    if not file.versions:
        return None
    return f"0.{_highest(record.version for record in file.versions)}"


def next_label(file: VersionsFile) -> str:
    """The label the next approval writes: 0.1 first, then one more than the highest."""
    if not file.versions:
        return FIRST_VERSION
    return f"0.{_highest(record.version for record in file.versions) + 1}"


def current_label(file: VersionsFile) -> str:
    """The version the screen is working on: the open draft, else the latest approved, else 0.1."""
    return file.draft or latest_approved(file) or FIRST_VERSION


def is_approved(file: VersionsFile) -> bool:
    return bool(file.versions)


def is_frozen(file: VersionsFile) -> bool:
    """Approved and no draft open: every edit is refused."""
    return is_approved(file) and file.draft is None


def frozen_sentence(file: VersionsFile) -> str:
    """The one refusal every edit gives while the baseline is frozen (R6)."""
    latest = latest_approved(file) or FIRST_VERSION
    following = f"0.{_highest([latest]) + 1}"
    return (
        f"Process Map baseline approved. Version {latest} is frozen. "
        f"Open version {following} to change it."
    )


def footer_text(file: VersionsFile) -> str | None:
    """The footer once there is an approval. None before the first approval: the screen words the
    footer from the blockers."""
    if file.draft is not None:
        earlier = latest_approved(file) or FIRST_VERSION
        return f"Version {file.draft} is a draft. Version {earlier} stays as it was approved."
    latest = latest_approved(file)
    if latest is None:
        return None
    return f"Process Map baseline approved. Version {latest} is frozen."


def chip_text(file: VersionsFile) -> str | None:
    """The phase chip once there is an approval, else None ("In Progress" is the screen's)."""
    if file.draft is not None:
        return f"Version {file.draft}, Draft"
    latest = latest_approved(file)
    return None if latest is None else f"Process Map approved, Version {latest}"


# --- the gate -------------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Facts:
    """What the gate needs. `steps` and `unchecked_image_steps` count steps not rejected."""

    analysed: bool
    steps: int
    unchecked_image_steps: int
    run_active: bool
    baseline_ok: bool
    #: The stages of the analysis that did not complete (a live initiative; the reference's loaded
    #: data stands in for them, so it passes none).
    missing_stages: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Blockers:
    """Why approval is not possible now. `other` is the first reason that is not an unchecked
    image-read step; `footer` is the line the screen shows for the blocker that applies."""

    unchecked_image_steps: int
    other: str | None

    @property
    def footer(self) -> str | None:
        if self.other is not None:
            return self.other
        if self.unchecked_image_steps:
            return image_steps_text(self.unchecked_image_steps)
        return None

    @property
    def none(self) -> bool:
        return self.footer is None


def blockers(facts: Facts) -> Blockers:
    """The reasons approval is not possible now, in the order the gate checks them."""
    other: str | None = None
    if facts.run_active:
        other = RUN_ACTIVE
    elif not facts.analysed:
        other = NO_MAP
    elif facts.missing_stages:
        other = incomplete_text(facts.missing_stages)
    elif facts.steps == 0:
        other = NO_STEPS
    elif not facts.baseline_ok:
        other = NO_BASELINE
    return Blockers(unchecked_image_steps=facts.unchecked_image_steps, other=other)


def check_gate(file: VersionsFile, facts: Facts) -> None:
    """Raise ApprovalRefused with the plain reason, or return when the baseline may be approved."""
    if is_frozen(file):
        raise ApprovalRefused(ALREADY_APPROVED)
    found = blockers(facts)
    if found.footer is not None:
        raise ApprovalRefused(found.footer)


def check_can_open(file: VersionsFile) -> None:
    """Raise ApprovalRefused unless a baseline is approved and frozen."""
    if not is_approved(file):
        raise ApprovalRefused(NOT_APPROVED)
    if file.draft is not None:
        raise ApprovalRefused(
            f"Version {file.draft} is already open as a draft. Nothing was changed."
        )


# --- the record -----------------------------------------------------------------------------------


def frozen_and_not_built(completed: Collection[str] | None) -> tuple[list[str], list[str]]:
    """What a version really freezes and what it does not build. `completed` is the stages a live
    analysis finished; None is the reference initiative, whose loaded data stands in for them."""
    if completed is None:
        return list(FROZEN), list(NOT_BUILT)
    frozen = [part for part, needs in _FROZEN_NEEDS if needs is None or needs in completed]
    absent = [part for part, needs in _FROZEN_NEEDS if needs is not None and needs not in completed]
    if "items" not in completed:
        absent.append(OPEN_ITEMS_PART)
    return frozen, [*NOT_BUILT, *(f"{part}: {ABSENT_TEXT}" for part in absent)]


def count_value(value: int | None) -> Count:
    return NOT_RECORDED if value is None else value


def build_record(
    file: VersionsFile,
    *,
    at: str,
    mode: str,
    map_version: str | None,
    sources_used: Sequence[str],
    counts: VersionCounts,
    checks_run: Sequence[str],
    completed: Collection[str] | None = None,
) -> DiscoverVersionRecord:
    """The version record for the next label. `mode` is `reference` or `live`; a blank is written
    "Not recorded", never 0 or a guess. `frozen` and `not_built` follow `completed`."""
    frozen, not_built = frozen_and_not_built(completed)
    return DiscoverVersionRecord(
        version=next_label(file),
        date=at[:10],
        confirmed_by=LOCAL_ACTOR,
        confirmed_at=at,
        mode="reference" if mode == "reference" else "live",
        map_version=map_version or NOT_RECORDED,
        sources_used=list(sources_used),
        counts=counts,
        frozen=frozen,
        not_built=not_built,
        checks_run=list(checks_run) or [NOT_RECORDED],
    )


def approved_file(file: VersionsFile, record: DiscoverVersionRecord) -> VersionsFile:
    """The file after an approval: the record added (one per label) and no draft open."""
    kept = [item for item in file.versions if item.version != record.version]
    return file.model_copy(update={"versions": [*kept, record], "draft": None})


def opened_file(file: VersionsFile) -> VersionsFile:
    """The file after the next version is opened as a draft."""
    return file.model_copy(update={"draft": next_label(file)})


__all__ = [
    "ALREADY_APPROVED",
    "FIRST_VERSION",
    "FROZEN",
    "NOT_BUILT",
    "ABSENT_TEXT",
    "NOT_BUILT_TEXT",
    "ApprovalRefused",
    "Blockers",
    "Facts",
    "OPEN_ITEMS_PART",
    "STAGE_WORDS",
    "approved_file",
    "blockers",
    "build_record",
    "check_can_open",
    "check_gate",
    "chip_text",
    "count_value",
    "current_label",
    "footer_text",
    "frozen_and_not_built",
    "frozen_sentence",
    "incomplete_text",
    "image_steps_text",
    "is_approved",
    "is_frozen",
    "latest_approved",
    "next_label",
    "opened_file",
]
