"""The Overview (spec 07 OVW-01 to OVW-05): the next action, the pipeline, what is in the initiative
and what needs a decision. The phase states and the next action are Home's own: this takes the
HomeEntry that Home shows, so the two screens read one derivation and cannot disagree (M8 plan v2).
A count that has not been produced is None and reads "Not recorded" (FND-06)."""

from app.schemas import HomeEntry
from app.services import progress
from deliverables.catalog import PHASE_LINES, PHASES
from deliverables.facts import ArtefactFacts
from deliverables.schemas import CountLine, NextActionOut, PipelineOut, PipelineState

_NEXT: dict[str, NextActionOut] = {
    progress.GENERATE_MAP: NextActionOut(
        title="Generate the capability map",
        body="Tell us about the exercise. We build an industry capability map for you to test.",
        button="Continue",
        path="frame",
    ),
    progress.CONFIRM_BASELINE: NextActionOut(
        title="Confirm the baseline",
        body="Every item is a hypothesis. Refine what is off, then confirm.",
        button="Open the Map",
        path="frame",
    ),
    progress.ADD_DOCUMENTS: NextActionOut(
        title="Add documents",
        body="As-is evidence shows how today's process lines up with the map.",
        button="Open Discover",
        path="discover",
    ),
    progress.ANALYSE_DOCUMENTS: NextActionOut(
        title="Analyse the documents",
        body="The analysis reads every page and lists what it could not read.",
        button="Open Discover",
        path="discover",
    ),
    progress.REVIEW_FINDINGS: NextActionOut(
        title="Review the findings",
        body="See the process map, the gaps and the open questions, then approve the baseline.",
        button="Open the Findings",
        path="discover",
    ),
    progress.CHOOSE_TARGET: NextActionOut(
        title="Choose a target solution",
        body="Compare today's process with a target and list what has to change.",
        button="Open Design and Validate",
        path="design",
    ),
    progress.REVIEW_FIT_GAP: NextActionOut(
        title="Review the fit-gap",
        body="Check each line against the target, then confirm the fit-gap.",
        button="Open Design and Validate",
        path="design",
    ),
}
_ALL_DONE = NextActionOut(
    title="Open your deliverables",
    body="Everything recorded so far is listed with its status.",
    button="Open Deliverables",
    path="deliverables",
)
_PHASE_PATHS = ("frame", "discover", "design", "decide", "deliver")


def next_action(entry: HomeEntry) -> NextActionOut:
    return _NEXT.get(entry.next or "", _ALL_DONE)


def _frame_status(state: str, facts: ArtefactFacts) -> str:
    if state == "done":
        return f"Baseline Version {facts.map_version}" if facts.map_version else "Baseline"
    if state == "supplied":
        return "Supplied, not confirmed"
    return "Map to Confirm" if facts.capability_map is not None else "Not Started"


def _discover_status(state: str, facts: ArtefactFacts) -> str:
    if state == "done":
        return f"Approved, Version {facts.discover_label}"
    if state == "current":
        return "Findings to Review" if facts.evidence_units else "Ready to Start"
    return "Waits for Frame"


def _design_status(state: str, facts: ArtefactFacts) -> str:
    if state == "done":
        return f"Confirmed, Version {facts.design_label}"
    if state == "current":
        in_progress = facts.target is not None or facts.generated is not None
        return "In Progress" if in_progress else "Ready to Start"
    return "Waits for Discover"


def pipeline(entry: HomeEntry, facts: ArtefactFacts) -> list[PipelineOut]:
    statuses = (
        _frame_status(entry.phases[0], facts),
        _discover_status(entry.phases[1], facts),
        _design_status(entry.phases[2], facts),
        "Upcoming",
        "Upcoming",
    )
    items: list[PipelineOut] = []
    for index, name in enumerate(PHASES):
        phase_state = entry.phases[index]
        if index >= 3:
            shown: PipelineState = "upcoming"
        elif phase_state == "done":
            shown = "done"
        elif phase_state == "todo":
            shown = "todo"
        else:  # current, or a supplied map not yet confirmed
            shown = "current"
        items.append(
            PipelineOut(
                number=index + 1,
                name=name,
                line=PHASE_LINES[index],
                status=statuses[index],
                state=shown,
                path=_PHASE_PATHS[index],
            )
        )
    return items


def open_items_text(recorded: int | None, computed: int | None) -> str | None:
    """Worded as Home words it (M5 R12): the recorded count and the computed one side by side,
    never added together. Neither recorded nor computed is None ("Not recorded")."""
    if recorded is None and computed is None:
        return None
    first = "Not recorded" if recorded is None else f"{recorded} recorded"
    second = (
        "computed: Not recorded"
        if computed is None
        else "computed: None"
        if computed == 0
        else f"{computed} computed"
    )
    return f"{first}, {second}"


def _map_text(facts: ArtefactFacts) -> str | None:
    if facts.capability_map is None:
        return None
    levels = ", ".join(f"Level {n}: {facts.map_levels.get(n, 0)}" for n in (1, 2, 3, 4))
    if facts.map_confirmed:
        return f"{levels}, baseline v{facts.map_version}" if facts.map_version else levels
    return f"{levels}, not confirmed"


def counts(entry: HomeEntry, facts: ArtefactFacts, steps: int | None) -> list[CountLine]:
    """In This Initiative (OVW-04). A count that has not been produced is None."""
    return [
        CountLine(label="Capability Map", value=_map_text(facts)),
        CountLine(
            label="As-Is Sources", value=f"{facts.sources} sources" if facts.sources else None
        ),
        CountLine(label="Process Steps", value=None if steps is None else f"{steps} steps"),
        CountLine(
            label="Open Items", value=open_items_text(entry.open_items, entry.computed_open_items)
        ),
    ]
