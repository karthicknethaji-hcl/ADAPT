"""The Refine conversation of the Process Map (spec 05 DIS-38; spec 02 AIS-18, section 4.7).

One chat per initiative for the process scope, kept in the structural record file `chat_process`
(`records/chat_process.json`), written atomically through the repository. The consultant's messages
and the assistant's replies are stored as they were shown, with each proposal the scripts verified
and offered. A proposal the scripts rejected is never stored: the assistant's message says that it
was not offered and why, in rules and ids.

Everything is frozen and strict, like `frame/chat.py`, which this follows. A file that exists and
does not fit its shape is RecordUnreadable and is left as it was; a missing file is an empty chat.

Small decisions taken here, each [P] (a proposal, not agreed):
- [P] A proposal stores the state of what it touches when it was offered (`fingerprint`), so Apply
  can say that the map has moved on since. After Apply it stores what Undo needs: the units as they
  were, the ids of the units the proposal created, and the state of the touched units right after
  (`applied`). Undo is allowed only while those units are exactly as the Apply left them.
- [P] A fourth status, `undone`, as the Frame chat has: after Undo the card says so and cannot be
  applied again (one press acts once).
"""

import re
from collections.abc import Callable
from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue, ValidationError

from discover.locks import initiative_lock
from repository.errors import RecordNotFound, RecordUnreadable
from repository.interface import Repository

CHAT_FILE: Final = "chat_process"

ProposalOp = Literal[
    "reassign_lane",
    "reassign_stage",
    "add_flow",
    "remove_flow",
    "add_step",
    "reject_step",
    "add_comment",
]
ProposalStatus = Literal["pending", "applied", "discarded", "undone"]
ChatRole = Literal["user", "assistant"]

_FROZEN = ConfigDict(frozen=True, extra="forbid", strict=True)
_MESSAGE_ID = re.compile(r"m-(\d+)")
_PROPOSAL_ID = re.compile(r"p-(\d+)")


class StoredScope(BaseModel):
    """What a request is about: the listed steps, or every step that is not rejected ("all")."""

    model_config = _FROZEN

    kind: Literal["steps"]
    ids: list[str] | Literal["all"]


class StoredNewStep(BaseModel):
    model_config = _FROZEN

    label: str
    lane: str
    stage: str | None


class AppliedChange(BaseModel):
    """What Undo needs after an Apply (see the module note)."""

    model_config = _FROZEN

    #: The kind of unit the proposal wrote: "process_step" or "process_flow".
    kind: str
    #: Every unit of that kind the Apply changed or took away, as it was, in stored order.
    before_units: list[dict[str, JsonValue]]
    #: The ids of the units the Apply made.
    created_ids: list[str]
    #: The ids the fingerprint covers: the changed, taken away and made units.
    touched_ids: list[str]
    #: The state of those units right after the Apply.
    fingerprint_after: str
    at: str


class StoredProposal(BaseModel):
    model_config = _FROZEN

    #: `p-<n>`, unique in the chat. A proposal a verifier rejected also used a number, so a
    #: rejection on the run record can be told from an offered proposal.
    id: str
    op: ProposalOp
    step_id: str | None
    to_lane: str | None
    to_stage: str | None
    from_step_id: str | None
    to_step_id: str | None
    evidence_unit_id: str | None
    new_step: StoredNewStep | None
    comment: str | None
    reason: str
    #: The one-line summary on the card, and its detail, made by code from the map (names only).
    title: str
    detail: str
    status: ProposalStatus
    #: The state of what the proposal touches when it was offered.
    fingerprint: str
    applied: AppliedChange | None = None


class ChatMessage(BaseModel):
    model_config = _FROZEN

    id: str
    role: ChatRole
    text: str
    #: UTC ISO-8601 from the service clock.
    at: str
    #: The scope a consultant's message was sent with, so Retry can send it as first sent.
    scope: StoredScope | None = None
    #: The proposals offered with an assistant message. Empty for a user message.
    proposals: list[StoredProposal] = Field(default_factory=list)
    clarification: str | None = None
    #: The run that produced an assistant message and the prompt it used, so what an Apply makes
    #: can say where it came from (non-negotiable 2). None for a user message.
    run_id: str | None = None
    prompt_id: str | None = None
    prompt_version: int | None = None


class ChatRecord(BaseModel):
    model_config = _FROZEN

    messages: list[ChatMessage] = Field(default_factory=list)

    def next_message_id(self) -> str:
        highest = 0
        for message in self.messages:
            match = _MESSAGE_ID.fullmatch(message.id)
            if match is not None:
                highest = max(highest, int(match.group(1)))
        return f"m-{highest + 1}"

    def next_proposal_number(self) -> int:
        highest = 0
        for message in self.messages:
            for proposal in message.proposals:
                match = _PROPOSAL_ID.fullmatch(proposal.id)
                if match is not None:
                    highest = max(highest, int(match.group(1)))
        return highest + 1

    def find_proposal(self, proposal_id: str) -> tuple[StoredProposal, ChatMessage] | None:
        for message in self.messages:
            for proposal in message.proposals:
                if proposal.id == proposal_id:
                    return proposal, message
        return None

    def with_message(self, message: ChatMessage) -> ChatRecord:
        return self.model_copy(update={"messages": [*self.messages, message]})

    def without_message(self, message_id: str) -> ChatRecord:
        return self.model_copy(
            update={"messages": [m for m in self.messages if m.id != message_id]}
        )

    def with_proposal(self, proposal_id: str, **changes: object) -> ChatRecord:
        """The chat with one proposal changed (its status, say). Nothing else is touched."""
        messages = [
            message.model_copy(
                update={
                    "proposals": [
                        proposal.model_copy(update=changes)
                        if proposal.id == proposal_id
                        else proposal
                        for proposal in message.proposals
                    ]
                }
            )
            for message in self.messages
        ]
        return self.model_copy(update={"messages": messages})


class RefineChatStore:
    """Reads and writes the chat. A change is read, made and written under one lock, because the
    run's thread adds the assistant's message while a person may be applying a proposal."""

    def __init__(self, repository: Repository) -> None:
        self._repository = repository

    def read(self, initiative_id: str) -> ChatRecord:
        try:
            raw = self._repository.read_records(initiative_id, CHAT_FILE)
        except RecordNotFound as error:
            if error.what == "initiative":
                raise
            return ChatRecord()
        try:
            return ChatRecord.model_validate(raw)
        except ValidationError:
            raise RecordUnreadable(
                f"{initiative_id}/records/{CHAT_FILE}.json",
                "its content does not fit the expected shape",
            ) from None

    def update(self, initiative_id: str, change: Callable[[ChatRecord], ChatRecord]) -> ChatRecord:
        with initiative_lock(initiative_id):
            record = change(self.read(initiative_id))
            self._repository.write_records(initiative_id, CHAT_FILE, record.model_dump(mode="json"))
            return record


__all__ = [
    "CHAT_FILE",
    "AppliedChange",
    "ChatMessage",
    "ChatRecord",
    "ChatRole",
    "ProposalOp",
    "ProposalStatus",
    "RefineChatStore",
    "StoredNewStep",
    "StoredProposal",
    "StoredScope",
]
