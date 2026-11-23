"""The replies of the five Discover prompts, as typed values (spec 02 AIS-07; the prompts' own
schema.json files).

A reply is read into these AFTER `schema_valid` has passed it, so a field here is the shape the
schema guarantees. A reply that does not fit even so (a value the schema allows and these do not)
raises ValidationError and the caller counts it as a failed ask: nothing is guessed.

The shapes follow the prompts' schemas literally; nothing is added and no field is renamed (so the
JSON key `from` is read through an alias).
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Confidence = Literal["High", "Medium", "Low"]
BlockKind = Literal[
    "heading",
    "paragraph",
    "list",
    "table",
    "form_field",
    "diagram_box",
    "connector",
    "callout",
    "signature_line",
    "other",
]


class _Reply(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", populate_by_name=True)


class Flag(_Reply):
    kind: Literal["embedded_instruction"]
    text: str


# --- p02.transcribe_page --------------------------------------------------------------------------


class P02Block(_Reply):
    kind: BlockKind
    text: str
    rows: list[list[str]] | None
    from_text: str | None = Field(alias="from")
    to_text: str | None = Field(alias="to")
    covered_or_illegible: bool
    # Version 2 of the prompt adds both. A version 1 reply carries neither: None.
    lane: str | None = None
    label: str | None = None


class P02Region(_Reply):
    description: str
    reason: str


class P02Reply(_Reply):
    page_id: str
    readable: bool
    overall_confidence: Confidence
    no_process_content: bool
    blocks: list[P02Block]
    unreadable_regions: list[P02Region]
    notes: list[str]
    flags: list[Flag]


# --- p03.extract_evidence_units -------------------------------------------------------------------


class P03Unit(_Reply):
    temp_id: str
    source_id: str
    location: str
    quote: str
    kind: str
    subject: str | None
    variant: str | None
    mode: Literal["text", "vision"]
    legal_reference: bool


class NoContentLocation(_Reply):
    source_id: str
    location: str
    reason: str


class P03UnitsReply(_Reply):
    units: list[P03Unit]
    no_content_locations: list[NoContentLocation]
    notes: list[str]
    flags: list[Flag]


# --- p03.propose_stages_and_lanes -----------------------------------------------------------------


class StageItem(_Reply):
    temp_id: str
    name: str
    name_origin: Literal["source wording", "HCLTech label"]
    basis: Literal["Stated", "Inferred"]
    confidence: Confidence
    why: str
    unit_ids: list[str]


class LaneItem(_Reply):
    temp_id: str
    name: str
    name_as_in_source: bool
    unit_ids: list[str]
    # Version 3 of the prompt adds the other names the source gives the role. Older: none.
    aliases: list[str] = Field(default_factory=list)


class Dispute(_Reply):
    topic: str
    unit_ids: list[str]


class VariantItem(_Reply):
    temp_id: str
    name: str
    aliases: list[str]
    unit_ids: list[str]


class StagesReply(_Reply):
    stages: list[StageItem]
    lanes: list[LaneItem]
    # Version 3 of the prompt adds the kinds of work (permit types). Older versions: none.
    variants: list[VariantItem] = Field(default_factory=list)
    disputes: list[Dispute]
    notes: list[str]
    flags: list[Flag]


# --- p03.extract_steps ----------------------------------------------------------------------------


class OrderFrom(_Reply):
    step_temp_id: str
    order_unit_id: str
    # Version 2 of the prompt says how the order is known. Version 1 replies carry none: Stated.
    order_basis: Literal["Stated", "Inferred"] = "Stated"
    # Version 3 of the prompt adds the label printed on the arrow (Yes, No) and whether the
    # arrow goes back to an earlier step (a loop). Older versions carry neither.
    label: str | None = None
    is_return: bool = False


class StepItem(_Reply):
    temp_id: str
    label: str
    unit_ids: list[str]
    lane: str
    stage: str | None
    variant: str | None
    basis: Literal["Stated", "Inferred"]
    confidence: Confidence
    order_from: list[OrderFrom]
    position: Literal["placed", "floated"]
    dispute_note: str | None
    is_control: bool
    control_unit_id: str | None
    question_hint: str | None
    # Version 3: a question box of a diagram (its exits are the arrows leaving it).
    is_decision: bool = False


class UnplacedItem(_Reply):
    unit_id: str
    reason: Literal[
        "duplicate",
        "not_an_action",
        "form_tick_box",
        "rule_only",
        "other_kind_of_work",
        "outside_this_process",
        "arrow_not_used",
    ]


class StepsReply(_Reply):
    steps: list[StepItem]
    # Version 3: every step or arrow unit not used by a step, with a coded reason.
    unplaced: list[UnplacedItem] = Field(default_factory=list)
    notes: list[str]
    flags: list[Flag]


# --- p06.map_units_to_capabilities ----------------------------------------------------------------


class PlacementItem(_Reply):
    unit_id: str
    l3_id: str | None
    l3_confidence: Confidence | None
    l3_reason: str
    l4_id: str | None
    l4_confidence: Confidence | None
    unplaced_reason: str | None


class ProposedL4(_Reply):
    name: str
    parent_l3_id: str
    reason: str
    unit_ids: list[str]


class LinkReply(_Reply):
    placements: list[PlacementItem]
    proposed_l4: list[ProposedL4]
    notes: list[str]
    flags: list[Flag]


# --- p07.derive_open_items ------------------------------------------------------------------------


class NotSuppliedItem(_Reply):
    name_as_referred: str
    unit_ids: list[str]
    disposition_proposal: Literal["Needed", "Decide"]
    why: str
    existing_item_id: str | None


class DifferenceItem(_Reply):
    topic: str
    unit_a: str
    unit_b: str
    what_differs: str
    current_per_precedence: Literal["a", "b", "none"]
    precedence_note: str
    severity_proposal: Confidence
    severity_criteria: str
    interpretation: str
    existing_item_id: str | None


class ItemsReply(_Reply):
    not_supplied: list[NotSuppliedItem]
    differences: list[DifferenceItem]
    notes: list[str]
    flags: list[Flag]


__all__ = [
    "DifferenceItem",
    "Dispute",
    "Flag",
    "ItemsReply",
    "LaneItem",
    "LinkReply",
    "NoContentLocation",
    "NotSuppliedItem",
    "OrderFrom",
    "P02Block",
    "P02Region",
    "P02Reply",
    "P03Unit",
    "P03UnitsReply",
    "PlacementItem",
    "ProposedL4",
    "StageItem",
    "StagesReply",
    "StepItem",
    "StepsReply",
    "UnplacedItem",
    "VariantItem",
]
