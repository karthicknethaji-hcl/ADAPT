"""The payloads of the initiatives API (spec 03 section 6; M2 change request).

Every field is a value the screen shows or acts on. A value that is not recorded is null, and the
screen words it "Not recorded": the API never sends 0, an empty string or an example in its place.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.services.progress import PhaseState


class LoadSummary(BaseModel):
    """How the reference data was loaded. Only the reference initiative has one."""

    state: Literal["loaded", "incomplete"]
    #: What did not match, in words. Empty when state is loaded.
    problems: list[str]


class HomeEntry(BaseModel):
    """One initiative as Home shows it, and what the Home index stores (spec 03 section 6)."""

    model_config = ConfigDict(frozen=True)

    id: str
    name: str
    industry: str | None
    #: reference: replayed reference data. synthetic: made by the dev script. null: neither.
    badge: Literal["reference", "synthetic"] | None
    #: True when model calls generated content of this initiative (FND-07): the Live badge.
    live: bool = False
    #: True for the reference initiative: it cannot be renamed or deleted (HOM-12).
    protected: bool
    updated_at: str
    #: A capability map is stored. Opening an initiative with none goes to the form (HOM-09).
    has_map: bool
    #: The capabilities in the stored map: its nodes at levels 1 to 4 (level 0 is the map's root).
    #: null when no map is stored, which the card words "Not recorded".
    capabilities: int | None
    #: Frame, Discover, Design and Validate, Decide, Deliver, in that order.
    phases: list[PhaseState]
    open_items: int | None
    #: Not Read plus Outside the Map, computed on read (M5 plan R12). null until computed.
    computed_open_items: int | None = None
    deliverables: int | None
    next: str | None
    attention: str | None
    load: LoadSummary | None


class UnreadableEntry(BaseModel):
    """A folder in the data folder that could not be read as an initiative (spec 03 section 5.4)."""

    folder: str
    path: str
    reason: str


class ReferenceStatusModel(BaseModel):
    """The state of the reference load (spec 10 section 5.5)."""

    state: Literal["idle", "loading", "loaded", "incomplete", "failed", "file_missing", "busy"]
    step: str | None
    steps_done: int
    steps_total: int
    message: str | None
    problems: list[str]


class InitiativesResponse(BaseModel):
    initiatives: list[HomeEntry]
    unreadable: list[UnreadableEntry]
    reference: ReferenceStatusModel


class RenameRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    name: str


class DeleteResponse(BaseModel):
    deleted: Literal[True]
    #: What could not be removed yet; it goes when the app next starts. null when all went.
    leftover: str | None
