"""The read model of Discover (M5 plan sections 2 and 5): small frozen views that the pure rules in
`derive.py` work on. A view holds no repository, no clock and no file. It is built from stored units
and records by an adapter (`reference_adapter.py` for the reference initiative) and is never stored.

A value that is not recorded is None here, and the screen words it "Not recorded" (non-negotiable
1). None is never turned into 0, an empty list or an example.
"""

from dataclasses import dataclass
from typing import Final, Literal

ReviewState = Literal["not_reviewed", "accepted", "edited", "rejected"]
#: stated: read from a source. added: added by a person. reference: derived at read time from a
#: reference step's recorded successors (M5 plan R8).
FlowKind = Literal["stated", "added", "reference"]
#: The mode of the evidence units behind a step. "mixed" means some are read from images.
UnitMode = Literal["text", "vision", "mixed"]

NOT_RECORDED: Final = "Not recorded"


@dataclass(frozen=True, slots=True)
class StageView:
    id: str
    name: str


@dataclass(frozen=True, slots=True)
class LaneView:
    """A lane. Ids can repeat across variants, so `variant` is part of its identity. `not_stated`
    marks the lane for roles the source does not name (the "Role not stated" lane): it is drawn,
    but a step in it has no named lane for the handover rule."""

    id: str
    name: str
    variant: str | None
    not_stated: bool = False


@dataclass(frozen=True, slots=True)
class StepView:
    """A process step. `lane_id` is None when the step has no NAMED lane (the source does not state
    one); `stage_id` is None when no stage is stated; `variant` is None when no variant is named.
    `is_control` is None when the control flag is not recorded. `unit_ids` is None when the step's
    evidence units are not recorded."""

    id: str
    label: str
    lane_id: str | None
    stage_id: str | None
    variant: str | None
    basis: str
    confidence: str
    provenance: str
    verification: str
    review: ReviewState
    unit_ids: tuple[str, ...] | None
    is_control: bool | None
    source_id: str
    location: str
    mode: UnitMode | None
    added_by_person: bool = False


@dataclass(frozen=True, slots=True)
class FlowView:
    """An edge from one step to its successor. Basis, confidence, provenance and verification are as
    stored; a derived reference flow carries "Not recorded" for the first three and "proposed" for
    the last (M5 plan R8)."""

    from_id: str
    to_id: str
    kind: FlowKind
    removed: bool = False
    variant: str | None = None
    source_id: str = ""
    location: str = ""
    basis: str = NOT_RECORDED
    confidence: str = NOT_RECORDED
    provenance: str = NOT_RECORDED
    verification: str = "proposed"


@dataclass(frozen=True, slots=True)
class PlacementView:
    """Where an evidence unit sits on the capability map, and the map version it was placed
    against (R9). `l3_id` is None when it is not placed on an L3."""

    l3_id: str | None
    l4_ids: tuple[str, ...]
    map_version: str | None


@dataclass(frozen=True, slots=True)
class UnitView:
    id: str
    source_id: str
    location: str
    mode: Literal["text", "vision"] | None
    verification: str
    placement: PlacementView | None


@dataclass(frozen=True, slots=True)
class CapabilityPath:
    """One placement path of a step: an L3 and, if the unit is placed lower, an L4."""

    l3_id: str
    l4_id: str | None


@dataclass(frozen=True, slots=True)
class HandoverView:
    """A computed handover (R3). `id` is H1, H2 and so on, restarting per variant."""

    id: str
    variant: str | None
    from_lane: str
    to_lane: str
    from_step: str
    to_step: str
    backward: bool


@dataclass(frozen=True, slots=True)
class BackwardFlow:
    """A flow whose target stage is earlier than its source stage. Counted, listed, and not drawn
    in the first version (R13)."""

    variant: str | None
    from_step: str
    to_step: str


@dataclass(frozen=True, slots=True)
class ControlPointView:
    """A control point and why it is one. `via` is "model" (the model proposed it), "recorded_path"
    (a recorded control path lists it; `path_names` names them) or "person" (set to Yes by a
    person)."""

    step_id: str
    variant: str | None
    via: Literal["model", "recorded_path", "person"]
    path_names: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ComputedItem:
    """An open item computed on read, never stored (M5 plan section 5)."""

    kind: Literal["Not Read", "Outside the Map"]
    id: str
    source_id: str | None
    page: int | None
    step_id: str | None
    reason: str


@dataclass(frozen=True, slots=True)
class ComputedOpenItems:
    """The computed open items. `not_read` and `outside_the_map` are None when that input was never
    computed (no inventory, no analysis), so a computed zero stays a real zero. `total` is the sum
    of the parts that were computed, or None if neither was."""

    items: tuple[ComputedItem, ...]
    not_read: int | None
    outside_the_map: int | None
    total: int | None


# --- the reference initiative, as the adapter reads it -------------------------------------------


@dataclass(frozen=True, slots=True)
class RecordedHandover:
    """A handover as the reference file records it. `from_role` and `to_role` are the recorded
    words: sometimes a lane id and sometimes free text, so they are not read as lanes. `at` is
    the recorded text; `edge` is the (from step, to step) pair when `at` reads "A > B" with both
    ends known steps of the variant; `step_ids` are the known step ids `at` names; `control_paths`
    are the control path ids it names."""

    id: str
    variant: str
    from_role: str
    to_role: str
    at: str
    edge: tuple[str, str] | None
    step_ids: tuple[str, ...]
    control_paths: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class RecordedControlPath:
    """A control path as the reference file records it. The file lists its steps as lines of text
    with a source and a slide, NOT as step ids, so `step_texts` is all there is to link on."""

    id: str
    variant: str
    name: str
    ordered: bool
    step_texts: tuple[str, ...]
    line_count: int


@dataclass(frozen=True, slots=True)
class RecordedCoverageRow:
    """One row of the recorded page coverage of a source (the 1A deck): the slide number as the
    file states it, and the two free-text columns."""

    page_no: int | None
    slide_id: str
    description: str
    destination: str


@dataclass(frozen=True, slots=True)
class SourceView:
    """A source as the reference file records it. `coverage` is None where no coverage is
    recorded ("Not recorded"); an empty tuple would mean "recorded, no rows" and is never used."""

    id: str
    recorded_file: str | None
    recorded_pages: str | None
    coverage: tuple[RecordedCoverageRow, ...] | None
    slice_of_another_source: bool


@dataclass(frozen=True, slots=True)
class DiscoverView:
    """What Discover shows for one initiative: the same shape for live and reference data."""

    stages: tuple[StageView, ...]
    lanes: tuple[LaneView, ...]
    steps: tuple[StepView, ...]
    flows: tuple[FlowView, ...]
    units: tuple[UnitView, ...]
    sources: tuple[SourceView, ...]
    recorded_handovers: tuple[RecordedHandover, ...]
    recorded_control_paths: tuple[RecordedControlPath, ...]
    map_version: str | None
