"""The run record (spec 02 section 4.4, AIS-11 to AIS-13) and the two ways a stage can end a run.

Spec 02 section 4.4 shows one prompt and one model per run. A run can use several prompts (the
extraction pipeline uses three) and, because the three task kinds have their own model settings,
more than one model, so this record holds `prompts` and `models` as lists. The M3 change request
lists this as a difference from the spec.

A rejection names a unit and a rule. An embedded-instruction flag holds a short stretch of text
the model quoted from a document (cut to 400 characters, not checked against it). The prompts
and replies themselves are in request.json and response.json, which stay in the gitignored
data folder (AIS-21).
"""

from typing import Final, Literal

from pydantic import BaseModel, ConfigDict

from ai.gateway import GatewayError

RunMode = Literal["live", "reference"]
# running and cancelling are not final. cancelling is a Cancel that has been asked for and not yet
# heard: a call already on its way cannot be recalled, so the run stops at the next safe point.
RunStatus = Literal["running", "cancelling", "completed", "partial", "failed", "cancelled"]
StageStatus = Literal["waiting", "in_progress", "done", "failed", "stopped", "not_run"]

ACTIVE_STATUSES: Final = frozenset({"running", "cancelling"})
MAX_FLAG_TEXT: Final = 400


class _Model(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Stage(_Model):
    name: str
    status: StageStatus


class Counts(_Model):
    """Proposed, verified and rejected units. Counted by code from verifier results (AIS-08); a
    count not yet known is null and shown as "Not recorded", never as 0 (FND-06)."""

    proposed: int | None = None
    verified: int | None = None
    rejected: int | None = None


class Rejection(_Model):
    """A unit a verifier rejected, with the rule and the reason (spec 02 section 4.4)."""

    unit: str | None
    verifier: str
    reason: str


class ReviewFlag(_Model):
    """A unit a verifier could not decide, which a person should look at. Not a rejection."""

    unit: str | None
    verifier: str
    reason: str


class ParseFailure(_Model):
    """A reply that did not parse or did not fit its schema (AIS-07). Not repaired."""

    call: int
    reason: str


class RunFlag(_Model):
    """An instruction found inside a document, which the model ignored and reported (AIS-06)."""

    kind: Literal["embedded_instruction"]
    text: str


class PromptRef(_Model):
    """Which prompt text produced a call, so the run can be reproduced (AIS-05)."""

    id: str
    version: int
    fragments: dict[str, int]
    profile: str
    profile_version: int
    template_hash: str


class RunError(_Model):
    """What failed, whether Retry makes sense, and what was kept (AIS-13, spec 02 section 4.6)."""

    kind: str
    message: str
    retryable: bool
    kept: str


class RunRecord(_Model):
    run_id: str
    initiative: str
    pipeline: str
    #: live: the model was called. reference: recorded replies were replayed, no call was made.
    mode: RunMode
    prompts: list[PromptRef]
    #: The models that answered, as the API named them. Empty for a reference run.
    models: list[str]
    status: RunStatus
    stages: list[Stage]
    counts: Counts
    rejections: list[Rejection]
    reviews: list[ReviewFlag]
    parse_failures: list[ParseFailure]
    flags: list[RunFlag]
    warnings: list[str]
    error: RunError | None
    #: Calls to the model, retries included. Zero for a reference run.
    attempts: int
    started_at: str
    ended_at: str | None
    cancel_requested_at: str | None
    request_ref: str
    response_ref: str
    result_ref: str | None
    #: How many verified units result.json holds. "Kept" is said from this, not from counts.
    kept: int | None = None


class RunCancelled(Exception):
    """Raised inside a stage when the user has asked to Cancel. The runner ends the run."""


class RunFailed(Exception):
    """Raised inside a stage when the run cannot go on. The message is safe to show."""

    def __init__(self, kind: str, message: str, *, retryable: bool = False) -> None:
        super().__init__(message)
        self.kind = kind
        self.message = message
        self.retryable = retryable

    @classmethod
    def from_gateway(cls, error: GatewayError) -> RunFailed:
        return cls(error.kind, error.message, retryable=error.retryable)
