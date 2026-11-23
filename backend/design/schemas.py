"""What the Design API sends and receives (spec 06). Counts are computed by code from what is stored
and never typed; a blank is None and the screen writes "Not recorded" (non-negotiable 1)."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from ai.runs.models import RunRecord
from design.models import DesignVersionRecord, Generated, StageTiming

_OUT = ConfigDict(frozen=True, extra="forbid")
_BODY = ConfigDict(extra="forbid", str_strip_whitespace=True)

MAX_TEXT = 5000


class ProfileOut(BaseModel):
    model_config = _OUT

    vendor: str
    product: str
    edition: str | None
    version: str | None
    deployment: str
    stands: str | None
    chosen_from: str
    category: str | None
    label: str


class DocumentOut(BaseModel):
    model_config = _OUT

    id: str
    file: str | None
    role: str
    #: A number for an uploaded file; the reference records the pages as text. None: Not recorded.
    pages: str | None
    origin: Literal["design", "discover", "reference"]
    #: Units made from it (the reading ran), or None when the reading has not run for it.
    units: int | None


class ReadingOut(BaseModel):
    model_config = _OUT

    sentence: str | None
    #: "T1: pages 3, 4" for pages that could not be read; empty when every page was read.
    not_read: list[str]
    units: int


class UnitRefOut(BaseModel):
    model_config = _OUT

    unit_id: str
    source_id: str
    location: str
    quote: str


class LineOut(BaseModel):
    """A requirement and its fit-gap line, as the two tabs show them."""

    model_config = _OUT

    req_id: str
    fg_id: str
    description: str
    #: The rule's exact words (DSV-21); None is "Not recorded".
    today: str | None
    #: Neutral words from p10.draft_requirements; None is "Not recorded".
    needed: str | None
    must_have: str | None
    must_have_word: str
    disposition: str | None
    gap_type: str | None
    target_source: str | None
    target_units: list[UnitRefOut]
    trigger_words: list[str]
    reading: str | None
    local_change: str | None
    question: str | None
    search_partial: bool
    basis: str | None
    confidence: str | None
    provenance: str | None
    verification: str | None
    #: Why a disposition the model proposed was not kept (the verifier's reason), or None.
    rejected_reason: str | None
    proposed_disposition: str | None
    edited: bool
    rule_id: str | None
    source_id: str
    location: str
    run_id: str | None
    at: str | None


class HistoryItemOut(BaseModel):
    model_config = _OUT

    at: str
    actor: str
    action: str
    note: str | None
    changes: list[str]


class CoverageRefOut(BaseModel):
    model_config = _OUT

    capability_id: str
    path: str
    status: str | None


class StepRefOut(BaseModel):
    model_config = _OUT

    id: str
    label: str


class LineDetails(BaseModel):
    model_config = _OUT

    line: LineOut
    where_it_sits: list[CoverageRefOut]
    steps: list[StepRefOut]
    sources_say: list[str]
    as_is: str | None
    history: list[HistoryItemOut]
    #: The target units a person may cite for this line: every unit of the target documents.
    citable: list[UnitRefOut]


class CountsOut(BaseModel):
    model_config = _OUT

    requirements: int
    with_disposition: int
    not_recorded: int
    standard_fit: int
    configurable: int
    local_process_change: int
    unsupported: int
    not_evidenced: int
    must_have_proposed: int
    #: The Must-Have requirements that have no recorded disposition: what blocks the gate.
    must_have_open: list[str]


class PhaseOut(BaseModel):
    model_config = _OUT

    chip: str
    approved: bool
    frozen: bool
    #: The version the screen works on: the open draft, else the latest confirmed, else 0.1.
    version: str
    draft: str | None
    record: DesignVersionRecord | None
    frozen_sentence: str | None
    footer: str | None


class StaleOut(BaseModel):
    model_config = _OUT

    stale: bool
    reasons: list[str]


class GateOut(BaseModel):
    model_config = _OUT

    can_confirm: bool
    #: The first reason confirm is blocked, in words, or None.
    blocker: str | None
    must_have_open: list[str]


class SampleOut(BaseModel):
    model_config = _OUT

    line_ids: list[str]
    selected_at: str
    rule: str
    #: Always "Not recorded" in this version: no reviewer has read the sample (DSV-23).
    agreement: str
    read: int


class ProductOut(BaseModel):
    model_config = _OUT

    vendor: str | None
    product: str | None
    name_certainty: str
    solution_kind: str
    deployment: str
    fit_line: str
    watch_out: str
    commonly_considered_for: list[str]
    #: The id a pick sends back: "<category index>.<product index>".
    pick_id: str


class CategoryOut(BaseModel):
    model_config = _OUT

    category: str
    why_relevant: str
    driven_by: list[str]
    products: list[ProductOut]


class SuggestionsOut(BaseModel):
    model_config = _OUT

    categories: list[CategoryOut]
    basis: str
    verify_externally: bool
    knowledge_may_be_out_of_date: bool
    notes: list[str]
    run_id: str | None
    at: str | None


class DesignStateOut(BaseModel):
    model_config = _OUT

    initiative_id: str
    name: str
    reference: bool
    badge: Literal["reference"] | None
    live: bool = False
    target: ProfileOut | None
    suggestions: SuggestionsOut | None
    documents: list[DocumentOut]
    reading: ReadingOut | None
    lines: list[LineOut]
    counts: CountsOut
    phase: PhaseOut
    stale: StaleOut
    gate: GateOut
    generated: Generated | None
    #: "Generated 2026-11-22, run run-0003" (amendment B), or None.
    generated_line: str | None
    run: RunRecord | None
    run_kind: Literal["suggest", "fitgap"] | None
    timings: list[StageTiming]
    sample: SampleOut | None
    search_partial: bool
    #: Why Run Fit-Gap cannot start, or None when it can.
    cannot_run_reason: str | None
    can_retry: bool
    #: Why Suggest Options cannot start, or None.
    cannot_suggest_reason: str | None
    #: Whether the next run has a model call to make (so the live AI switch matters).
    run_needs_model: bool
    refine_enabled: bool
    can_open_next_version: bool


# --- bodies -------------------------------------------------------------------------------------


class TargetBody(BaseModel):
    model_config = _BODY

    vendor: str = Field(min_length=1, max_length=200)
    product: str = Field(min_length=1, max_length=200)
    edition: str | None = Field(default=None, max_length=200)
    version: str | None = Field(default=None, max_length=200)
    deployment: Literal["Not Decided", "Cloud", "On-Premises", "Hybrid"] = "Not Decided"
    stands: Literal["Already in Use", "Selected", "Shortlisted"] | None = "Selected"


class PickBody(BaseModel):
    model_config = _BODY

    pick_id: str = Field(min_length=1, max_length=20)


class LineEditBody(BaseModel):
    model_config = _BODY

    reason: str = Field(max_length=MAX_TEXT)
    disposition: str | None = None
    gap_type: str | None = None
    must_have: Literal["yes", "no", "not_recorded"] | None = None
    description: str | None = Field(default=None, max_length=MAX_TEXT)
    cite_unit_ids: list[str] | None = Field(default=None, max_length=50)
    trigger_words: list[str] | None = Field(default=None, max_length=50)


class DeleteBody(BaseModel):
    model_config = _BODY

    reason: str = Field(default="", max_length=MAX_TEXT)


class RunBody(BaseModel):
    model_config = _BODY

    #: A stage to run again from ("reading", "drafting", "classifying"); None runs what is not done.
    from_stage: Literal["reading", "drafting", "classifying"] | None = None
