"""The payloads of the Frame API (M4 plan section 5). A value that is not recorded is null and the
screen words it "Not recorded"; the API never sends 0, an empty string or an example in its
place."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from ai.runs import RunRecord
from frame.chat import ChatRole, ProposalOp, ProposalStatus
from frame.models import (
    CapabilityNode,
    FormMode,
    FrameInputs,
    Framework,
    MapChecks,
    MapMode,
    MapState,
)

_STRICT = ConfigDict(extra="forbid", strict=True)
_OUT = ConfigDict(frozen=True)


class FormBody(BaseModel):
    """The New Initiative form (FRM-02). Import mode sends only the name and the industry."""

    model_config = _STRICT

    mode: FormMode = "generate"
    name: str
    industry: str
    exercise_about: str = ""
    who_for: list[str] = Field(default_factory=list)
    kpis: list[str] = Field(default_factory=list)
    extra_context: str = ""

    def inputs(self) -> FrameInputs:
        return FrameInputs(
            exercise_about=self.exercise_about,
            who_for=self.who_for,
            kpis=self.kpis,
            extra_context=self.extra_context,
        )


class EditBody(BaseModel):
    model_config = _STRICT

    name: str | None = None
    why: str | None = None
    reason: str


class AddBody(BaseModel):
    """`why` is both the node's reason for being on the map and the reason logged for the change."""

    model_config = _STRICT

    parent_id: str
    name: str
    why: str


class MoveBody(BaseModel):
    model_config = _STRICT

    parent_id: str
    reason: str


class RemoveBody(BaseModel):
    model_config = _STRICT

    reason: str


class ImportCheck(BaseModel):
    """What a workbook holds, before anything is kept (FRM-07). Nothing is stored by checking."""

    model_config = _OUT

    ok: bool
    #: "1 top level, 5 groups, 15 capabilities, 33 sub-capabilities" when it could be counted.
    summary: str | None
    counts: dict[str, int]
    declared: dict[str, int]
    not_imported: list[str]
    warnings: list[str]
    problems: list[str]


class VersionSummary(BaseModel):
    model_config = _OUT

    version: str
    confirmed_at: str
    confirmed_by: str


class MapView(BaseModel):
    model_config = _OUT

    #: None until the baseline is confirmed (spec 10 5.4: a supplied map shows "Supplied").
    version: str | None
    state: MapState
    mode: MapMode
    framework: Framework | None
    run_id: str | None
    nodes: list[CapabilityNode]
    counts: dict[str, int]
    checks: MapChecks | None
    notes: list[str]
    #: Changes logged since the map was made or since the last confirm.
    changes: int
    #: True when this is a draft made from a confirmed baseline (version 0.2 and later).
    from_baseline: bool


Stage = Literal["describe", "generating", "failed", "review", "confirmed"]


class RefineBody(BaseModel):
    """A Refine with AI request (FRM-16). An empty scope is the whole map."""

    model_config = _STRICT

    message: str
    scope_ids: list[str] = Field(default_factory=list)


class ProposalView(BaseModel):
    """One proposal on a card (M4 plan 3.6). `can_undo` is true only while Undo is allowed: the
    proposal is applied and nothing has been logged since."""

    model_config = _OUT

    id: str
    op: ProposalOp
    title: str
    detail: str
    status: ProposalStatus
    can_undo: bool


class ChatMessageView(BaseModel):
    model_config = _OUT

    id: str
    role: ChatRole
    text: str
    at: str
    #: The one short question the assistant asked, when it could not tell what was meant.
    clarification: str | None
    proposals: list[ProposalView]


class ChatPending(BaseModel):
    """The latest Refine request while it is running: the stage in progress is shown with a
    Cancel link (AIS-11)."""

    model_config = _OUT

    run_id: str
    status: Literal["running", "cancelling"]
    #: The name of the stage in progress, or None between stages.
    stage: str | None


class ChatFailed(BaseModel):
    """The latest Refine request after it failed or was cancelled, with no answer stored."""

    model_config = _OUT

    run_id: str
    message: str
    kept: str
    retryable: bool


class ChatView(BaseModel):
    model_config = _OUT

    messages: list[ChatMessageView]
    #: The prompt's suggested requests, for the pills; empty when they cannot be read.
    suggestions: list[str]
    pending: ChatPending | None
    failed: ChatFailed | None


class FrameState(BaseModel):
    """What the Frame screen needs, in one read."""

    model_config = _OUT

    stage: Stage
    mode: FormMode | None
    name: str
    industry: str | None
    inputs: FrameInputs | None
    import_file: str | None
    #: The latest generation run, while it is running or after it failed.
    run: RunRecord | None
    map: MapView | None
    versions: list[VersionSummary]
    #: What depends on the map and is marked stale when a new version is made (FRM-19).
    stale: list[str]
    #: True for the reference initiative, whose map was supplied (spec 10).
    reference: bool
    #: "reference", "live" or null: which badge the screens carry (FND-07).
    badge: Literal["reference", "live"] | None
    #: The Live badge of the initiative (FND-07), beside the Reference run badge where both apply.
    live: bool = False
    #: The Refine with AI conversation (FRM-16). Null when there is no map or it is confirmed.
    chat: ChatView | None = None
