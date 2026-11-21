"""The payloads of the Discover API (M5 plan sections 2, 4 and 5; spec 05 DIS-01 to DIS-19).

`DiscoverState` is everything the Discover screens need, in one read. A value that is not recorded
is None and the screen words it "Not recorded" (non-negotiable 1); the API never sends 0, an empty
string or an example in its place. A count that was computed and is zero is 0.

The state carries no switch name: the guard's two texts are sent as they are and the screen shows
them as written (M5 plan R1).
"""

from typing import Final, Literal

from pydantic import BaseModel, ConfigDict

from ai.runs import RunRecord

_STRICT = ConfigDict(extra="forbid", strict=True)
_OUT = ConfigDict(frozen=True)

#: Which Discover screen the state belongs on, so the screen never works it out from other fields.
#: collect: nothing added yet. assess: sources, or a run that ended without a process map. running:
#: an analysis is going. process_map: the findings are there (analysed, or the reference).
Screen = Literal["collect", "assess", "running", "process_map"]
StepState = Literal["done", "current", "todo"]
ReviewState = Literal["not_reviewed", "accepted", "edited", "rejected"]
FlowKind = Literal["stated", "added", "reference"]
UnitMode = Literal["text", "vision", "mixed"]
ControlVia = Literal["model", "recorded_path", "person"]

#: The four steps of the phase header, in order (M5 plan section 4).
PHASE_STEP_NAMES: Final = ("Collect Evidence", "Assess", "Validate Findings", "Approve Baseline")


class RoleBody(BaseModel):
    """Change a source's role (DIS-03). The role is checked against the list by the service."""

    model_config = _STRICT

    role: str


class CoverageView(BaseModel):
    """Pages of one source by how they will be read (DIS-04). Every page is in exactly one count."""

    model_config = _OUT

    read_as_text: int
    read_from_images: int
    cannot_be_read: int


class SourceItem(BaseModel):
    """One source. A live source has every field. A source of the reference initiative has no role
    and no counted coverage (None: "Not recorded"); `pages_recorded` is the page count as the
    reference file wrote it."""

    model_config = _OUT

    id: str
    file_name: str | None
    role: str | None
    pages: int | None
    pages_recorded: str | None
    size_bytes: int | None
    added_at: str | None
    #: True only for a file whose hash is in the committed list of synthetic files (R1).
    synthetic: bool
    coverage: CoverageView | None
    #: The reference initiative's source whose pages are shown as slides (nothing else).
    slice_of_another_source: bool = False


class Totals(BaseModel):
    """Over every source. None when no source has recorded coverage (the reference initiative)."""

    model_config = _OUT

    sources: int
    pages: int | None
    read_as_text: int | None
    read_from_images: int | None
    cannot_be_read: int | None


class UnreadSource(BaseModel):
    model_config = _OUT

    source_id: str
    pages: list[int]


class UnreadView(BaseModel):
    """Pages that cannot be read (DIS-05) and whether a person acknowledged them (DIS-06). The
    acknowledgement counts only while it covers every page that cannot be read now."""

    model_config = _OUT

    has_unreadable: bool
    pages: list[UnreadSource]
    acknowledged: bool
    acknowledged_by: str | None
    acknowledged_at: str | None


class NotSuppliedItem(BaseModel):
    """A document the sources mention and do not supply (DIS-07). For a live item the disposition
    is the model's proposal until a person edits it; the provenance wording says so."""

    model_config = _OUT

    id: str
    name: str
    disposition: str | None
    disposition_is_proposal: bool
    provenance: str
    provenance_wording: str
    source_id: str | None
    location: str | None


class BaselineView(BaseModel):
    """The Frame baseline Discover works from (R9). `status` is `confirmed` (a version record
    exists), `supplied` (a supplied map that no one confirmed: the reference) or `not_confirmed`."""

    model_config = _OUT

    status: Literal["confirmed", "supplied", "not_confirmed"]
    confirmed: bool
    version: str | None
    #: The version Frame holds now, which is later than `version` while a new one is open.
    current_version: str | None


class StaleView(BaseModel):
    """R9. `stale` is computed on read from the placements' map versions. `links_made_against` is
    the version the links were made against."""

    model_config = _OUT

    stale: bool
    links_made_against: str | None
    current_version: str | None


class LiveAiView(BaseModel):
    """The R1 guard's answer for this initiative's sources. `reason` and `notice` are exact texts
    to show as written. Neither names a switch, and neither says anything was cleared."""

    model_config = _OUT

    allowed: bool
    reason: str | None
    notice: str | None


class PhaseStepView(BaseModel):
    model_config = _OUT

    name: str
    state: StepState


