"""The payloads of Refine with AI on the Process Map (M5 plan sections 2 and 4; spec 05 DIS-38;
spec 02 AIS-18, AIS-19).

    POST /refine                          RefineBody -> the run (RunRecord)
    GET  /refine                          RefineState: the conversation, the pills, the run state
    POST /refine/proposals/{id}/apply     -> RefineState
    POST /refine/proposals/{id}/discard   -> RefineState
    POST /refine/proposals/{id}/undo      -> RefineState

A value that is not recorded is None, never an example. A proposal's status is `pending`, `applied`,
`discarded` or, after Undo, `undone` (see refine_store.py).
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict

from discover.refine_store import ChatRole, ProposalOp, ProposalStatus, StoredScope

_STRICT = ConfigDict(extra="forbid", strict=True)
_OUT = ConfigDict(frozen=True)


class RefineScopeBody(BaseModel):
    """What a request is about: `{"kind": "steps", "ids": ["ST-01", ...]}` or
    `{"kind": "steps", "ids": "all"}` for every step that is not rejected."""

    model_config = _STRICT

    kind: Literal["steps"]
    ids: list[str] | Literal["all"]


class RefineBody(BaseModel):
    model_config = _STRICT

    message: str
    scope: RefineScopeBody


class RefineProposalView(BaseModel):
    """One proposal on a card. `can_undo` is true only while Undo is allowed: the proposal is
    applied, the map can be changed, and the steps or flows it changed are exactly as the Apply left
    them."""

    model_config = _OUT

    id: str
    op: ProposalOp
    title: str
    detail: str
    reason: str
    status: ProposalStatus
    can_undo: bool


class RefineMessageView(BaseModel):
    model_config = _OUT

    id: str
    role: ChatRole
    text: str
    at: str
    #: The scope a consultant's message was sent with; None for an assistant message.
    scope: StoredScope | None
    #: The one short question the assistant asked, when it could not tell what was meant.
    clarification: str | None
    proposals: list[RefineProposalView]


class RefinePending(BaseModel):
    """The latest Refine request while it is running: the stage in progress is shown with a Cancel
    link (AIS-11)."""

    model_config = _OUT

    run_id: str
    status: Literal["running", "cancelling"]
    #: The name of the stage in progress, or None between stages.
    stage: str | None


class RefineFailed(BaseModel):
    """The latest Refine request after it failed or was cancelled, with no answer stored."""

    model_config = _OUT

    run_id: str
    message: str
    kept: str
    retryable: bool


class RefineState(BaseModel):
    model_config = _OUT

    messages: list[RefineMessageView]
    #: The suggested requests to show (A5): those whose every operation can pass the V2 rule under
    #: the active prompt version.
    pills: list[str]
    pending: RefinePending | None
    failed: RefineFailed | None
    #: Whether a proposal can be applied or undone now, and why not. The map is frozen after the
    #: baseline is approved; a request can still be asked, but nothing can be applied.
    can_apply: bool
    cannot_apply_reason: str | None
    #: The prompt version in use, for the record; None when it cannot be read.
    prompt_version: int | None


__all__ = [
    "RefineBody",
    "RefineFailed",
    "RefineMessageView",
    "RefinePending",
    "RefineProposalView",
    "RefineScopeBody",
    "RefineState",
]
