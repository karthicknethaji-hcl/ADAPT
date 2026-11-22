"""Recent Activity (spec 07 OVW-06, 5.2): the latest changes, merged from the places the product
already records them. There is no single change log, so this reads each one and keeps only what
carries a time: the Frame change log, the Discover and Design version records, the target choice,
the fit-gap made, the reviews on units, and the runs that ended. Newest first; ties break on the
text so the order is stable. Nothing here is stored."""

from collections.abc import Iterable

from ai.runs.models import RunRecord
from deliverables.schemas import ActivityOut
from design.store import DesignStore
from discover.stores import DiscoverStore
from frame.models import MapChange
from frame.store import MapStore
from repository.interface import Repository
from repository.models import Unit

MAX_TEXT = 120

_MAP_ACTIONS = {
    "edit": "Edited a capability",
    "add": "Added a capability",
    "move": "Moved a capability",
    "remove": "Removed a capability",
    "apply": "Applied a Refine proposal to the map",
    "undo": "Undid a Refine proposal on the map",
    "confirm": "Confirmed the capability map baseline",
    "new_version": "Opened a new version of the capability map",
    "import": "Imported a capability model",
}
_UNIT_NOUNS = {
    "process_step": "step",
    "raci_cell": "RACI cell",
    "clarification": "question",
    "requirement": "requirement",
    "evidence_unit": "page",
}
_UNIT_ACTIONS = {
    "accept": "accepted",
    "edit": "edited",
    "reject": "rejected",
    "reset": "reset",
    "comment": "commented on",
    "page_checked": "checked",
    "restore": "restored",
}
_RUNS = {
    "P-03": "Analysis",
    "P-04": "Capability map generation",
    "P-08": "Roles extraction",
    "P-09": "Target suggestions",
    "P-10": "Fit-gap run",
}
_RUN_ENDS = {
    "completed": "finished",
    "partial": "finished in part",
    "failed": "failed",
    "cancelled": "was cancelled",
}


def _short(text: str) -> str:
    return text if len(text) <= MAX_TEXT else text[: MAX_TEXT - 1].rstrip() + "…"


def _map_item(change: MapChange) -> ActivityOut:
    words = _MAP_ACTIONS.get(change.action, "Changed the capability map")
    ids = ", ".join(change.node_ids[:3])
    return ActivityOut(at=change.at, text=_short(f"{words} {ids}".strip()))


def _unit_items(unit: Unit) -> Iterable[ActivityOut]:
    noun = _UNIT_NOUNS.get(unit.kind)
    if noun is None:
        return
    for entry in unit.history:
        action = _UNIT_ACTIONS.get(entry.action)
        if action is None or (unit.kind == "evidence_unit" and entry.action != "page_checked"):
            continue
        yield ActivityOut(at=entry.at, text=_short(f"{_cap(action)} {noun} {unit.id}"))


def _cap(text: str) -> str:
    return text[:1].upper() + text[1:]


def _run_item(run: RunRecord) -> ActivityOut | None:
    ended = run.ended_at
    label = _RUNS.get(run.pipeline)
    verb = _RUN_ENDS.get(run.status)
    if ended is None or label is None or verb is None:
        return None
    return ActivityOut(at=ended, text=f"{label} {verb}")


def collect(
    repository: Repository, initiative_id: str, runs: Iterable[RunRecord] = ()
) -> list[ActivityOut]:
    """Every dated change, newest first."""
    found: list[ActivityOut] = []
    found.extend(_map_item(change) for change in MapStore(repository).read_changes(initiative_id))
    for version in DiscoverStore(repository).read_versions(initiative_id).versions:
        found.append(
            ActivityOut(
                at=version.confirmed_at,
                text=f"Approved the Process Map baseline, version {version.version}",
            )
        )
    design = DesignStore(repository)
    for confirmed in design.read_versions(initiative_id).versions:
        found.append(
            ActivityOut(
                at=confirmed.confirmed_at,
                text=f"Confirmed the fit-gap, version {confirmed.version}",
            )
        )
    profile = design.read_target(initiative_id).profile
    if profile is not None:
        found.append(ActivityOut(at=profile.chosen_at, text="Chose a target solution"))
    generated = design.read_state(initiative_id).generated
    if generated is not None:
        found.append(ActivityOut(at=generated.at, text="Made the fit-gap"))
    for kind in _UNIT_NOUNS:
        for unit in repository.list_units(initiative_id, kind):
            found.extend(_unit_items(unit))
    for run in runs:
        item = _run_item(run)
        if item is not None:
            found.append(item)
    return sorted(found, key=lambda item: (item.at, item.text), reverse=True)


__all__ = ["collect"]
