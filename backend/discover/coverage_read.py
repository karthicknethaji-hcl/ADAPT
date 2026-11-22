"""Map vs Evidence (M6a; spec 05 DIS-17, DIS-31, DIS-32, DIS-39, 5.2).

Pure. The status of a capability is computed from the evidence units placed on it, never typed:

- Not Evidenced: no counted unit is placed on it or on one of its level 4 children.
- Partly Evidenced: units are placed but some wait for a page check, or every one is Inferred or Low
  confidence.
- Evidenced: at least one counted unit is placed and none of them waits for a page check.

A counted unit is from an As-Is source and was not rejected by a person or a verifier. Units from
other sources never count. Recomputed on every read.

Small decisions taken here, each [P] (a proposal, not agreed):
- [P] The groups are the map's level 2 and the rows its level 3 (the prototype lists two levels); a
  unit placed on a level 4 capability is counted on its level 3 parent and named in Details.
- [P] A node's number is its id, as the map holds it ("2.1").
- [P] A step is counted for a capability when one of its units is counted there; the steps count is
  None ("Not recorded") when the steps' units are not recorded (the reference initiative).
- [P] "Steps Outside the Map" is None until the linking has run, so a computed zero stays a real
  zero (M5 plan, R12).
"""

from collections.abc import Mapping, Sequence
from typing import Final

from discover import live_views
from discover.findings_schemas import (
    CoverageDetails,
    CoverageGroup,
    CoverageRow,
    CoverageState,
    CoverageStatus,
    CoverageUnit,
    OutsideStep,
)
from discover.views import StepView
from frame.models import CapabilityNode
from repository.models import Unit

PENDING: Final = "vision_spot_check_pending"
NOTE: Final = (
    "The status is worked out by the product from the evidence units placed on each capability. A "
    "unit from a source that is not As-Is, or that was rejected, is not counted."
)
NO_MAP_NOTE: Final = "There is no capability map for this initiative yet."
NOT_PLACED_NOTE: Final = (
    "Not recorded. The evidence units are placed on the capability map when the steps are linked "
    "to it, and that has not run for this initiative."
)


def counted_units(evidence: Sequence[Unit], as_is: frozenset[str]) -> list[Unit]:
    return [
        unit
        for unit in evidence
        if unit.source_id in as_is and unit.review != "rejected" and unit.verification != "rejected"
    ]


def _l3_of(unit: Unit, parents: Mapping[str, str | None]) -> tuple[str | None, tuple[str, ...]]:
    placement = live_views.placement(live_views.extra_of(unit))
    if placement is None:
        return None, ()
    l3 = placement.l3_id
    if l3 is None:
        for l4 in placement.l4_ids:
            if parents.get(l4):
                l3 = parents[l4]
                break
    return l3, placement.l4_ids


def status_of(units: Sequence[Unit]) -> CoverageStatus:
    if not units:
        return "Not Evidenced"
    if any(unit.verification == PENDING for unit in units):
        return "Partly Evidenced"
    if all(unit.basis == "Inferred" or unit.confidence == "Low" for unit in units):
        return "Partly Evidenced"
    return "Evidenced"


def _by_node(units: Sequence[Unit], parents: Mapping[str, str | None]) -> dict[str, list[Unit]]:
    placed: dict[str, list[Unit]] = {}
    for unit in units:
        l3, _ = _l3_of(unit, parents)
        if l3 is not None:
            placed.setdefault(l3, []).append(unit)
    return placed


def _steps_for(unit_ids: set[str], steps: Sequence[StepView] | None) -> list[StepView] | None:
    if steps is None or any(step.unit_ids is None for step in steps):
        return None
    return [
        step
        for step in steps
        if step.review != "rejected" and step.unit_ids and unit_ids.intersection(step.unit_ids)
    ]


