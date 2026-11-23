"""The payloads of the Discover API (M5 plan sections 2, 4 and 5; spec 05 DIS-01 to DIS-19).

`DiscoverState` is everything the Discover screens need, in one read. A value that is not recorded
is None and the screen words it "Not recorded" (non-negotiable 1); the API never sends 0, an empty
string or an example in its place. A count that was computed and is zero is 0.

The state carries no switch name: the guard's two texts are sent as they are and the screen shows
them as written (M5 plan R1).
"""

from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, JsonValue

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


class ItemEditOut(BaseModel):
    """A person's change to a Not Supplied item's disposition, kept with its reason (FND-11)."""

    model_config = _OUT

    at: str
    actor: str
    from_disposition: str | None
    to_disposition: str
    reason: str | None


class NotSuppliedItem(BaseModel):
    """A document the sources mention and do not supply (DIS-07). For a live item the disposition
    is the model's proposal until a person edits it; the provenance text says so.

    `proposed_by_model` is true for an item the analysis found and false for a recorded reference
    item. `disposition` is as recorded for a reference item, even when it is neither Needed nor
    Decide. `original` is the disposition before a person's first change, None when unchanged.
    `provenance_text` is the wording of where the item comes from: "Proposed by the model",
    "Proposed by the model, changed by you" (spec 05 has no wording for either: a spec gap), the
    recorded provenance of a reference item, or "Edited by you" once a person changed it."""

    model_config = _OUT

    id: str
    name: str
    disposition: str | None
    disposition_is_proposal: bool
    provenance: str
    provenance_wording: str
    source_id: str | None
    location: str | None
    proposed_by_model: bool
    changed_by_you: bool
    original: str | None
    provenance_text: str
    history: list[ItemEditOut]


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
    Process Map baseline is approved, then "Process Map approved, Version 0.1"; a later version that
    is open reads "Version 0.2, Draft". `version` is the version being shown. Approving does not
    close Discover: the rail and Home keep their own state until M6."""

    model_config = _OUT

    chip: str
    version: str
    approved: bool
    steps: list[PhaseStepView]


class ApprovalVersionOut(BaseModel):
    """One approved version, from its version record."""

    model_config = _OUT

    version: str
    date: str
    confirmed_by: str
    mode: Literal["reference", "live"]
    map_version: str


class ApprovalView(BaseModel):
    """The approval of the Process Map baseline (R6, DIS-37). `version` is the version shown: the
    one approved, or the draft that is open, or 0.1 before the first approval. `date` is the date
    of the approval of that version, None until it is approved. `frozen` and `not_built` list what
    the baseline freezes and what is not built in this version (shown as `not_built_text`); they
    are what a version freezes, so they read the same before and after. `footer` is the line the
    footer shows once there is an approval, else None."""

    model_config = _OUT

    version: str
    date: str | None
    frozen: list[str]
    not_built: list[str]
    not_built_text: str
    approved: bool
    draft: bool
    footer: str | None
    versions: list[ApprovalVersionOut]


class ApprovalBlockers(BaseModel):
    """Why the baseline cannot be approved now. `unchecked_image_steps` is the number of image-read
    steps no person has checked; `other` is the first other reason, else None. `footer` is the line
    to show for the one that applies, else None."""

    model_config = _OUT

    unchecked_image_steps: int
    other: str | None
    footer: str | None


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
    #: What the card needs (M5b). `rejected` is true for a step a person or a verifier rejected.
    rejected: bool
    #: True once a person edited the step (review `edited`).
    edited: bool
    #: The H number of the first handover from this step (restarting per variant), else None.
    handover: str | None
    #: The ids of the open items on this step (computed, never stored).
    open_item_ids: list[str]
    #: The words of the flags (spec 05 5.2), in a stable order. A flag is a word, not a colour.
    flag_words: list[str]
    #: The page number the step's source location names, else None.
    page: int | None
    #: The card's source line: "S1, page 6"; "Added by you, not in source" for an added step; a
    #: control step starts "Control. ". "Not recorded" when the source is not recorded.
    source_line: str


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
    live: bool = False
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
    #: The approval of the Process Map baseline (R6). Nothing here closes Discover.
    approval: ApprovalView
    approval_blockers: ApprovalBlockers
    #: True when "Approve Process Map Baseline" may be pressed now.
    can_approve: bool


class ExtractState(BaseModel):
    """Whether roles, rules and RACI can be extracted now, and the latest extraction run (M6b)."""

    model_config = _OUT

    reference: bool
    can_extract: bool
    #: The exact reason Extract is not offered, or None when it is.
    cannot_extract_reason: str | None
    can_retry: bool
    #: True when all three stages finished.
    extracted: bool
    #: Which stages finished: "roles", "rules", "raci".
    completed: list[str]
    #: The latest extraction run (P-08), while it runs and after it ended.
    run: RunRecord | None


# --- the edit side of the Process Map (M5b; spec 05 DIS-13 to DIS-18) -----------------------------

StepReviewAction = Literal["accept", "reject", "restore", "reset"]
NOT_NAMED: Final = "Not named in source"


class StepReviewBody(BaseModel):
    """Accept, Reject, Restore or Reset a step. `note` is kept for a Reject only."""

    model_config = _STRICT

    action: StepReviewAction
    note: str | None = None


class StepEditBody(BaseModel):
    """Edit a step (DIS-16). A field left out is not changed; `lane` and `stage` set to null (or
    "Not stated in source") say the source does not state it. The reason is required."""

    model_config = _STRICT

    label: str | None = None
    lane: str | None = None
    stage: str | None = None
    control_point: bool | None = None
    reason: str


class CommentBody(BaseModel):
    model_config = _STRICT

    text: str


class AddStepBody(BaseModel):
    """Add a step the documents do not show (DIS-13). `lane` and `stage` are ids from the data's
    lists; `variant` is needed only to place a step in the reference initiative when no step it is
    connected to says which."""

    model_config = _STRICT

    label: str
    lane: str | None = None
    stage: str | None = None
    comes_after: str | None = None
    flows_into: str | None = None
    reason: str
    variant: str | None = None


class FlowBody(BaseModel):
    model_config = _STRICT

    from_step: str
    to_step: str


class RemoveFlowBody(BaseModel):
    model_config = _STRICT

    from_step: str
    to_step: str
    reason: str | None = None


class DispositionBody(BaseModel):
    """Change a Not Supplied item's disposition (DIS-07). The reason is required."""

    model_config = _STRICT

    disposition: Literal["Needed", "Decide"]
    reason: str


