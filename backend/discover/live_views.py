"""Stored units as the views the rules of `derive.py` work on (M5 plan sections 2 and 5). Pure: no
repository, no clock, no file. The service reads the units and these functions shape them; the
editing modules (`edit_*.py`) read the same views, so what is drawn and what is checked never
disagree.

Small decisions taken here, each [P] (a proposal, not agreed):
- [P] A step a verifier rejected is shown with review `rejected`, the same as one a person
  rejected, and its `verification` says which (`review_of`).
- [P] The page check is never stored on a step (M5 plan R2). A step stored as waiting for a page
  check is read as `verified_by_human` once none of the units it cites waits any more, and a flow
  whose order unit was checked reads the same way: the check is the person's, so the word says so.
  Reset Review on the step puts the units back to waiting and the step reads as waiting again.
"""

from collections.abc import Mapping, Sequence

from pydantic import JsonValue

from discover.views import FlowView, PlacementView, ReviewState, StepView, UnitMode, UnitView
from repository.models import Unit

PENDING: str = "vision_spot_check_pending"
CHECKED: str = "verified_by_human"


def text(extra: Mapping[str, JsonValue], key: str) -> str | None:
    value = extra.get(key)
    return value if isinstance(value, str) and value else None


def strings(extra: Mapping[str, JsonValue], key: str) -> tuple[str, ...] | None:
    value = extra.get(key)
    if not isinstance(value, list):
        return None
    return tuple(item for item in value if isinstance(item, str))


def extra_of(unit: Unit) -> Mapping[str, JsonValue]:
    return unit.model_extra or {}


def placement(extra: Mapping[str, JsonValue]) -> PlacementView | None:
    raw = extra.get("placement")
    if not isinstance(raw, dict):
        return None
    l3 = raw.get("l3_id")
    version = raw.get("map_version")
    l4 = raw.get("l4_ids")
    return PlacementView(
        l3_id=l3 if isinstance(l3, str) and l3 else None,
        l4_ids=tuple(item for item in l4 if isinstance(item, str)) if isinstance(l4, list) else (),
        map_version=version if isinstance(version, str) else None,
    )


def unit_views(evidence: Sequence[Unit]) -> dict[str, UnitView]:
    views: dict[str, UnitView] = {}
    for unit in evidence:
        extra = extra_of(unit)
        mode = extra.get("mode")
        views[unit.id] = UnitView(
            id=unit.id,
            source_id=unit.source_id,
            location=unit.location,
            mode="text" if mode == "text" else "vision" if mode == "vision" else None,
            verification=unit.verification,
            placement=placement(extra),
        )
    return views


def step_mode(unit_ids: Sequence[str] | None, units: Mapping[str, UnitView]) -> UnitMode | None:
    modes = {units[uid].mode for uid in unit_ids or () if uid in units}
    modes.discard(None)
    if not modes:
        return None
    if modes == {"text"}:
        return "text"
    if modes == {"vision"}:
        return "vision"
    return "mixed"


def review_of(unit: Unit) -> ReviewState:
    """A step a verifier rejected is shown as rejected too (see the module note)."""
    return "rejected" if unit.verification == "rejected" else unit.review


def _waits_for_a_check(unit_ids: Sequence[str] | None, units: Mapping[str, UnitView]) -> bool:
    return any(
        units[uid].verification == PENDING and units[uid].mode == "vision"
        for uid in unit_ids or ()
        if uid in units
    )


def step_verification(
    unit: Unit, unit_ids: Sequence[str] | None, units: Mapping[str, UnitView]
) -> str:
    """What the step's verification reads now: a step stored as waiting for a page check is checked
    once no unit it cites waits (module note)."""
    if unit.verification == PENDING and unit_ids and not _waits_for_a_check(unit_ids, units):
        return CHECKED
    return unit.verification


def steps_view(steps: Sequence[Unit], units: Mapping[str, UnitView]) -> tuple[StepView, ...]:
    views: list[StepView] = []
    for unit in steps:
        extra = extra_of(unit)
        unit_ids = strings(extra, "unit_ids")
        control = extra.get("is_control")
        views.append(
            StepView(
                id=unit.id,
                label=unit.label,
                lane_id=text(extra, "lane_id"),
                stage_id=text(extra, "stage_id"),
                variant=text(extra, "variant"),
                basis=unit.basis,
                confidence=unit.confidence,
                provenance=unit.provenance,
                verification=step_verification(unit, unit_ids, units),
                review=review_of(unit),
                unit_ids=unit_ids,
                is_control=control if isinstance(control, bool) else None,
                source_id=unit.source_id,
                location=unit.location,
                mode=step_mode(unit_ids, units),
                added_by_person=unit.origin == "manual",
            )
        )
    return tuple(views)


def flows_view(flows: Sequence[Unit], evidence: Mapping[str, UnitView]) -> tuple[FlowView, ...]:
    views: list[FlowView] = []
    for unit in flows:
        extra = extra_of(unit)
        from_id, to_id = text(extra, "from_id"), text(extra, "to_id")
        if from_id is None or to_id is None:
            continue
        order = text(extra, "order_unit_id")
        verification: str = unit.verification
        if (
            verification == PENDING
            and order is not None
            and order in evidence
            and evidence[order].verification == CHECKED
        ):
            verification = CHECKED
        views.append(
            FlowView(
                from_id=from_id,
                to_id=to_id,
                kind="added" if text(extra, "flow_kind") == "added" else "stated",
                removed=extra.get("removed") is True,
                variant=text(extra, "variant"),
                source_id=unit.source_id,
                location=unit.location,
                basis=unit.basis,
                confidence=unit.confidence,
                provenance=unit.provenance,
                verification=verification,
            )
        )
    return tuple(views)
