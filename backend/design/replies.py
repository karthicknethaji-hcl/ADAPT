"""The replies of the three Design prompts, as typed values (spec 02 AIS-07; the prompts' own
schema.json files).

A reply is read into these AFTER `schema_valid` has passed it, so a field here is the shape the
schema guarantees. A reply that does not fit even so raises ValidationError and the caller counts it
as a failed ask: nothing is guessed. The shapes follow the schemas literally; nothing is added.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict

from discover.replies import Flag

Confidence = Literal["High", "Medium", "Low"]


class _Reply(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


# --- p10.classify_fit_gap -------------------------------------------------------------------------


class ClassifyItem(_Reply):
    req_id: str
    disposition: Literal[
        "Standard Fit", "Configurable", "Local Process Change", "Unsupported", "Not Evidenced"
    ]
    gap_type: Literal["Process", "Compliance or Control", "Feature", "Migration Blocker", "None"]
    gap_reason: str
    target_unit_ids: list[str]
    trigger_words: list[str]
    reading: str
    local_change: str | None
    question_to_ask: str | None
    search_partial: bool
    basis: Literal["Stated", "Inferred"]
    confidence: Confidence


class ClassifyReply(_Reply):
    items: list[ClassifyItem]
    notes: list[str]
    flags: list[Flag]


# --- p10.draft_requirements -----------------------------------------------------------------------


class DraftRequirement(_Reply):
    temp_id: str
    statement: str
    statement_origin: Literal["HCLTech wording"]
    rule_ids: list[str]
    unit_ids: list[str]
    merge_reason: str | None
    conflict_hint: str | None
    question_hint: str | None


class DraftExcluded(_Reply):
    rule_id: str
    reason: str


class DraftReply(_Reply):
    requirements: list[DraftRequirement]
    excluded: list[DraftExcluded]
    notes: list[str]
    flags: list[Flag]


# --- p09.suggest_targets --------------------------------------------------------------------------


class SuggestProduct(_Reply):
    vendor: str | None
    product: str | None
    name_certainty: Literal["Confident this exists", "Unsure"]
    solution_kind: Literal[
        "COTS product", "Configurable platform", "Open source", "Custom build", "Not known"
    ]
    deployment: Literal["Cloud", "On-Premises", "Hybrid", "Varies", "Not known"]
    fit_line: str
    watch_out: str
    commonly_considered_for: list[str]


class SuggestCategory(_Reply):
    category: str
    why_relevant: str
    driven_by: list[str]
    products: list[SuggestProduct]


class SuggestReply(_Reply):
    categories: list[SuggestCategory]
    basis: Literal["General knowledge"]
    verify_externally: Literal[True]
    knowledge_may_be_out_of_date: Literal[True]
    notes: list[str]
    flags: list[Flag]