class PageCheckBody(BaseModel):
    model_config = _STRICT

    confirm: bool


class PageCheckResult(BaseModel):
    """What "Mark This Page as Checked" counts, and whether it was applied. With confirm false only
    the counts are returned and nothing changes."""

    model_config = _OUT

    #: Image-read units on the page that wait for a check: the ones a confirm marks.
    units_affected: int
    #: Units on the page a verifier rejected: they stay rejected.
    units_rejected_on_page: int
    applied: bool


class HistoryOut(BaseModel):
    model_config = _OUT

    at: str
    actor: str
    action: str
    note: str | None
    review_before: str
    review_after: str
    before: dict[str, JsonValue] | None
    after: dict[str, JsonValue] | None


class CommentOut(BaseModel):
    model_config = _OUT

    at: str
    actor: str
    text: str


class EvidenceOut(BaseModel):
    """One piece of evidence behind a step. For a vision page `quote` is the transcription the quote
    was found in, never proof about the image (A1). A reference step has no cited unit: `unit_id` is
    None and the quote is the step's own recorded text."""

    model_config = _OUT

    unit_id: str | None
    source_id: str
    source_file: str | None
    page: int | None
    quote: str
    line_index: int | None
    #: A2: the text "relation read from a drawn arrow" is the screen's to show.
    relation_from_arrow: bool
    mode: Literal["text", "vision"] | None
    verification: str


class FlowChipOut(BaseModel):
    """A step on the other end of a flow, as a chip. `backward` is true when the flow runs to an
    earlier stage (R13: listed here, not drawn at first)."""

    model_config = _OUT

    step_id: str
    label: str
    kind: FlowKind
    added_by_you: bool
    backward: bool
    #: True when the order was read from reading order and no unit states it (basis Inferred).
    inferred: bool = False


class ControlPointDetail(BaseModel):
    """`value` is None when the control flag is not recorded. `set_by_person` is true when the value
    is a person's Yes or No (R11); `reason` is the reason they gave."""

    model_config = _OUT

    value: bool | None
    set_by_person: bool
    reason: str | None
    #: The names of the recorded control paths that list this step (the reference initiative).
    path_names: list[str]


class CheckOut(BaseModel):
    """One check, built from what really ran. `ok` false is a warning or a failure; `text` says
    which."""

    model_config = _OUT

    ok: bool
    text: str


class PageCheckState(BaseModel):
    """An image-read page behind a step: how many units on it still wait for a check, and whether a
    person has checked it."""

    model_config = _OUT

    source_id: str
    page: int
    units_to_check: int
    checked: bool


class StepDetails(BaseModel):
    """Everything the Details panel shows for one step (spec 05 DIS-15 to DIS-18). A value that is
    not recorded is None, or the words "Not recorded", and never 0 or an example."""

    model_config = _OUT

    id: str
    label: str
    lane: str
    lane_id: str | None
    stage: str
    stage_id: str | None
    #: "Not named in source" when the source names no variant.
    variant: str
    #: Stated, Inferred, "Added by You" or "Not recorded".
    basis: str
    confidence: str
    #: None, or "rule" when the confidence is derived by a rule and not stated by the model.
    confidence_source: Literal["rule"] | None
    #: The wording of spec 05 5.2 for where the step comes from.
    provenance_text: str
    verification: str
    review: ReviewState
    #: Not Reviewed, Accepted, Edited, Rejected, or No Issues Found.
    review_label: str
    #: True when a verifier rejected the step: it can be neither accepted, edited nor restored.
    rejected_by_check: bool
    can_accept: bool
    can_edit: bool
    can_reject: bool
    can_restore: bool
    can_reset: bool
    flags: list[str]
    original_label: str | None
    edit_reason: str | None
    added_by_person: bool
    added_reason: str | None
    control_point: ControlPointDetail
    evidence: list[EvidenceOut]
    flow_from: list[FlowChipOut]
    flow_to: list[FlowChipOut]
    #: Every distinct path of the step's units, as "2 Approve / 2.1 Issue / 2.1.3 Sign".
    capability_paths: list[str]
    outside_the_map: bool | None
    #: M6 builds Roles and RACI: None is "Not recorded".
    roles: None
    checks: list[CheckOut]
    #: False when no check was recorded for this step (a reference step, an added step).
    checks_recorded: bool
    comments: list[CommentOut]
    history: list[HistoryOut]
    page_checks: list[PageCheckState]
