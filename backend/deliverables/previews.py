"""The Decide and Deliver previews (spec 07 DCD-01 to DCD-05, RDM-01 to RDM-04). Both are stubs
labelled Upcoming: nothing is generated or saved, a cost or benefit is never created, and a card
shows only what is recorded. The Deliver mapping from disposition to column is a proposal in spec 07
(RDM-02, "P: mapping"), so the page says so and a requirement with no recorded disposition has its
own column instead of defaulting to Later (decision D-09)."""

from collections.abc import Sequence
from typing import Protocol

from deliverables.facts import ArtefactFacts
from deliverables.schemas import (
    CountLine,
    DecideState,
    DeliverState,
    RoadmapCard,
    RoadmapColumn,
    TemplateRow,
)

DECIDE_BANNER = (
    "Preview of the business case template. Nothing here is generated or saved in this version. "
    "Costs and benefits stay blank until real figures are recorded."
)
DELIVER_BANNER = (
    "Preview of the roadmap and features view. The cards come from the requirements and their "
    "recorded dispositions. Dates and owners stay blank until they are recorded."
)
MAPPING_NOTE = (
    "Proposed mapping, not a rule: Standard Fit to Now; Configurable and Local Process Change to "
    "Next; Unsupported and Not Evidenced to Later. A requirement with no recorded disposition is "
    "not placed."
)


class LineLike(Protocol):
    """The four recorded fields of a fit-gap line that a card shows (a design `LineOut`)."""

    @property
    def req_id(self) -> str: ...
    @property
    def description(self) -> str: ...
    @property
    def disposition(self) -> str | None: ...
    @property
    def question(self) -> str | None: ...


EARLIER = "From Earlier Phases"
NEEDED = "Input Needed"

_NOW = {"Standard Fit"}
_NEXT = {"Configurable", "Local Process Change"}
_LATER = {"Unsupported", "Not Evidenced"}


def _row(number: int, title: str, text: str, chip: str) -> TemplateRow:
    variant = "green" if chip == EARLIER else "amber" if chip == NEEDED else "neutral"
    return TemplateRow(number=number, title=title, text=text, chip=chip, variant=variant)


def decide(
    initiative_id: str,
    name: str,
    badge: str | None,
    facts: ArtefactFacts,
    *,
    live: bool = False,
    open_items: str | None,
) -> DecideState:
    has_map = facts.capability_map is not None
    options = facts.generated is not None
    rows = [
        _row(
            1,
            "Problem and Objectives",
            "Taken from the exercise you described and the findings.",
            EARLIER if has_map else NEEDED,
        ),
        _row(
            2,
            "Options Considered",
            "The target solutions you compared, with their fit-gap summary.",
            EARLIER if options else NEEDED,
        ),
        _row(
            3,
            "Costs and Effort",
            "One-off and running costs, each with its basis. No figures are invented.",
            NEEDED,
        ),
        _row(
            4,
            "Benefits",
            "Linked to the KPIs you named. Targets stay blank until recorded.",
            NEEDED,
        ),
        _row(
            5,
            "Risks and Dependencies",
            "Open items and unsupported requirements from the fit-gap.",
            EARLIER if facts.evidence_units else NEEDED,
        ),
        _row(
            6,
            "Recommendation",
            "A recommended option with the reasoning shown.",
            "Pending Your Decision",
        ),
        _row(7, "Approvals", "Named approvers and the date of each approval.", "Not Started"),
    ]
    levels = (
        ", ".join(f"Level {n}: {facts.map_levels.get(n, 0)}" for n in (1, 2, 3, 4))
        if has_map
        else None
    )
    pulled = [
        CountLine(label="Initiative", value=name),
        CountLine(label="Capability Map", value=levels),
        CountLine(
            label="Requirements",
            value=f"{facts.requirements} requirements" if facts.requirements else None,
        ),
        CountLine(label="Open Items", value=open_items),
        CountLine(label="Cost and Effort", value=None),
        CountLine(label="Benefits", value=None),
    ]
    return DecideState(
        initiative_id=initiative_id,
        name=name,
        badge="reference"
        if badge == "reference"
        else "synthetic"
        if badge == "synthetic"
        else None,
        live=live,
        banner=DECIDE_BANNER,
        rows=rows,
        pulled=pulled,
        can_do_later=[
            "Compare options on cost, risk and fit.",
            "Record assumptions next to every number.",
            "Export the business case for approval.",
        ],
    )


def _sentence(text: str) -> str:
    return text if text[-1] in ".?!" else text + "."


def _card(line: LineLike) -> RoadmapCard:
    """Only what is recorded: the disposition and, where one is recorded, the fit-gap question."""
    parts = [_sentence(line.disposition)] if line.disposition else []
    if line.question:
        parts.append(_sentence(line.question))
    return RoadmapCard(
        id=line.req_id, title=f"{line.description} ({line.req_id})", text=" ".join(parts)
    )


def _feeds(count: int) -> str | None:
    if count == 0:
        return None
    return (
        "1 requirement feeds the feature list"
        if count == 1
        else f"{count} requirements feed the feature list"
    )


def deliver(
    initiative_id: str,
    name: str,
    badge: str | None,
    lines: Sequence[LineLike],
    *,
    live: bool = False,
) -> DeliverState:
    buckets: dict[str, list[RoadmapCard]] = {"now": [], "next": [], "later": [], "unplaced": []}
    for line in lines:
        d = line.disposition
        key = (
            "now" if d in _NOW else "next" if d in _NEXT else "later" if d in _LATER else "unplaced"
        )
        buckets[key].append(_card(line))
    columns = [
        RoadmapColumn(key="now", title="Now", sub="Fits the target as it is", cards=buckets["now"]),
        RoadmapColumn(
            key="next",
            title="Next",
            sub="Needs configuration or a process change",
            cards=buckets["next"],
        ),
        RoadmapColumn(
            key="later",
            title="Later",
            sub="Waits on answers or a workaround",
            cards=buckets["later"],
        ),
        RoadmapColumn(
            key="unplaced",
            title="No disposition recorded",
            sub="Not placed until a disposition is recorded",
            cards=buckets["unplaced"],
        ),
    ]
    recorded = any(line.disposition for line in lines)
    return DeliverState(
        initiative_id=initiative_id,
        name=name,
        badge="reference"
        if badge == "reference"
        else "synthetic"
        if badge == "synthetic"
        else None,
        live=live,
        banner=DELIVER_BANNER,
        columns=columns,
        from_requirements=recorded,
        mapping_note=MAPPING_NOTE,
        release_plan=[
            CountLine(label="Release Dates", value=None),
            CountLine(label="Team and Owners", value=None),
            CountLine(
                label="Features in Scope",
                value=_feeds(len(lines)),
            ),
        ],
    )


__all__ = ["decide", "deliver"]