def build_coverage(
    nodes: Sequence[CapabilityNode] | None,
    evidence: Sequence[Unit],
    as_is: frozenset[str],
    steps: Sequence[StepView] | None,
    *,
    linked: bool,
    computed: bool,
    reference: bool,
) -> CoverageState:
    """`computed` is whether the evidence units have been placed on the map (the reference
    initiative's always are; a live initiative's are once the linking has run). When they have not,
    a capability has no status and no count: "Not recorded", never "Not Evidenced" or 0."""
    if nodes is None:
        return CoverageState(
            has_map=False,
            computed=False,
            reference=reference,
            groups=[],
            outside=None,
            note=NO_MAP_NOTE,
        )
    parents: dict[str, str | None] = {node.id: node.parent_id for node in nodes}
    placed = _by_node(counted_units(evidence, as_is), parents)
    groups: list[CoverageGroup] = []
    for group in (node for node in nodes if node.level == 2):
        rows: list[CoverageRow] = []
        for node in (n for n in nodes if n.level == 3 and n.parent_id == group.id):
            units = placed.get(node.id, [])
            found = _steps_for({unit.id for unit in units}, steps) if linked else None
            rows.append(
                CoverageRow(
                    id=node.id,
                    number=node.id,
                    name=node.name,
                    level=3,
                    units=len(units) if computed else None,
                    steps=None if found is None else len(found),
                    status=status_of(units) if computed else None,
                    group_id=group.id,
                )
            )
        groups.append(
            CoverageGroup(
                id=group.id,
                number=group.id,
                name=group.name,
                evidenced=sum(1 for row in rows if row.status == "Evidenced") if computed else None,
                total=len(rows),
                rows=rows,
            )
        )
    outside: list[OutsideStep] | None = None
    if linked and steps is not None and not any(step.unit_ids is None for step in steps):
        # Outside the map means none of the step's units is placed (M5 plan), whatever its source.
        every_placed = {unit.id for unit in evidence if _l3_of(unit, parents)[0] is not None}
        outside = [
            OutsideStep(id=step.id, label=step.label)
            for step in steps
            if step.review != "rejected"
            and step.unit_ids is not None
            and not every_placed.intersection(step.unit_ids)
        ]
    return CoverageState(
        has_map=True,
        computed=computed,
        reference=reference,
        groups=groups,
        outside=outside,
        note=NOTE if computed else NOT_PLACED_NOTE,
    )


def _path(node: CapabilityNode, by_id: Mapping[str, CapabilityNode]) -> str:
    parts: list[str] = []
    current: CapabilityNode | None = node
    while current is not None and current.level >= 2:
        parts.append(f"{current.id} {current.name}")
        current = by_id.get(current.parent_id) if current.parent_id else None
    return " / ".join(reversed(parts))


def coverage_details(
    nodes: Sequence[CapabilityNode],
    evidence: Sequence[Unit],
    as_is: frozenset[str],
    steps: Sequence[StepView] | None,
    node_id: str,
    *,
    linked: bool,
    computed: bool,
) -> CoverageDetails | None:
    by_id = {node.id: node for node in nodes}
    node = by_id.get(node_id)
    if node is None or node.level != 3:
        return None
    parents = {item.id: item.parent_id for item in nodes}
    if not computed:
        return CoverageDetails(
            id=node.id,
            path=_path(node, by_id),
            status=None,
            text=NOT_PLACED_NOTE,
            units=[],
            placed_on_l4=[],
            steps=None,
        )
    units = _by_node(counted_units(evidence, as_is), parents).get(node_id, [])
    status = status_of(units)
    l4: list[str] = []
    for unit in units:
        for child in _l3_of(unit, parents)[1]:
            label = f"{child} {by_id[child].name}" if child in by_id else child
            if label not in l4:
                l4.append(label)
    found = _steps_for({unit.id for unit in units}, steps) if linked else None
    text = {
        "Evidenced": "Evidence units from your documents support this capability.",
        "Partly Evidenced": (
            "Evidence units exist, but some wait for a page check or none is firmly stated."
        ),
        "Not Evidenced": "No evidence unit from an As-Is source is placed on this capability.",
    }[status]
    return CoverageDetails(
        id=node.id,
        path=_path(node, by_id),
        status=status,
        text=text,
        units=[
            CoverageUnit(
                id=unit.id,
                source_id=unit.source_id,
                location=unit.location,
                quote=unit.excerpt,
                mode=live_views.text(live_views.extra_of(unit), "mode"),
                awaiting_check=unit.verification == PENDING,
            )
            for unit in sorted(units, key=lambda item: item.id)
        ],
        placed_on_l4=l4,
        steps=None
        if found is None
        else [OutsideStep(id=step.id, label=step.label) for step in found],
    )
