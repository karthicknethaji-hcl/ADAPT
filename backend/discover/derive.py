"""Pure rules over the views of Discover (M5 plan sections 2 and 5): handovers (R3), control points
(R11), capability paths (plan 2.5), review flags (spec 05 section 5.2), staleness (R9) and the
open items that are computed on read. No repository, no clock, no file: the same views give the
same answer, in a stable order.

Nothing here asks the model. A rule is never adjusted to fit recorded data: a difference is reported
as it is (M5 plan R3).
"""

from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Final

from discover.views import (
    BackwardFlow,
    CapabilityPath,
    ComputedItem,
    ComputedOpenItems,
    ControlPointView,
    FlowView,
    HandoverView,
    LaneView,
    StageView,
    StepView,
    UnitView,
)

#: A reviewer has dealt with a step in these states, so it no longer needs review.
REVIEWED_STATES: Final = frozenset({"accepted", "edited"})
LOW: Final = "Low"
INFERRED: Final = "Inferred"
VERIFIED_BY_HUMAN: Final = "verified_by_human"
NOT_READ: Final = "Not Read"
OUTSIDE_THE_MAP: Final = "Outside the Map"
REASON_UNREADABLE: Final = "The page could not be read."
REASON_FAILED: Final = "Extraction failed after retries."
REASON_TOO_LONG: Final = "The page is longer than one request can carry."
REASON_NO_PLACEMENT: Final = "None of the step's evidence units is placed on a capability."


#: The parameters of rule R3, written to the golden report so a change to the rule is visible and
#: is never made to fit recorded data (M5 plan R3). A change here is a recorded decision.
HANDOVER_RULE: Final = {
    "edge": "a flow from step A to its successor B",
    "both_ends_not_rejected": True,
    "both_ends_have_a_named_lane": True,
    "lanes_must_differ": True,
    "flow_kinds_counted": ("stated", "added", "reference"),
    "removed_flows_counted": False,
    "repeated_edge_counts_once": True,
    "order": "from-step (stage, lane, stack position), then to-step",
    "numbered": "H1 onward, restarting per variant",
    "backward_edges_counted": True,
}


# --- R3: handovers --------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class HandoverResult:
    """`handovers` are the computed ones, numbered per variant. `unknown_lane_count` counts the
    edges (between steps that are not rejected, not removed) with an end that has no named lane:
    they are not handovers. `backward_flows` lists every edge that runs to an earlier stage,
    whether or not it is also a handover. `unresolved_flow_count` counts edges whose ends are not
    both known steps of one variant: they are left out of everything else."""

    handovers: tuple[HandoverView, ...]
    unknown_lane_count: int
    backward_flows: tuple[BackwardFlow, ...]
    unresolved_flow_count: int


def _index_of(order: Iterable[str]) -> dict[str, int]:
    return {item: position for position, item in enumerate(order)}


