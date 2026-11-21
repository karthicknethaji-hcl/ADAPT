"""The Refine conversation of the capability map (spec 04 FRM-16; spec 02 AIS-18, section 4.7).

One chat per initiative for the map scope, kept in the structural record file `chat_map`. The user's
messages and the assistant's replies are stored as they were shown, with each proposal the scripts
verified and offered. A proposal the scripts rejected is never stored: the assistant's message says
that it was not offered and why, in rules and ids.

Everything is frozen and strict, like `frame/models.py`. A file that exists and does not fit its
shape is RecordUnreadable and is left as it was; a missing file is an empty chat.
"""

import re
import threading
from collections.abc import Callable
from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from repository.errors import RecordNotFound, RecordUnreadable
from repository.interface import Repository

CHAT_FILE: Final = "chat_map"

ProposalOp = Literal["add", "rename", "move", "remove", "split", "merge"]
ProposalStatus = Literal["pending", "applied", "discarded", "undone"]
ChatRole = Literal["user", "assistant"]

_FROZEN = ConfigDict(frozen=True, extra="forbid", strict=True)
_MESSAGE_ID = re.compile(r"m-(\d+)")
_PROPOSAL_ID = re.compile(r"p-(\d+)")


class StoredNewNode(BaseModel):
    """A node a proposal adds. `temp_id` is the model's own handle (`new-<n>`); the real id is
    given when the proposal is applied (M4 plan section 4: nothing is renumbered)."""

    model_config = _FROZEN

    temp_id: str
    level: Literal[2, 3, 4]
    name: str
    #: An id already on the map, or the `temp_id` of another new node of the same proposal.
    parent_id: str
    why: str


class StoredProposal(BaseModel):
    model_config = _FROZEN

    #: `p-<n>`, unique in the chat. A proposal a verifier rejected also used a number, so a
    #: rejection on the run record can be told from an offered proposal.
    id: str
    op: ProposalOp
    target_ids: list[str]
    new_name: str | None
    new_parent_id: str | None
    new_nodes: list[StoredNewNode]
    removes_node_count: int | None
    reason: str
    #: The one-line summary on the card, for example “Add “X” to 1.3 Control the work”.
    title: str
    detail: str
    status: ProposalStatus
    #: How many changes the log held right after this proposal was applied. Undo is allowed only
    #: while the log still holds that many. None until it is applied.
    applied_change_count: int | None = None


class ChatMessage(BaseModel):
    model_config = _FROZEN

    id: str
    role: ChatRole
    text: str
    #: UTC ISO-8601 from the service clock.
    at: str
    #: The proposals offered with an assistant message. Empty for a user message.
    proposals: list[StoredProposal] = Field(default_factory=list)
    clarification: str | None = None
    #: The run that produced an assistant message and the prompt it used, so the nodes an Apply
    #: creates can say where they came from (non-negotiable 2). None for a user message.
    run_id: str | None = None
    prompt: str | None = None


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

    def find_proposal(self, proposal_id: str) -> StoredProposal | None:
        for message in self.messages:
            for proposal in message.proposals:
                if proposal.id == proposal_id:
                    return proposal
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


class ChatStore:
    """Reads and writes the chat. A change is read, made and written under one lock, because the
    run's thread adds the assistant's message while a person may be applying a proposal."""

    def __init__(self, repository: Repository) -> None:
        self._repository = repository
        self._lock = threading.RLock()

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
        with self._lock:
            record = change(self.read(initiative_id))
            self._repository.write_records(initiative_id, CHAT_FILE, record.model_dump(mode="json"))
            return record
