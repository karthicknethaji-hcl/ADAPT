"""What the deliverables API sends (spec 07). A blank is None and the screen writes "Not recorded"
(FND-06). Nothing here is typed by hand: every field is derived from what is stored."""

from typing import Literal

from pydantic import BaseModel, ConfigDict

_OUT = ConfigDict(frozen=True, extra="forbid")

StatusVariant = Literal["green", "amber", "purple", "neutral"]
StaleState = Literal["stale", "current", "not_evaluated"]
Badge = Literal["reference", "synthetic"]


class FormatOut(BaseModel):
    model_config = _OUT

    id: str
    label: str


class DeliverableRow(BaseModel):
    model_config = _OUT

    key: str
    phase: int
    phase_name: str
    name: str
    kind: str
    description: str
    #: How the content is made (spec 00 output labels, spec 02 table 4.1), or "Not recorded".
    output_type: str
    status: str
    status_variant: StatusVariant
    #: What exists, for example "17 steps"; None reads "Not recorded".
    contents: str | None
    #: The artefact is there to open.
    exists: bool
    #: It can be downloaded and counts as generated on Home.
    ready: bool
    #: Why Download is disabled, in a few words; None when it is not.
    reason: str | None
    stale: StaleState
    formats: list[FormatOut]
    open_path: str
    open_enabled: bool


class DeliverablesState(BaseModel):
    model_config = _OUT

    initiative_id: str
    name: str
    badge: Badge | None
    live: bool = False
    rows: list[DeliverableRow]
    ready_count: int
    #: What the file covers say about the layer (decision D-05).
    layer: str


# --- Overview ----------------------------------------------------------------------------------

PipelineState = Literal["done", "current", "todo", "upcoming"]


class NextActionOut(BaseModel):
    model_config = _OUT

    title: str
    body: str
    button: str
    #: Under /initiatives/<id>/.
    path: str


class PipelineOut(BaseModel):
    model_config = _OUT

    number: int
    name: str
    line: str
    status: str
    state: PipelineState
    path: str


class CountLine(BaseModel):
    model_config = _OUT

    label: str
    #: None reads "Not recorded".
    value: str | None


class DecisionOut(BaseModel):
    model_config = _OUT

    text: str
    path: str


class ActivityOut(BaseModel):
    model_config = _OUT

    at: str
    text: str


class OverviewState(BaseModel):
    model_config = _OUT

    initiative_id: str
    name: str
    badge: Badge | None
    live: bool = False
    next_action: NextActionOut
    pipeline: list[PipelineOut]
    counts: list[CountLine]
    decisions: list[DecisionOut]
    #: Checks that did not run, said in words (for example role conflicts on a live initiative).
    not_evaluated: list[str]
    activity: list[ActivityOut]


# --- Decide and Deliver ------------------------------------------------------------------------

ChipVariant = Literal["green", "amber", "neutral"]


class TemplateRow(BaseModel):
    model_config = _OUT

    number: int
    title: str
    text: str
    chip: str
    variant: ChipVariant


class DecideState(BaseModel):
    model_config = _OUT

    initiative_id: str
    name: str
    badge: Badge | None
    live: bool = False
    banner: str
    rows: list[TemplateRow]
    pulled: list[CountLine]
    can_do_later: list[str]


class RoadmapCard(BaseModel):
    model_config = _OUT

    id: str
    title: str
    #: The recorded disposition and, where one is recorded, the fit-gap question.
    text: str


class RoadmapColumn(BaseModel):
    model_config = _OUT

    key: Literal["now", "next", "later", "unplaced"]
    title: str
    sub: str
    cards: list[RoadmapCard]


class DeliverState(BaseModel):
    model_config = _OUT

    initiative_id: str
    name: str
    badge: Badge | None
    live: bool = False
    banner: str
    columns: list[RoadmapColumn]
    #: True when cards come from requirements with recorded dispositions.
    from_requirements: bool
    mapping_note: str
    release_plan: list[CountLine]