class PhaseHeader(BaseModel):
    """The header of the phase (M5 plan section 4, R6). The chip reads "In Progress" until the
    Process Map baseline is approved (built in M5b), then "Process Map approved"."""

    model_config = _OUT

    chip: Literal["In Progress", "Process Map approved"]
    version: str
    approved: bool
    steps: list[PhaseStepView]


class StageOut(BaseModel):
    model_config = _OUT

    id: str
    name: str


class LaneOut(BaseModel):
    model_config = _OUT

    id: str
    name: str
    variant: str | None
    not_stated: bool


class FlagsOut(BaseModel):
    """Why a step may need review (spec 05 5.2). Each is a word on the card, never colour alone."""

    model_config = _OUT

    image_read_unchecked: bool
    inferred_low: bool
    has_open_item: bool


class PathOut(BaseModel):
    model_config = _OUT

    l3_id: str
    l4_id: str | None


class StepOut(BaseModel):
    """A process step. `lane_id` is None when the source states no lane, `stage_id` None when it
    states no stage, `variant` None when it names no variant. `unit_ids`, `is_control` and
    `capability_paths` are None when not recorded. A step a verifier rejected has review
    `rejected`, and `verification` says why."""

    model_config = _OUT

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
    unit_ids: list[str] | None
    is_control: bool | None
    source_id: str
    location: str
    mode: UnitMode | None
    added_by_person: bool
    flags: FlagsOut
    needs_review: bool
    capability_paths: list[PathOut] | None
    #: True when none of the step's units is placed on the map, None when its units are not
    #: recorded or the linking has not run.
    outside_the_map: bool | None


class FlowOut(BaseModel):
    model_config = _OUT

    from_id: str
    to_id: str
    kind: FlowKind
    removed: bool
    variant: str | None
    source_id: str
    location: str
    basis: str
    confidence: str
    provenance: str
    verification: str


class HandoverOut(BaseModel):
    """A computed handover (R3). `id` is H1 onward, restarting per variant."""

    model_config = _OUT

    id: str
    variant: str | None
    from_lane: str
    to_lane: str
    from_step: str
    to_step: str
    backward: bool


class BackwardFlowOut(BaseModel):
    model_config = _OUT

    variant: str | None
    from_step: str
    to_step: str


class ControlPointOut(BaseModel):
    model_config = _OUT

    step_id: str
    variant: str | None
    via: ControlVia
    path_names: list[str]


class OpenItemOut(BaseModel):
    """An open item computed on read, never stored (Not Read, Outside the Map)."""

    model_config = _OUT

    kind: Literal["Not Read", "Outside the Map"]
    id: str
    source_id: str | None
    page: int | None
    step_id: str | None
    reason: str


class OpenCounts(BaseModel):
    """The computed counts. None until they were computed; a computed zero is 0."""

    model_config = _OUT

    not_read: int | None
    outside_the_map: int | None
    total: int | None


class Findings(BaseModel):
    """The Process Map's read model: the same shape for an analysed initiative and for the reference
    initiative (read through the adapter; its data is never changed, REF-09)."""

    model_config = _OUT

    stages: list[StageOut]
    lanes: list[LaneOut]
    variants: list[str]
    steps: list[StepOut]
    flows: list[FlowOut]
    handovers: list[HandoverOut]
    #: Edges with an end whose lane is not stated: not handovers (R3), counted apart.
    unknown_lane_edges: int
    #: Flows whose ends are not both known steps of one variant: left out of everything else.
    unresolved_flows: int
    backward_flows: list[BackwardFlowOut]
    control_points: list[ControlPointOut]
    open_items: list[OpenItemOut]
    open_counts: OpenCounts
    needs_review: int
    map_version: str | None


class DiscoverState(BaseModel):
    """What the Discover screens need, in one read."""

    model_config = _OUT

    initiative_id: str
    name: str
    screen: Screen
    phase: PhaseHeader
    #: "reference" for the reference initiative, null otherwise. There is no Live chip (M4 decision
    #: 49), so a live initiative has no badge.
    badge: Literal["reference"] | None
    reference: bool
    sources: list[SourceItem]
    totals: Totals
    unread: UnreadView
    #: None until the analysis has found the items; then every stored Not Supplied item.
    mentioned_not_supplied: list[NotSuppliedItem] | None
    baseline: BaselineView
    stale: StaleView
    #: None for the reference initiative: nothing is sent for it.
    live_ai: LiveAiView | None
    can_start: bool
    #: The exact reason Start is disabled, or None when it may start.
    cannot_start_reason: str | None
    can_retry: bool
    #: The latest analysis run (P-03), while it runs and after it ended.
    run: RunRecord | None
    #: None until there is something to show: an analysed initiative, or the reference.
    findings: Findings | None
