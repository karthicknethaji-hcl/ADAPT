"""The stored shapes of Frame (spec 04 sections 5.2 and 5.4; M4 plan DR-2, DR-6).

A capability node is a STRUCTURAL RECORD, not a `Unit` (DR-2): the p04 prompt returns no confidence
and a `Unit` of live origin may not hold "Not recorded", so a Unit would force an invented value.
A node carries its basis, provenance, status, origin, a verification word and where it came from.
Confidence is always "Not recorded". Evidence links made in Discover stay full Units.

Everything is frozen and strict. The reference initiative's own `capability_nodes` records are never
changed: `store.py` reads them through an adapter into these shapes.
"""

from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue

SCHEMA_VERSION: Final = 1
LEVELS: Final = (1, 2, 3, 4)

NodeStatus = Literal["proposed", "supplied", "refined", "edited", "confirmed", "stale"]
NodeOrigin = Literal["generated", "supplied", "added"]
NodeBasis = Literal["Stated", "Inferred"]
NodeProvenance = Literal["Automated", "Edited", "Manual"]
NodeVerification = Literal["verified", "Not recorded"]
MapMode = Literal["generated", "imported", "reference"]
MapState = Literal["draft", "confirmed"]
FormMode = Literal["generate", "import"]
ChangeAction = Literal[
    "edit", "add", "move", "remove", "apply", "undo", "confirm", "new_version", "import"
]

_FROZEN = ConfigDict(frozen=True, extra="forbid", strict=True)

Level = Literal[1, 2, 3, 4]


def to_level(value: object) -> Level | None:
    """A level 1 to 4 from a stored or replied value, or None when it is not one (a bool is not)."""
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    if value == 1:
        return 1
    if value == 2:
        return 2
    if value == 3:
        return 3
    if value == 4:
        return 4
    return None


class FrameInputs(BaseModel):
    """What the consultant wrote on the form (FRM-02, FRM-03). Names only for KPIs (FRM-04)."""

    model_config = _FROZEN

    exercise_about: str = ""
    who_for: list[str] = Field(default_factory=list)
    kpis: list[str] = Field(default_factory=list)
    extra_context: str = ""


class ImportInfo(BaseModel):
    """The file a supplied model came from (FRM-06, FRM-08)."""

    model_config = _FROZEN

    source_id: str
    file: str
    sha256: str


class FrameData(BaseModel):
    """What an initiative keeps of its Frame form, so opening it again shows what was entered
    (HOM-09, H4)."""

    model_config = _FROZEN

    mode: FormMode
    inputs: FrameInputs
    import_info: ImportInfo | None = None


class Framework(BaseModel):
    """The framework the generator used as a guide, or None (FRM-22). Always general knowledge,
    always to be verified externally."""

    model_config = _FROZEN

    name: str | None
    why: str
    basis: Literal["General knowledge"] = "General knowledge"
    verify_externally: Literal[True] = True


class NodeSource(BaseModel):
    """Where a node came from (non-negotiable 2): a run, an imported file and row, the reference
    data, or a person."""

    model_config = _FROZEN

    kind: Literal["run", "file", "reference", "person"]
    ref: str
    location: str | None = None


class CapabilityNode(BaseModel):
    model_config = _FROZEN

    id: str
    level: Level
    name: str
    parent_id: str | None
    #: Why it is here. None is "Not recorded" (a supplied model carries no reason).
    why: str | None
    status: NodeStatus
    origin: NodeOrigin
    basis: NodeBasis
    provenance: NodeProvenance
    confidence: Literal["Not recorded"] = "Not recorded"
    verification: NodeVerification
    source: NodeSource
    version: int = 1


class MapChecks(BaseModel):
    """The checks the map passed when it was made, and warnings that are not failures."""

    model_config = _FROZEN

    run: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class CapabilityMap(BaseModel):
    model_config = _FROZEN

    schema_version: int = SCHEMA_VERSION
    #: None while a supplied map has never been confirmed (spec 10 5.4: "Supplied", no number).
    version: str | None
    state: MapState
    mode: MapMode
    framework: Framework | None = None
    run_id: str | None = None
    nodes: list[CapabilityNode]
    checks: MapChecks | None = None
    notes: list[str] = Field(default_factory=list)


class VersionRecord(BaseModel):
    """Spec 04 5.4. A field with no value is "Not recorded"."""

    model_config = _FROZEN

    artefact: str = "Capability map"
    version: str
    date: str
    status: Literal["confirmed"] = "confirmed"
    counts: dict[str, int]
    sources_used: list[str]
    mode: MapMode
    rules_applied: list[str]
    checks_run: list[str]
    changes_since_generation: int
    confirmed_by: str
    confirmed_at: str
    input_change_impact: list[str]
    #: The frozen nodes of this version, so version 0.1 can still be read after 0.2 is made.
    nodes: list[CapabilityNode]


class MapChange(BaseModel):
    """One logged change with its reason; the original is kept in `before` (FRM-17)."""

    model_config = _FROZEN

    at: str
    actor: str
    action: ChangeAction
    version: str | None
    node_ids: list[str]
    reason: str
    before: list[JsonValue]
    after: list[JsonValue]
