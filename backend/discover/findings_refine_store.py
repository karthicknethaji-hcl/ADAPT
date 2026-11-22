"""The Refine conversations of the Roles and RACI tab and of the workshop questions (M6c; spec 05
DIS-45; spec 02 AIS-18, section 4.7; prompts p12.refine_roles and p12.refine_questions).

One chat per scope kind per initiative, in the structural record files `chat_roles` and
`chat_questions` (`records/<name>.json`), written atomically through the repository. A proposal the
scripts verified is stored with the assistant's message, pending; one the scripts rejected is never
stored: the message says that it was not offered and why, in rules and ids.

It follows `refine_store.py` of the Process Map. What differs: a proposal here holds the model's
fields as they came (`fields`), because the two prompts have different operations, and Undo puts the
whole list of units of the kind back as it was before the Apply (`before_units`, and
`before_order` for the question list), allowed only while that list is exactly as the Apply left
it. [P] A change made to the same kind of unit after the Apply, by a person or another proposal,
therefore ends Undo for the earlier one: the card says so.
"""

import re
from collections.abc import Callable
from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue, ValidationError

from discover.locks import initiative_lock
from repository.errors import RecordNotFound, RecordUnreadable
from repository.interface import Repository

ScopeKind = Literal["roles", "questions"]
ProposalStatus = Literal["pending", "applied", "discarded", "undone"]
ChatRole = Literal["user", "assistant"]
CHAT_FILES: Final[dict[str, str]] = {"roles": "chat_roles", "questions": "chat_questions"}

_FROZEN = ConfigDict(frozen=True, extra="forbid", strict=True)
_MESSAGE_ID = re.compile(r"m-(\d+)")
_PROPOSAL_ID = re.compile(r"p-(\d+)")


class StoredScope(BaseModel):
    """What a request is about: the listed ids (rows, roles and rules; or questions), or all."""

    model_config = _FROZEN

    kind: ScopeKind
    ids: list[str] | Literal["all"]


class Applied(BaseModel):
    """What Undo needs after an Apply (see the module note)."""

    model_config = _FROZEN

    #: The kind of unit the Apply wrote.
    kind: str
    #: Every unit of that kind, as it was before the Apply, in stored order.
    before_units: list[dict[str, JsonValue]]
    #: The question order before the Apply; None when the proposal does not touch it.
    before_order: list[str] | None
    created_ids: list[str]
    #: The state of the kind's units (and the order) right after the Apply.
    fingerprint_after: str
    at: str


class StoredProposal(BaseModel):
    model_config = _FROZEN

    id: str
    op: str
    #: The operation's fields as the model sent them, kept as proposed.
    fields: dict[str, JsonValue]
    reason: str
    #: The card's line, and its detail, made by code from stored names (never the model's words).
    title: str
    detail: str
    status: ProposalStatus
    #: The ids the proposal touches, and the state of those units when it was offered.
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


class FindingsChatStore:
    """Reads and writes one chat. A change is read, made and written under the initiative's one
    lock, because the run's thread adds the assistant's message while a person may be applying."""

    def __init__(self, repository: Repository, kind: ScopeKind) -> None:
        self._repository = repository
        self._file = CHAT_FILES[kind]

    def read(self, initiative_id: str) -> ChatRecord:
        try:
            raw = self._repository.read_records(initiative_id, self._file)
        except RecordNotFound as error:
            if error.what == "initiative":
                raise
            return ChatRecord()
        try:
            return ChatRecord.model_validate(raw)
        except ValidationError:
            raise RecordUnreadable(
                f"{initiative_id}/records/{self._file}.json",
                "its content does not fit the expected shape",
            ) from None

    def update(self, initiative_id: str, change: Callable[[ChatRecord], ChatRecord]) -> ChatRecord:
        with initiative_lock(initiative_id):
            record = change(self.read(initiative_id))
            self._repository.write_records(
                initiative_id, self._file, record.model_dump(mode="json")
            )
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


class FindingsRefineState(BaseModel):
    model_config = _OUT

    kind: ScopeKind
    messages: list[MessageView]
    #: The suggested requests to show: those whose every operation can pass under the active prompt
    #: version (the same rule as the Process Map's pills).
    pills: list[str]
    pending: Pending | None
    failed: Failed | None
    can_apply: bool
    cannot_apply_reason: str | None
    prompt_version: int | None


__all__ = [
    "CHAT_FILES",
    "Applied",
    "ChatMessage",
    "ChatRecord",
    "ChatRole",
    "Failed",
    "FindingsChatStore",
    "FindingsRefineState",
    "MessageView",
    "Pending",
    "ProposalStatus",
    "ProposalView",
    "RefineBody",
    "ScopeKind",
    "StoredProposal",
    "StoredScope",
]
