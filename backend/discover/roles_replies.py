"""The replies of the three roles, rules and RACI prompts, as typed values (spec 02 AIS-07; M6b; the
prompts' own schema.json files).

A reply is read into these AFTER `schema_valid` has passed it. The shapes follow the schemas
literally; nothing is added and no field is renamed. A reply that does not fit even so raises
ValidationError and the caller counts it as a failed ask: nothing is guessed.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict

from discover.replies import Flag

Confidence = Literal["High", "Medium", "Low"]
Letter = Literal["R", "A", "C", "I"]
Basis = Literal["Stated", "Inferred"]
TriggerKind = Literal[
    "signature_line",
    "lane",
    "responsibility_wording",
    "responsibility_item",
    "accountability_wording",
    "verb",
]
Criterion = Literal[
    "safety_critical",
    "check_or_approval",
    "legal_regulatory_compliance",
    "financial_regulation",
    "explicitly_mandated",
    "blocks_other_work",
]


class _Reply(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


# --- p08.extract_roles ----------------------------------------------------------------------------


class AliasItem(_Reply):
    text: str
    unit_id: str


class ResponsibilityItem(_Reply):
    heading: str | None
    unit_id: str


class RoleItem(_Reply):
    temp_id: str
    name: str
    aliases: list[AliasItem]
    tier: Literal["core", "supporting"]
    tier_unit_ids: list[str]
    variants: list[str]
    qualification_unit_ids: list[str]
    authority_unit_ids: list[str]
    responsibilities: list[ResponsibilityItem]
    absent_items: list[str]
    question_hint: str | None


class SignatureItem(_Reply):
    unit_id: str
    role_name: str
    basis: Basis
    note: str | None


class DuplicateItem(_Reply):
    role_a: str
    role_b: str
    reason: str


class RolesReply(_Reply):
    roles: list[RoleItem]
    signature_lines: list[SignatureItem]
    possible_duplicates: list[DuplicateItem]
    notes: list[str]
    flags: list[Flag]


# --- p08.extract_rules ----------------------------------------------------------------------------


class MustHaveItem(_Reply):
    value: Literal["Yes", "Unsure", "No"]
    criteria: list[Criterion]
    trigger_words: list[str]
    reason: str | None


class RuleItem(_Reply):
    """One rule. v2 of the prompt asks for all of it; v3 (23 Nov 2026) leaves out the four fields
    below that the code derives or no screen reads, so they default to None and the code fills in
    the two flags from the cited units (`stage_rules.py`)."""

    temp_id: str
    statement: str
    unit_ids: list[str]
    type: str
    other_reason: str | None = None
    actors: list[str]
    condition: str | None
    variant: str | None
    split_group: str | None
    legal_reference: bool | None = None
    verify_externally: bool | None = None
    must_have: MustHaveItem
    question_hint: str | None = None


class NotARuleItem(_Reply):
    unit_id: str
    reason: str


class RulesReply(_Reply):
    rules: list[RuleItem]
    not_a_rule: list[NotARuleItem]
    notes: list[str]
    flags: list[Flag]


# --- p08.assign_raci ------------------------------------------------------------------------------


class CellItem(_Reply):
    role: str
    letter: Letter
    tag: Basis
    trigger_kind: TriggerKind
    trigger_unit_id: str
    verb: str | None
    confidence: Confidence | None


class RowItem(_Reply):
    step_id: str
    cells: list[CellItem]
    row_note: str | None
    question_hint: str | None


class RaciReply(_Reply):
    rows: list[RowItem]
    notes: list[str]
    flags: list[Flag]


__all__ = [
    "AliasItem",
    "CellItem",
    "DuplicateItem",
    "MustHaveItem",
    "NotARuleItem",
    "RaciReply",
    "ResponsibilityItem",
    "RoleItem",
    "RolesReply",
    "RowItem",
    "RuleItem",
    "RulesReply",
    "SignatureItem",
]
