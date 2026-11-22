"""The Refine conversation of the Fit-Gap and Requirements screen (M7c; spec 06 5.3; spec 02 AIS-18,
section 4.7; prompt p12.refine_fitgap).

One chat per initiative, in the structural record `chat_fitgap`, written atomically through the
repository. A proposal the scripts verified is stored with the assistant's message, pending; one the
scripts rejected is never stored: the message says that it was not offered and why, in rules and
ids.

It follows `discover.findings_refine_store`. What differs: the scope is the fit-gap lines (FG-001
...)
or all of them, and Undo puts the units of the one kind the Apply wrote back as they were before it,
allowed only while those units are exactly as the Apply left them. A recheck is not undone: it
makes a
new classification (the card says so).
"""

import re
from collections.abc import Callable
from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue, ValidationError

from discover.locks import initiative_lock
from repository.errors import RecordNotFound, RecordUnreadable
from repository.interface import Repository

ProposalStatus = Literal["pending", "applied", "discarded", "undone"]
ChatRole = Literal["user", "assistant"]
CHAT_FILE: Final = "chat_fitgap"

_FROZEN = ConfigDict(frozen=True, extra="forbid", strict=True)
_MESSAGE_ID = re.compile(r"m-(\d+)")
_PROPOSAL_ID = re.compile(r"p-(\d+)")


class StoredScope(BaseModel):
    model_config = _FROZEN

    ids: list[str] | Literal["all"]


class Applied(BaseModel):
    model_config = _FROZEN

    #: The kind of unit the Apply wrote (`requirement` or `fitgap_question`).
    kind: str
    before_units: list[dict[str, JsonValue]]
    created_ids: list[str]
    fingerprint_after: str
    at: str


class StoredProposal(BaseModel):
    model_config = _FROZEN

    id: str
    op: str
    fields: dict[str, JsonValue]
    reason: str
    title: str
    detail: str
    status: ProposalStatus
    touched_ids: list[str]
    fingerprint: str
    applied: Applied | None = None


class ChatMessage(BaseModel):
    model_config = _FROZEN

    id: str
    role: ChatRole
    text: str
    at: str
    scope: StoredScope | None = None
    proposals: list[StoredProposal] = Field(default_factory=list)
    clarification: str | None = None
    run_id: str | None = None
    prompt_id: str | None = None
    prompt_version: int | None = None


class ChatRecord(BaseModel):
    model_config = _FROZEN

    messages: list[ChatMessage] = Field(default_factory=list)

    def next_message_id(self) -> str:
        highest = 0
        for message in self.messages:
            found = _MESSAGE_ID.fullmatch(message.id)
            if found is not None:
                highest = max(highest, int(found.group(1)))
        return f"m-{highest + 1}"

    def next_proposal_number(self) -> int:
        highest = 0
        for message in self.messages:
            for proposal in message.proposals:
                found = _PROPOSAL_ID.fullmatch(proposal.id)
                if found is not None:
                    highest = max(highest, int(found.group(1)))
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


class FitGapChatStore:
    """Reads and writes the chat under the initiative's one lock, because the run's thread adds the
    assistant's message while a person may be applying."""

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


# --- the views ------------------------------------------------------------------------------------

_OUT = ConfigDict(frozen=True)


class RefineBody(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    message: str
    ids: list[str] | Literal["all"]


class ProposalView(BaseModel):
    model_config = _OUT

    id: str
    op: str
    title: str
    detail: str
    reason: str
    status: ProposalStatus
    can_undo: bool


class MessageView(BaseModel):
    model_config = _OUT

    id: str
    role: ChatRole
    text: str
    at: str
    scope: StoredScope | None
    clarification: str | None
    proposals: list[ProposalView]


class Pending(BaseModel):
    model_config = _OUT

    run_id: str
    status: Literal["running", "cancelling"]
    stage: str | None


class Failed(BaseModel):
    model_config = _OUT

    run_id: str
    message: str
    kept: str
    retryable: bool


class FitGapRefineState(BaseModel):
    model_config = _OUT

    messages: list[MessageView]
    pills: list[str]
    pending: Pending | None
    failed: Failed | None
    can_apply: bool
    cannot_apply_reason: str | None
    prompt_version: int | None
    #: The lines a request can be about, with their ids, for the scope chip.
    scope_ids: list[str]


__all__ = [
    "CHAT_FILE",
    "Applied",
    "ChatMessage",
    "ChatRecord",
    "ChatRole",
    "Failed",
    "FitGapChatStore",
    "FitGapRefineState",
    "MessageView",
    "Pending",
    "ProposalStatus",
    "ProposalView",
    "RefineBody",
    "StoredProposal",
    "StoredScope",
]
