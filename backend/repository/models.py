"""The stored record shapes: an initiative and a unit (spec 01 section 6; spec 03 section 6).

The repository checks SHAPE only: the keys exist, hold the right JSON type, and the enumerated
fields hold a listed value. It never decides whether a unit is VALID. That a quote appears on the
cited page, that a source exists, that a link resolves, that a source or location is not empty:
all of that belongs to the verifiers (spec 02). A unit with an empty source_id is stored as given.

Both records pass unknown fields through untouched, at the top level and inside history entries,
because later milestones add kind-specific fields (a disposition, a RACI letter, a stage) that
this milestone does not know. A test proves they survive a read, a review action and a write.
Change request 2026-11-21-m1-foundation-spec-gaps, item 1.

Who is recorded where (change request item 2):
- created_by holds the prompt reference and version for an Automated unit, and "local" for a
  Manual one. The creators of units, from M5, set it.
- reviewed_by, every history entry's actor, and an initiative's owner are "local" (USR-03, USR-04).

"Not recorded" (M2 change request, decision D1; spec 10 REF-04): basis, confidence and provenance
may each hold the value "Not recorded", but ONLY on a unit whose origin is reference_import, that
is, a unit loaded from the reference data, where the file does not state the value. A unit from the
live pipeline or made by a person must carry a real value: one that arrives with "Not recorded" is
refused, never repaired (non-negotiable 3). `origin` is protected from review edits (it is a shared
field), so an edit cannot launder a live unit into an imported one.

"Added by you" (M5 plan decision A7): a fourth stored basis, for a unit a person added with no
source text behind it. It is allowed ONLY on a unit whose origin is manual, by the same pattern: a
live or imported unit that carries it is refused, never repaired.
"""

import re
from datetime import datetime
from typing import Final, Literal, Self

from pydantic import BaseModel, ConfigDict, JsonValue, field_validator, model_validator

from repository.paths import initiative_id_problem, kind_problem, unit_id_problem

NOT_RECORDED: Final = "Not recorded"
#: What a person added without a source stored as its basis (M5 plan decision A7). Shown on screen
#: as "Added by You". Allowed only on a unit whose origin is manual.
ADDED_BY_YOU: Final = "Added by you"
Basis = Literal["Stated", "Inferred", "Not recorded", "Added by you"]
Confidence = Literal["High", "Medium", "Low", "Not recorded"]
Provenance = Literal["Automated", "Edited", "Manual", "Not recorded"]
Origin = Literal["reference_import", "live", "manual"]
Verification = Literal[
    "proposed", "verified", "vision_spot_check_pending", "verified_by_human", "rejected"
]
Review = Literal["not_reviewed", "accepted", "edited", "rejected"]
#: "page_checked" is a person marking the image-read units of one page as checked (M5 plan, R2 and
#: V8). "restore" is a person bringing a rejected unit back to the review state it had before the
#: rejection (DIS-16, M5b). Both are built in app/services/review.py.
HistoryAction = Literal["accept", "edit", "reject", "reset", "comment", "page_checked", "restore"]

TIMESTAMP_PATTERN: Final = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{3}Z"
)
SCHEMA_VERSION: Final = 1


def _timestamp(value: str) -> str:
    problem = "must be a UTC time such as 2026-11-21T12:00:00.000Z"
    if not TIMESTAMP_PATTERN.fullmatch(value):
        raise ValueError(problem)
    try:
        datetime.strptime(value[:-1], "%Y-%m-%dT%H:%M:%S.%f")  # a real date and time of day
    except ValueError:
        raise ValueError(problem) from None
    return value


class HistoryEntry(BaseModel):
    """One change to a unit. `before` and `after` hold the changed fields of an edit, else null.

    For a field an edit adds, `before` holds null, the same as for a field that was null.
    """

    model_config = ConfigDict(frozen=True, extra="allow", strict=True, ser_json_inf_nan="constants")

    at: str
    actor: str
    action: HistoryAction
    note: str | None
    review_before: Review
    review_after: Review
    before: dict[str, JsonValue] | None
    after: dict[str, JsonValue] | None

    @field_validator("at")
    @classmethod
    def _at_is_a_utc_time(cls, value: str) -> str:
        return _timestamp(value)