def compute_handovers(
    steps: Sequence[StepView],
    flows: Sequence[FlowView],
    stages: Sequence[StageView],
    lanes: Sequence[LaneView],
) -> HandoverResult:
    """Rule R3. A handover is a flow edge from step A to its successor B where both are not
    rejected, both have a named lane and the lanes differ. Stated, added and reference flows count;
    a removed flow does not. Order: by the from-step (stage position, lane position, stack position
    = its place in `steps` within its lane and stage), then by the to-step. H1 onward, restarting
    per variant, variants in the order they first appear in `steps`. A step with no stage sorts
    after the stages, and a lane not in `lanes` after the lanes. A repeated edge counts once."""
    stage_position = _index_of(stage.id for stage in stages)
    lane_position = {(lane.variant, lane.id): index for index, lane in enumerate(lanes)}
    by_id: dict[str, tuple[int, StepView]] = {}
    for place, step in enumerate(steps):
        by_id.setdefault(step.id, (place, step))

    def key(place: int, step: StepView) -> tuple[int, int, int]:
        stage_index = (
            stage_position.get(step.stage_id, len(stages)) if step.stage_id else len(stages)
        )
        # A lane with no variant is shared by every variant (the live pipeline names no variant on
        # a lane), so a step of a variant falls back to the lane's place in the shared list.
        lane_index = (
            lane_position.get(
                (step.variant, step.lane_id),
                lane_position.get((None, step.lane_id), len(lanes)),
            )
            if step.lane_id is not None
            else len(lanes)
        )
        return stage_index, lane_index, place

    unknown = 0
    unresolved = 0
    seen: set[tuple[str, str]] = set()
    found: list[tuple[tuple[int, int, int], tuple[int, int, int], StepView, StepView]] = []
    backward: list[tuple[tuple[int, int, int], tuple[int, int, int], BackwardFlow]] = []
    for flow in flows:
        if flow.removed or (flow.from_id, flow.to_id) in seen:
            continue
        seen.add((flow.from_id, flow.to_id))
        start, end = by_id.get(flow.from_id), by_id.get(flow.to_id)
        if start is None or end is None or start[1].variant != end[1].variant:
            unresolved += 1
            continue
        a, b = start[1], end[1]
        if a.review == "rejected" or b.review == "rejected":
            continue
        a_key, b_key = key(start[0], a), key(end[0], b)
        # Both stages must be stated to say an edge runs backward.
        if a.stage_id and b.stage_id and b_key[0] < a_key[0]:
            backward.append((a_key, b_key, BackwardFlow(a.variant, a.id, b.id)))
        if a.lane_id is None or b.lane_id is None:
            unknown += 1
            continue
        if a.lane_id != b.lane_id:
            found.append((a_key, b_key, a, b))

    found.sort(key=lambda item: (item[0], item[1]))
    variants: list[str | None] = []
    for step in steps:
        if step.variant not in variants:
            variants.append(step.variant)
    handovers: list[HandoverView] = []
    for variant in variants:
        number = 0
        for a_key, b_key, a, b in found:
            if a.variant != variant:
                continue
            number += 1
            assert a.lane_id is not None and b.lane_id is not None  # a named lane, checked above
            handovers.append(
                HandoverView(
                    id=f"H{number}",
                    variant=variant,
                    from_lane=a.lane_id,
                    to_lane=b.lane_id,
                    from_step=a.id,
                    to_step=b.id,
                    backward=bool(a.stage_id and b.stage_id and b_key[0] < a_key[0]),
                )
            )
    backward.sort(key=lambda item: (item[0], item[1]))
    return HandoverResult(
        handovers=tuple(handovers),
        unknown_lane_count=unknown,
        backward_flows=tuple(item[2] for item in backward),
        unresolved_flow_count=unresolved,
    )


# --- R11: control points --------------------------------------------------------------------------


def control_points(
    steps: Sequence[StepView],
    recorded_control_path_step_ids: Mapping[str, Sequence[str]] | None = None,
    overrides: Mapping[str, bool] | None = None,
) -> tuple[ControlPointView, ...]:
    """The control points, in the order of `steps`. A rejected step is never one. A person's No
    removes a step that would be one; a person's Yes adds it. Otherwise a step is one if the model
    proposed it (`is_control` true, the live case) or a recorded control path lists it (the
    reference case; `recorded_control_path_step_ids` maps a path name to its step ids, and the
    names are kept). A step whose control flag is not recorded (None) and that no path lists is
    never listed."""
    paths_of: dict[str, list[str]] = {}
    for name, step_ids in (recorded_control_path_step_ids or {}).items():
        for step_id in step_ids:
            paths_of.setdefault(step_id, []).append(name)
    chosen = overrides or {}
    points: list[ControlPointView] = []
    for step in steps:
        if step.review == "rejected" or chosen.get(step.id) is False:
            continue
        names = tuple(paths_of.get(step.id, ()))
        if chosen.get(step.id) is True:
            points.append(ControlPointView(step.id, step.variant, "person", names))
        elif step.is_control is True:
            points.append(ControlPointView(step.id, step.variant, "model", names))
        elif names:
            points.append(ControlPointView(step.id, step.variant, "recorded_path", names))
    return tuple(points)


# --- capability paths (plan 2.5, the p06 row) -----------------------------------------------------


def _placed_l3(unit: UnitView | None) -> bool:
    return unit is not None and unit.placement is not None and unit.placement.l3_id is not None


def step_capability_paths(
    step_unit_ids: Sequence[str] | None, units: Mapping[str, UnitView]
) -> tuple[CapabilityPath, ...]:
    """Every DISTINCT placement path of the step's units, in the order first met. A unit placed on
    an L3 with no L4 gives (L3, None); one with several L4s gives one path each. A unit that is not
    placed on an L3 gives none. A unit id not in `units` is skipped. None (units not recorded)
    gives no paths."""
    paths: list[CapabilityPath] = []
    for unit_id in step_unit_ids or ():
        unit = units.get(unit_id)
        if not _placed_l3(unit) or unit is None or unit.placement is None:
            continue
        l3 = unit.placement.l3_id
        assert l3 is not None
        options = [CapabilityPath(l3, l4) for l4 in unit.placement.l4_ids] or [
            CapabilityPath(l3, None)
        ]
        for path in options:
            if path not in paths:
                paths.append(path)
    return tuple(paths)