class Unit(BaseModel):
    """A unit as in spec 01 section 6. Every key is required; extra keys pass through."""

    model_config = ConfigDict(frozen=True, extra="allow", strict=True, ser_json_inf_nan="constants")

    id: str
    kind: str
    label: str
    source_id: str
    location: str
    excerpt: str
    basis: Basis
    confidence: Confidence
    provenance: Provenance
    verification: Verification
    review: Review
    phase: str
    version: int
    links: list[JsonValue]
    flags: list[JsonValue]
    created_by: str
    origin: Origin
    reviewed_by: str | None
    reviewed_at: str | None
    history: list[HistoryEntry]

    @field_validator("id")
    @classmethod
    def _id_is_safe(cls, value: str) -> str:
        problem = unit_id_problem(value)
        if problem is not None:
            raise ValueError(problem)
        return value

    @field_validator("kind")
    @classmethod
    def _kind_is_safe(cls, value: str) -> str:
        problem = kind_problem(value)
        if problem is not None:
            raise ValueError(problem)
        return value

    @field_validator("reviewed_at")
    @classmethod
    def _reviewed_at_is_a_utc_time(cls, value: str | None) -> str | None:
        return None if value is None else _timestamp(value)

    @model_validator(mode="after")
    def _a_live_or_manual_unit_names_its_source(self) -> Self:
        """Non-negotiable 2: every unit has a source ID. Only a unit loaded from the reference data
        may have none, because the file states none for it; it then carries the flag
        no-source-recorded, and the load record counts them."""
        if self.origin != "reference_import" and not self.source_id.strip():
            raise ValueError(
                "source_id: a unit from the live pipeline or a person must name its source; only "
                "a unit whose origin is reference_import may have none"
            )
        return self

    @model_validator(mode="after")
    def _not_recorded_only_on_a_reference_import(self) -> Self:
        if self.origin == "reference_import":
            return self
        unrecorded = [
            name
            for name in ("basis", "confidence", "provenance")
            if getattr(self, name) == NOT_RECORDED
        ]
        if unrecorded:
            raise ValueError(
                f"{', '.join(unrecorded)}: 'Not recorded' is allowed only on a unit whose origin "
                "is reference_import; a unit from the live pipeline or a person needs a real value"
            )
        return self

    @model_validator(mode="after")
    def _added_by_you_only_on_a_manual_unit(self) -> Self:
        """M5 plan decision A7: the basis "Added by you" says a person added the unit with no source
        text behind it. It is allowed only on a manual unit, the same pattern as "Not recorded" on a
        reference import. A live or imported unit carrying it is refused, never repaired, and a
        write that revalidates refuses it too."""
        if self.basis == ADDED_BY_YOU and self.origin != "manual":
            raise ValueError(
                f"basis: '{ADDED_BY_YOU}' is allowed only on a unit whose origin is manual; a "
                "unit from the live pipeline or the reference data needs a basis its source gives"
            )
        return self

    def to_json(self) -> dict[str, JsonValue]:
        """The record as JSON values, including any pass-through fields."""
        return self.model_dump(mode="json")

    @classmethod
    def from_json(cls, data: JsonValue) -> Self:
        return cls.model_validate(data)


class InitiativeRecord(BaseModel):
    """An initiative. M2 adds what Home shows (spec 03 section 6): the industry, whether it is the
    reference initiative or a synthetic one, and the record of how the reference data was loaded.

    `reference` and `synthetic` are never both true: a synthetic initiative is badged Synthetic and
    never Reference run (M2 change request, decision D7 and ruling H). Every new field has a
    default, so an initiative stored by M1 still reads."""

    model_config = ConfigDict(frozen=True, extra="allow", strict=True, ser_json_inf_nan="constants")

    schema_version: int
    id: str
    name: str
    owner: str
    created_at: str
    updated_at: str
    industry: str | None = None
    reference: bool = False
    synthetic: bool = False
    load: dict[str, JsonValue] | None = None
    #: What the Frame form holds, so opening an initiative with no map shows what was entered
    #: (M4, spec 04, HOM-09). The shape is frame.models.FrameData; a record without it still reads.
    frame: dict[str, JsonValue] | None = None

    @model_validator(mode="after")
    def _not_both_reference_and_synthetic(self) -> Self:
        if self.reference and self.synthetic:
            raise ValueError("an initiative cannot be both a reference run and synthetic")
        return self

    @field_validator("schema_version")
    @classmethod
    def _is_the_known_version(cls, value: int) -> int:
        # Literal[1] would accept true and 1.0 even in strict mode, and rewrite them as 1.
        if value != SCHEMA_VERSION:
            raise ValueError(f"must be {SCHEMA_VERSION}, the only version this build can read")
        return value

    @field_validator("id")
    @classmethod
    def _id_is_safe(cls, value: str) -> str:
        problem = initiative_id_problem(value)
        if problem is not None:
            raise ValueError(problem)
        return value

    @field_validator("created_at", "updated_at")
    @classmethod
    def _is_a_utc_time(cls, value: str) -> str:
        return _timestamp(value)

    def to_json(self) -> dict[str, JsonValue]:
        return self.model_dump(mode="json")