def is_outside_the_map(
    step_unit_ids: Sequence[str] | None, units: Mapping[str, UnitView]
) -> bool | None:
    """True only when none of the step's units is placed on an L3 (a step with no units has none
    placed, so it is outside the map [P]). None when the step's units are not recorded: nothing can
    be said. A unit id not in `units` is not placed."""
    if step_unit_ids is None:
        return None
    return not any(_placed_l3(units.get(unit_id)) for unit_id in step_unit_ids)


# --- spec 05 section 5.2: review flags ------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ReviewFlags:
    image_read_unchecked: bool
    inferred_low: bool
    has_open_item: bool

    @property
    def flagged(self) -> bool:
        return self.image_read_unchecked or self.inferred_low or self.has_open_item


NO_FLAGS: Final = ReviewFlags(False, False, False)


def review_flags(
    step: StepView, unit_views: Mapping[str, UnitView], open_item_ids_for_step: Collection[str]
) -> ReviewFlags:
    """A step is flagged if it is image-read and unchecked (a cited unit is read from an image and
    not verified by a human), OR inferred with Low confidence, OR has an open item (an Outside the
    Map item counts). A rejected step is never flagged. The prototype flags any Low confidence;
    spec 05 section 5.2 says inferred with low confidence, and the spec wins."""
    if step.review == "rejected":
        return NO_FLAGS
    cited = [unit_views[unit_id] for unit_id in step.unit_ids or () if unit_id in unit_views]
    return ReviewFlags(
        image_read_unchecked=any(
            unit.mode == "vision" and unit.verification != VERIFIED_BY_HUMAN for unit in cited
        ),
        inferred_low=step.basis == INFERRED and step.confidence == LOW,
        has_open_item=len(open_item_ids_for_step) > 0,
    )


def needs_review(
    step: StepView, unit_views: Mapping[str, UnitView], open_item_ids_for_step: Collection[str]
) -> bool:
    """Flagged, and not already reviewed (accepted or edited)."""
    return (
        step.review not in REVIEWED_STATES
        and review_flags(step, unit_views, open_item_ids_for_step).flagged
    )


# --- R9: stale links ------------------------------------------------------------------------------


def is_stale(placement_map_versions: Iterable[str | None], current_map_version: str | None) -> bool:
    """True if a placement was made against another map version than the current one. No stored
    version, no placement and no current version are never stale and never an error."""
    if current_map_version is None:
        return False
    return any(
        version is not None and version != current_map_version for version in placement_map_versions
    )


# --- items computed on read -----------------------------------------------------------------------


def computed_open_items(
    unreadable_pages: Mapping[str, Sequence[int]] | None,
    failed_pages: Mapping[str, Sequence[int]] | None,
    steps: Sequence[StepView] | None,
    units: Mapping[str, UnitView] | None,
    *,
    too_long_pages: Mapping[str, Sequence[int]] | None = None,
) -> ComputedOpenItems:
    """Not Read (a page listed unreadable, or failed after retries) and Outside the Map (a step
    that is not rejected and none of whose units is placed). Derived on read, never stored. An
    input that was never computed is None, and then its count is None; a computed empty input gives
    a real zero. A step whose units are not recorded is not counted. Order: Not Read by source and
    page, then Outside the Map in step order."""
    items: list[ComputedItem] = []
    not_read: int | None = None
    if unreadable_pages is not None or failed_pages is not None:
        reasons: dict[tuple[str, int], str] = {}
        for source_id, pages in (too_long_pages or {}).items():
            for page in pages:
                reasons[(source_id, page)] = REASON_TOO_LONG
        for source_id, pages in (failed_pages or {}).items():
            for page in pages:
                reasons[(source_id, page)] = REASON_FAILED
        for source_id, pages in (unreadable_pages or {}).items():
            for page in pages:
                reasons[(source_id, page)] = REASON_UNREADABLE
        for source_id, page in sorted(reasons):
            items.append(
                ComputedItem(
                    NOT_READ,
                    f"NR-{source_id}-{page:03d}",
                    source_id,
                    page,
                    None,
                    reasons[(source_id, page)],
                )
            )
        not_read = len(reasons)

    outside: int | None = None
    if steps is not None and units is not None:
        outside = 0
        for step in steps:
            if step.review == "rejected" or is_outside_the_map(step.unit_ids, units) is not True:
                continue
            outside += 1
            items.append(
                ComputedItem(
                    OUTSIDE_THE_MAP, f"OM-{step.id}", None, None, step.id, REASON_NO_PLACEMENT
                )
            )
    parts = [count for count in (not_read, outside) if count is not None]
    return ComputedOpenItems(
        items=tuple(items),
        not_read=not_read,
        outside_the_map=outside,
        total=sum(parts) if parts else None,
    )
