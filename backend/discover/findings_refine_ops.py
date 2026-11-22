"""What a Refine proposal on the Roles and RACI tab, or on the workshop questions, is made of, how
it is checked, described, applied and undone (M6c; spec 05 DIS-45; prompts p12.refine_roles and
p12.refine_questions; M6 amendments of 22 Nov 2026).

The model PROPOSES, the scripts VERIFY (here), a person APPLIES (`plan_*`). Nothing here writes: a
plan says which units would be written, and the service writes them after the one freeze rule.

Small decisions taken here, each [P] (a proposal, not agreed):
- [P] A letter proposed in Refine is always written as a person's own ("Added by you", never Stated,
  never Inferred): Refine has no trigger kind to check a Stated letter against, so a proposed R or
  A cannot earn a trigger, and `a_trigger_allowed` runs over no letter. A C or an I must quote the
  verb from a unit of the context, and the verb is checked against that unit; the unit and verb go
  into the reason the letter is stored with.
- [P] A field the prompt's schema leaves to the model but an operation does not use must be null;
  a missing field an operation needs is a rejection. Both are reported under `targets_within_scope`,
  the check of what a proposal points at, since the prompts name no separate check for them.
- [P] A question that was recorded (not made by a person) stays in the list: it can be reworded,
  re-prioritised and moved, and cannot be merged away, split or removed (the rule the Gaps tab has).
- [P] Batch groups are not kept in this version: a proposal that sets one is not offered.
- [P] A comment on a row alone is not possible (a comment lives on a letter, a role or a rule): a
  row comment names the role whose cell it is on.
"""

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Final

from pydantic import BaseModel, ConfigDict, JsonValue

from ai.prompt_loader import json_input
from ai.verifiers import (
    Finding,
    forbidden_terms_absent,
    id_resolves,
    norm,
    targets_within_scope,
)
from ai.verifiers.discover_refine import RefineOp, evidence_unit_exists_if_present
from ai.verifiers.discover_roles import (
    CellClaim,
    RuleClaim,
    a_trigger_allowed,
    actor_in_list,
    c_and_i_are_inferred,
    duplicate_check,
    inferred_has_verb,
    must_have_has_criteria,
    role_in_list,
    trigger_words_in_unit,
    type_in_profile_list,
    unit_ids_exist,
    verb_is_substring_of_cited_unit,
)
from ai.verifiers.ran import VerifierRun
from app.services import review
from discover import findings_edits, gaps_read, live_views
from discover.edit_errors import EditConflict, EditRefused
from discover.edit_flows import manual_unit
from discover.findings_refine_store import StoredProposal
from discover.findings_schemas import RowOut
from repository.clock import Clock
from repository.models import Unit

KIND_ROLE: Final = "role"
KIND_RULE: Final = "rule"
KIND_CELL: Final = "raci_cell"
KIND_QUESTION: Final = gaps_read.KIND_CLARIFICATION
ROLES_OPS: Final = frozenset(
    {
        "set_letter",
        "clear_letter",
        "change_rule_type",
        "set_must_have",
        "set_rule_actors",
        "reject_rule",
        "add_role",
        "add_comment",
    }
)
QUESTIONS_OPS: Final = frozenset(
    {"reword", "merge", "split", "reorder", "change_priority", "add_from_item", "remove"}
)
EDIT_RULES: Final = "edit_rules"
NOTHING_CHANGED: Final = " Nothing was changed."
NO_LONGER_FITS: Final = (
    "This proposal no longer passes the checks against what is stored now, so it was not applied."
    + NOTHING_CHANGED
)
MOVED_ON: Final = (
    "What this proposal changes has changed since it was made, so it was not applied."
    + NOTHING_CHANGED
)
NOT_AS_LEFT: Final = (
    "The units this change touched have changed since it was applied, so it cannot be undone."
    + NOTHING_CHANGED
)
_STRICT = ConfigDict(extra="forbid", strict=True)


# --- the replies ---------------------------------------------------------------------------------


class _Flag(BaseModel):
    model_config = _STRICT

    kind: str
    text: str


class _MustHave(BaseModel):
    model_config = _STRICT

    value: str
    criteria: list[str]
    trigger_words: list[str]


class RolesProposalReply(BaseModel):
    model_config = _STRICT

    op: str
    row_id: str | None
    role: str | None
    letter: str | None
    evidence_unit_id: str | None
    verb: str | None
    rule_id: str | None
    new_type: str | None
    actors: list[str] | None
    must_have: _MustHave | None
    new_role_name: str | None
    comment: str | None
    reason: str


class RolesRefineReply(BaseModel):
    model_config = _STRICT

    message: str
    needs_clarification: str | None
    proposals: list[RolesProposalReply]
    flags: list[_Flag]


class _NewQuestion(BaseModel):
    model_config = _STRICT

    temp_id: str
    question: str
    why_it_matters: str
    how_answer_helps: str
    unit_ids: list[str]
    open_item_ids: list[str]


class QuestionsProposalReply(BaseModel):
    model_config = _STRICT

    op: str
    question_ids: list[str]
    new_text: str | None
    new_questions: list[_NewQuestion] | None
    new_priority: str | None
    new_batch_group: str | None
    new_position: int | None
    open_item_id: str | None
    reason: str


class QuestionsRefineReply(BaseModel):
    model_config = _STRICT

    message: str
    needs_clarification: str | None
    proposals: list[QuestionsProposalReply]
    flags: list[_Flag]


# --- what the tab holds ---------------------------------------------------------------------------


@dataclass(frozen=True)
class RolesSnapshot:
    rows: Sequence[RowOut]
    row_pt: Mapping[str, str | None]
    roles: Sequence[Unit]
    rules: Sequence[Unit]
    cells: Sequence[Unit]
    #: Evidence units by id, and the role of each source (for the As-Is rule).
    evidence: Mapping[str, Unit]
    source_roles: Mapping[str, str]
    profile_types: Sequence[str]


@dataclass(frozen=True)
class QuestionsSnapshot:
    questions: Sequence[Unit]
    order: Sequence[str]
    items: Sequence[gaps_read.Item]
    made: Mapping[str, str]
    evidence: Mapping[str, Unit]


def _extra(unit: Unit) -> Mapping[str, JsonValue]:
    return live_views.extra_of(unit)


def role_ids_by_name(snapshot: RolesSnapshot) -> dict[str, str]:
    return {role.label: role.id for role in snapshot.roles}


def rule_quotes(rule: Unit, evidence: Mapping[str, Unit]) -> list[str]:
    """The words a rule rests on: its first quote, the quotes the reference records, and the units a
    live rule cites."""
    quotes = [rule.excerpt] if rule.excerpt else []
    listed = _extra(rule).get("evidence")
    if isinstance(listed, list):
        for item in listed:
            if isinstance(item, dict):
                quote = item.get("quote")
                if isinstance(quote, str) and quote:
                    quotes.append(quote)
    cited = _extra(rule).get("unit_ids")
    if isinstance(cited, list):
        quotes.extend(
            evidence[unit].excerpt for unit in cited if isinstance(unit, str) and unit in evidence
        )
    return [quote for quote in quotes if quote]


def counted_letters(cells: Sequence[Unit], row_id: str, role_id: str) -> set[str]:
    return {
        value
        for unit in findings_edits.cell_units(cells, row_id, role_id)
        if review.is_counted(unit) and (value := live_views.text(_extra(unit), "letter"))
    }


# --- the context the model is given ---------------------------------------------------------------


def _in(ids: Sequence[str] | None, value: str) -> bool:
    return ids is None or value in ids


def roles_context(snapshot: RolesSnapshot, ids: Sequence[str] | None) -> tuple[str, list[str]]:
    """The context JSON of the roles prompt, and the ids in scope (rows, roles and rules). `None`
    is everything. Built from stored data only; the model sends back what it was shown."""
    names = {role.id: role.label for role in snapshot.roles}
    rows = [row for row in snapshot.rows if _in(ids, row.id)]
    row_roles = {cell.role_id for row in rows for cell in row.cells}
    roles = [role for role in snapshot.roles if _in(ids, role.id) or role.id in row_roles]
    rules = [rule for rule in snapshot.rules if _in(ids, rule.id)]
    cited: dict[str, Unit] = {}
    row_json: list[JsonValue] = []
    for row in rows:
        cells: list[JsonValue] = []
        for cell in row.cells:
            letters: list[JsonValue] = []
            for item in cell.letters:
                if item.rejected:
                    continue
                letters.append(
                    {
                        "letter": item.letter,
                        "basis": item.basis,
                        "verb": item.verb,
                        "confidence": item.confidence,
                    }
                )
            if letters:
                cells.append({"role": names.get(cell.role_id, cell.role_id), "letters": letters})
        row_json.append({"id": row.id, "step": row.step_id, "label": row.label, "cells": cells})
    for cell_unit in snapshot.cells:
        trigger = _extra(cell_unit).get("trigger_unit_id")
        in_scope = any(r.id == _extra(cell_unit).get("row_id") for r in rows)
        if isinstance(trigger, str) and trigger in snapshot.evidence and in_scope:
            cited[trigger] = snapshot.evidence[trigger]
    rule_json: list[JsonValue] = []
    for rule in rules:
        must = _extra(rule).get("must_have")
        actors = _extra(rule).get("actors")
        rule_json.append(
            {
                "id": rule.id,
                "type": live_views.text(_extra(rule), "rule_type"),
                "statement": rule.label,
                "actors": [names.get(a, a) for a in actors if isinstance(a, str)]
                if isinstance(actors, list)
                else [],
                "must_have": must if isinstance(must, dict) else None,
            }
        )
        for unit_id in live_views.strings(_extra(rule), "unit_ids") or ():
            if unit_id in snapshot.evidence:
                cited[unit_id] = snapshot.evidence[unit_id]
    context: dict[str, JsonValue] = {
        "rows": row_json,
        "roles": [{"id": r.id, "name": r.label} for r in roles],
        "rules": rule_json,
        "units": [
            {"id": u.id, "location": u.location, "quote": u.excerpt}
            for u in sorted(cited.values(), key=lambda unit: unit.id)
        ],
    }
    scope = [*(r.id for r in rows), *(r.id for r in roles), *(r.id for r in rules)]
    return json_input(context), scope


def questions_context(
    snapshot: QuestionsSnapshot, ids: Sequence[str] | None
) -> tuple[str, list[str]]:
    rows = gaps_read.question_rows(snapshot.questions, snapshot.order)
    chosen = [row for row in rows if _in(ids, row.id)]
    units = {u.id: u for u in snapshot.questions}
    listed: list[JsonValue] = []
    for row in chosen:
        unit = units[row.id]
        listed.append(
            {
                "id": row.id,
                "text": row.text,
                "priority": row.priority,
                "unit_ids": [
                    link["id"]
                    for link in unit.links
                    if isinstance(link, dict) and link.get("kind") == "evidence_unit"
                ],
                "open_item_ids": [row.item_id] if row.item_id else [],
            }
        )
    open_items: list[JsonValue] = [
        {"id": item.id, "type": item.type, "title": item.title}
        for item in snapshot.items
        if item.id not in snapshot.made
    ]
    context: dict[str, JsonValue] = {
        "questions": listed,
        "open_items_not_yet_questions": open_items,
        "units": [],
    }
    return json_input(context), [row.id for row in chosen]


# --- checking one proposal ------------------------------------------------------------------------


@dataclass
class Checked:
    findings: list[Finding] = field(default_factory=list)
    proposal: StoredProposal | None = None


def _fingerprint(units: Sequence[Unit], extra: JsonValue = None) -> str:
    body = json.dumps(
        [[u.to_json() for u in sorted(units, key=lambda unit: unit.id)], extra],
        sort_keys=True,
        ensure_ascii=False,
    )
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def kind_fingerprint(units: Sequence[Unit], order: Sequence[str] | None) -> str:
    """The state of every unit of a kind (and the question order): what Undo requires unchanged."""
    return _fingerprint(units, None if order is None else list(order))


def _refuse(proposal_id: str, reason: str) -> Finding:
    return Finding("targets_within_scope", reason, proposal_id)


def _fields_roles(item: RolesProposalReply) -> list[str]:
    """What an operation needs and the fields it must leave null, as reasons (module note)."""
    need: dict[str, tuple[str, ...]] = {
        "set_letter": ("row_id", "role", "letter"),
        "clear_letter": ("row_id", "role", "letter"),
        "change_rule_type": ("rule_id", "new_type"),
        "set_must_have": ("rule_id", "must_have"),
        "set_rule_actors": ("rule_id", "actors"),
        "reject_rule": ("rule_id",),
        "add_role": ("new_role_name",),
        "add_comment": ("comment",),
    }
    optional: dict[str, tuple[str, ...]] = {
        "set_letter": ("evidence_unit_id", "verb"),
        "add_comment": ("row_id", "role", "rule_id"),
    }
    names = (
        "row_id",
        "role",
        "letter",
        "evidence_unit_id",
        "verb",
        "rule_id",
        "new_type",
        "actors",
        "must_have",
        "new_role_name",
        "comment",
    )
    reasons: list[str] = []
    if item.op not in ROLES_OPS:
        return ["the operation is not one the prompt offers"]
    for name in need[item.op]:
        value = getattr(item, name)
        if value is None or (isinstance(value, str) and not value.strip()) or value == []:
            reasons.append(f"{name} is missing")
    allowed = {*need[item.op], *optional.get(item.op, ())}
    reasons.extend(
        f"{name} must be null for this operation"
        for name in names
        if name not in allowed and getattr(item, name) is not None
    )
    if item.op == "add_comment":
        by_rule = item.rule_id is not None
        by_cell = item.row_id is not None and item.role is not None
        by_role = item.role is not None and item.row_id is None and item.rule_id is None
        if sum([by_rule, by_cell or False, by_role]) != 1 or (item.row_id and not item.role):
            reasons.append("a comment names one rule, one role, or one row and role")
    if not item.reason.strip():
        reasons.append("a reason is required")
    return reasons


def check_roles(
    snapshot: RolesSnapshot,
    item: RolesProposalReply,
    proposal_id: str,
    scope: Sequence[str],
    *,
    forbidden: Sequence[str],
    run: VerifierRun,
    at: str,
    clock: Clock,
) -> Checked:
    out = Checked()

    def add(found: Sequence[Finding]) -> None:
        out.findings.extend(Finding(f.verifier, f.reason, proposal_id, f.action) for f in found)

    names = role_ids_by_name(snapshot)
    rule_ids = {rule.id for rule in snapshot.rules}
    row_ids = {row.id for row in snapshot.rows}
    problems = _fields_roles(item)
    add([_refuse(proposal_id, f"{problem}") for problem in problems])
    targets = [i for i in (item.row_id, item.rule_id, names.get(item.role or "")) if i]
    parent_of: dict[str, str | None] = {i: None for i in [*row_ids, *rule_ids, *names.values()]}
    add(run.run(targets_within_scope, targets, list(scope), parent_of))
    refs = [
        (proposal_id, value, known, what)
        for value, known, what in (
            (item.row_id, row_ids, "row"),
            (item.rule_id, rule_ids, "rule"),
            (item.evidence_unit_id, set(snapshot.evidence), "unit"),
        )
        if value is not None
    ]
    for ref, value, known, what in refs:
        add(run.run(id_resolves, [(ref, value)], known, what=what))
    if not refs:
        run.run_over_nothing(id_resolves)
    named = (
        [
            CellClaim(
                proposal_id,
                item.role,
                item.letter or "",
                "Inferred" if item.letter in ("C", "I") else "Stated",
                "verb" if item.letter in ("C", "I") else "responsibility_item",
                item.evidence_unit_id or "",
                item.verb,
                "Low",
            )
        ]
        if item.role is not None
        else []
    )
    add(run.run(role_in_list, named, list(names)))
    infer = [c for c in named if c.letter in ("C", "I") and item.op == "set_letter"]
    add(
        run.run(a_trigger_allowed, [])
    )  # [P] a proposed R or A is a person's own letter, never Stated
    add(run.run(c_and_i_are_inferred, infer))
    add(run.run(inferred_has_verb, infer))
    add(
        run.run(
            verb_is_substring_of_cited_unit,
            infer,
            {u.id: u.excerpt for u in snapshot.evidence.values()},
        )
    )
    rule = next((r for r in snapshot.rules if r.id == item.rule_id), None)
    quotes = {rule.id: " ".join(rule_quotes(rule, snapshot.evidence))} if rule is not None else {}

    def claim_for(
        *,
        rule_type: str = "other",
        must_have: str = "No",
        criteria: Sequence[str] = (),
        trigger_words: Sequence[str] = (),
        actors: Sequence[str] = (),
    ) -> RuleClaim:
        return RuleClaim(
            ref=proposal_id,
            statement=rule.label if rule else "",
            unit_ids=[rule.id] if rule else [],
            rule_type=rule_type,
            actors=actors,
            condition=None,
            legal_reference=False,
            verify_externally=False,
            must_have=must_have,
            criteria=criteria,
            trigger_words=trigger_words,
            reason=item.reason,
        )

    typed = (
        [claim_for(rule_type=item.new_type)]
        if item.op == "change_rule_type" and item.new_type
        else []
    )
    add(run.run(type_in_profile_list, typed, list(snapshot.profile_types)))
    chosen = (
        [claim_for(actors=item.actors)]
        if item.op == "set_rule_actors" and item.actors is not None
        else []
    )
    add(run.run(actor_in_list, chosen, list(names)))
    must = item.must_have
    have = (
        [claim_for(must_have=must.value, criteria=must.criteria, trigger_words=must.trigger_words)]
        if item.op == "set_must_have" and must is not None
        else []
    )
    add(run.run(must_have_has_criteria, have))
    add(run.run(trigger_words_in_unit, have, quotes))
    ops = (
        [
            RefineOp(
                op="add_comment",
                step_id=None,
                to_lane=None,
                to_stage=None,
                from_step_id=None,
                to_step_id=None,
                evidence_unit_id=item.evidence_unit_id,
                new_step=None,
                comment=None,
                reason=item.reason,
            )
        ]
        if item.evidence_unit_id is not None
        else []
    )
    add(
        run.run(
            evidence_unit_exists_if_present,
            ops,
            {u.id: u.source_id for u in snapshot.evidence.values()},
            dict(snapshot.source_roles),
        )
    )
    texts = {
        name: value
        for name, value in (
            ("reason", item.reason),
            ("comment", item.comment),
            ("new_role_name", item.new_role_name),
        )
        if value
    }
    add(run.run(forbidden_terms_absent, texts, forbidden))
    if any(f.action == "reject" for f in out.findings):
        return out
    candidate = _stored_roles(snapshot, item, proposal_id)
    try:
        plan_roles(snapshot, candidate, at=at, clock=clock)
    except (EditRefused, EditConflict) as error:
        out.findings.append(Finding(EDIT_RULES, _plain(str(error)), proposal_id))
        return out
    out.proposal = candidate
    return out


def _plain(reason: str) -> str:
    return reason.strip().removesuffix(NOTHING_CHANGED.strip()).strip()


def _fields_of(item: BaseModel) -> dict[str, JsonValue]:
    return dict(item.model_dump(mode="json", exclude={"reason"}))


def offer_fingerprint_roles(snapshot: RolesSnapshot, proposal: StoredProposal) -> str:
    """The state of the units a roles proposal touches, as Apply checks it has not moved."""
    kind = kind_of_roles_op(proposal.fields, proposal.op)
    units = [u for u in _units_of_kind(snapshot, kind) if u.id in proposal.touched_ids]
    return _fingerprint(units)


def offer_fingerprint_questions(snapshot: QuestionsSnapshot, proposal: StoredProposal) -> str:
    units = [u for u in snapshot.questions if u.id in proposal.touched_ids]
    return _fingerprint(units, list(snapshot.order))


def _stored_roles(
    snapshot: RolesSnapshot, item: RolesProposalReply, proposal_id: str
) -> StoredProposal:
    touched = touched_roles(snapshot, item.model_dump())
    kind = kind_of_roles_op(item.model_dump(), item.op)
    units = [u for u in _units_of_kind(snapshot, kind) if u.id in touched]
    return StoredProposal(
        id=proposal_id,
        op=item.op,
        fields=_fields_of(item),
        reason=" ".join(item.reason.split()),
        title="",
        detail="",
        status="pending",
        touched_ids=touched,
        fingerprint=_fingerprint(units),
    )


def _units_of_kind(snapshot: RolesSnapshot, kind: str) -> list[Unit]:
    if kind == KIND_RULE:
        return list(snapshot.rules)
    if kind == KIND_ROLE:
        return list(snapshot.roles)
    return list(snapshot.cells)


def kind_of_roles_op(fields: Mapping[str, JsonValue], op: str) -> str:
    if op in ("change_rule_type", "set_must_have", "set_rule_actors", "reject_rule"):
        return KIND_RULE
    if op == "add_role":
        return KIND_ROLE
    if op == "add_comment":
        if fields.get("rule_id"):
            return KIND_RULE
        if not fields.get("row_id"):
            return KIND_ROLE
    return KIND_CELL


def touched_roles(snapshot: RolesSnapshot, fields: Mapping[str, JsonValue]) -> list[str]:
    """The ids of the stored units a proposal touches (for its fingerprint)."""
    names = role_ids_by_name(snapshot)
    row_id, role = fields.get("row_id"), fields.get("role")
    role_id = names.get(role) if isinstance(role, str) else None
    rule_id = fields.get("rule_id")
    if isinstance(rule_id, str):
        return [rule_id]
    if isinstance(row_id, str) and role_id is not None:
        return [u.id for u in findings_edits.cell_units(snapshot.cells, row_id, role_id)]
    if role_id is not None:
        return [role_id]
    return []


# --- the plan -------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Plan:
    kind: str
    before: Sequence[Unit]
    after: Sequence[Unit]
    order_before: Sequence[str] | None = None
    order_after: Sequence[str] | None = None
    created_ids: Sequence[str] = ()


def _merge(stored: Sequence[Unit], changed: Sequence[Unit], added: Sequence[Unit]) -> list[Unit]:
    by_id = {u.id: u for u in changed}
    return [*(by_id.get(u.id, u) for u in stored), *added]


def _letter_reason(proposal: StoredProposal) -> str:
    fields = proposal.fields
    extra: list[str] = []
    if fields.get("evidence_unit_id"):
        extra.append(f"unit {fields['evidence_unit_id']}")
    if fields.get("verb"):
        extra.append(f"verb {fields['verb']}")
    suffix = f" ({', '.join(extra)})" if extra else ""
    return f"Proposed in Refine: {proposal.reason}{suffix}"


def plan_roles(snapshot: RolesSnapshot, proposal: StoredProposal, *, at: str, clock: Clock) -> Plan:
    """What Apply would write for a roles proposal. Raises EditRefused or EditConflict when the edit
    rules would refuse it."""
    fields = proposal.fields
    names = role_ids_by_name(snapshot)
    text = {k: v for k, v in fields.items() if isinstance(v, str)}
    role_id = names.get(text.get("role", ""))
    row_id = text.get("row_id")
    rule = next((r for r in snapshot.rules if r.id == text.get("rule_id")), None)
    op = proposal.op
    try:
        if op in ("set_letter", "clear_letter"):
            assert row_id is not None and role_id is not None
            held = counted_letters(snapshot.cells, row_id, role_id)
            letter = text["letter"]
            wanted = held | {letter} if op == "set_letter" else held - {letter}
            if op == "clear_letter" and letter not in held:
                raise EditRefused("There is no such letter in that cell." + NOTHING_CHANGED)
            result = findings_edits.edit_cell(
                findings_edits.cell_units(snapshot.cells, row_id, role_id),
                row_id=row_id,
                role_id=role_id,
                variant=snapshot.row_pt.get(row_id),
                letters=sorted(wanted),  # type: ignore[arg-type]  # letters were checked by the schema
                reason=_letter_reason(proposal),
                at=at,
                clock=clock,
            )
            return Plan(
                KIND_CELL,
                snapshot.cells,
                _merge(snapshot.cells, result.changed, result.added),
                created_ids=[u.id for u in result.added],
            )
        if op == "add_role":
            name = " ".join(text["new_role_name"].split())
            if any(norm(role.label) == norm(name) for role in snapshot.roles):
                raise EditRefused("A role with that name is already in the list." + NOTHING_CHANGED)
            unit = manual_unit(
                unit_id=findings_edits.next_id("RL", snapshot.roles),
                kind=KIND_ROLE,
                label=name,
                extra={"tier": None, "aliases": [], "note": proposal.reason},
                at=at,
            )
            return Plan(KIND_ROLE, snapshot.roles, [*snapshot.roles, unit], created_ids=[unit.id])
        if op == "add_comment":
            if rule is not None:
                target, kind, stored = rule, KIND_RULE, snapshot.rules
            elif row_id is not None and role_id is not None:
                cells = findings_edits.cell_units(snapshot.cells, row_id, role_id)
                if not cells:
                    raise EditConflict(
                        "There is no letter in that cell to comment on." + NOTHING_CHANGED
                    )
                target, kind, stored = cells[0], KIND_CELL, snapshot.cells
            else:
                target = next((r for r in snapshot.roles if r.id == role_id), None)  # type: ignore[assignment]
                if target is None:
                    raise EditConflict("There is nothing to comment on." + NOTHING_CHANGED)
                kind, stored = KIND_ROLE, snapshot.roles
            note = " ".join(text["comment"].split())
            changed = review.comment(target, note, clock=clock)
            return Plan(kind, stored, _merge(stored, [changed], []))
        assert rule is not None
        if op == "change_rule_type":
            changed = review.edit(
                rule, {"rule_type": text["new_type"]}, _letter_reason(proposal), clock=clock
            )
        elif op == "set_must_have":
            raw = fields["must_have"]
            assert isinstance(raw, dict)
            value = {
                "value": raw["value"],
                "status": "proposed",
                "criteria": raw["criteria"],
                "trigger_words": raw["trigger_words"],
                "reason": proposal.reason,
            }
            changed = review.edit(rule, {"must_have": value}, _letter_reason(proposal), clock=clock)
        elif op == "set_rule_actors":
            wanted_names = fields["actors"]
            assert isinstance(wanted_names, list)
            ids: list[JsonValue] = [
                names[n] for n in wanted_names if isinstance(n, str) and n in names
            ]
            changed = review.edit(rule, {"actors": ids}, _letter_reason(proposal), clock=clock)
        else:  # reject_rule
            changed = review.reject(rule, proposal.reason, clock=clock)
        return Plan(KIND_RULE, snapshot.rules, _merge(snapshot.rules, [changed], []))
    except review.ReviewRuleViolation as error:
        raise EditConflict(str(error)) from None


# --- describing -----------------------------------------------------------------------------------


def _clean(text: str) -> str:
    return " ".join(text.split())


def describe_roles(snapshot: RolesSnapshot, proposal: StoredProposal) -> tuple[str, str]:
    """The card's title and detail, in names the tab holds."""
    fields = proposal.fields
    reason = _clean(proposal.reason)
    row = _clean(str(fields.get("row_id") or ""))
    label = next((r.label for r in snapshot.rows if r.id == row), "")
    where = f"{row} “{_clean(label)}”" if label else row
    role = _clean(str(fields.get("role") or ""))
    rule = str(fields.get("rule_id") or "")
    match proposal.op:
        case "set_letter":
            return f"Give “{role}” the letter {fields.get('letter')} on {where}", reason
        case "clear_letter":
            return f"Take the letter {fields.get('letter')} from “{role}” on {where}", reason
        case "change_rule_type":
            return f"Change the type of {rule} to “{_clean(str(fields.get('new_type')))}”", reason
        case "set_must_have":
            must = fields.get("must_have")
            value = must.get("value") if isinstance(must, dict) else ""
            return f"Set Must-Have of {rule} to {value}", reason
        case "set_rule_actors":
            actors = fields.get("actors")
            names = ", ".join(str(a) for a in actors) if isinstance(actors, list) else ""
            return f"Apply {rule} to {names}", reason
        case "reject_rule":
            return f"Reject {rule}", reason
        case "add_role":
            return f"Add the role “{_clean(str(fields.get('new_role_name')))}”", reason
        case "add_comment":
            target = rule or (f"“{role}” on {where}" if where else f"the role “{role}”")
            return f"Comment on {target}", _clean(str(fields.get("comment") or ""))
    return "Change roles and RACI", reason  # pragma: no cover


# --- questions ------------------------------------------------------------------------------------


def _fields_questions(item: QuestionsProposalReply) -> list[str]:
    reasons: list[str] = []
    if item.op not in QUESTIONS_OPS:
        return ["the operation is not one the prompt offers"]
    ids = item.question_ids
    count = len(ids)
    rules: dict[str, tuple[bool, str]] = {
        "reword": (
            count == 1 and bool(item.new_text and item.new_text.strip()),
            "one question and its new text",
        ),
        "merge": (
            count >= 2 and bool(item.new_text and item.new_text.strip()),
            "two or more questions and the merged text",
        ),
        "split": (
            count == 1 and bool(item.new_questions and len(item.new_questions) >= 2),
            "one question and two or more new ones",
        ),
        "reorder": (
            count == 1 and (item.new_position is not None),
            "one question and its new position",
        ),
        "change_priority": (
            count == 1 and item.new_priority is not None,
            "one question and its priority",
        ),
        "add_from_item": (
            count == 0 and item.open_item_id is not None,
            "an open item and no question",
        ),
        "remove": (count == 1, "one question"),
    }
    ok, need = rules[item.op]
    if not ok:
        reasons.append(f"this operation needs {need}")
    if item.new_batch_group is not None:
        reasons.append("batch groups are not kept in this version")
    if not item.reason.strip():
        reasons.append("a reason is required")
    return reasons


def check_questions(
    snapshot: QuestionsSnapshot,
    item: QuestionsProposalReply,
    proposal_id: str,
    scope: Sequence[str],
    *,
    forbidden: Sequence[str],
    run: VerifierRun,
    at: str,
    clock: Clock,
) -> Checked:
    out = Checked()

    def add(found: Sequence[Finding]) -> None:
        out.findings.extend(Finding(f.verifier, f.reason, proposal_id, f.action) for f in found)

    ids = {u.id for u in snapshot.questions}
    add([_refuse(proposal_id, problem) for problem in _fields_questions(item)])
    add(run.run(targets_within_scope, list(item.question_ids), list(scope), {i: None for i in ids}))
    refs = [(proposal_id, q) for q in item.question_ids]
    if item.open_item_id is not None:
        add(
            run.run(
                id_resolves,
                [(proposal_id, item.open_item_id)],
                {i.id for i in snapshot.items},
                what="open item",
            )
        )
        refs_items = [(proposal_id, o) for n in item.new_questions or [] for o in n.open_item_ids]
        add(run.run(id_resolves, refs_items, {i.id for i in snapshot.items}, what="open item"))
    add(run.run(id_resolves, refs, ids, what="question"))
    new_units = [(proposal_id, u) for n in item.new_questions or [] for u in n.unit_ids]
    known = set(snapshot.evidence)
    add(run.run(unit_ids_exist, [u for _, u in new_units], known, ref=proposal_id))
    replaced = set(item.question_ids) if item.op in ("reword", "merge", "split") else set()
    existing = {u.id: u.label for u in snapshot.questions if u.id not in replaced}
    new_texts: list[tuple[str, str]] = []
    if item.op in ("reword", "merge") and item.new_text:
        new_texts.append((proposal_id, item.new_text))
    new_texts.extend((proposal_id, n.question) for n in item.new_questions or [])
    add(run.run(duplicate_check, new_texts, existing))
    texts = {"reason": item.reason}
    if item.new_text:
        texts["new_text"] = item.new_text
    for n, new in enumerate(item.new_questions or [], start=1):
        texts[f"new question {n}"] = new.question
        texts[f"new question {n} why it matters"] = new.why_it_matters
        texts[f"new question {n} how the answer helps"] = new.how_answer_helps
    add(run.run(forbidden_terms_absent, texts, forbidden))
    if any(f.action == "reject" for f in out.findings):
        return out
    candidate = _stored_questions(snapshot, item, proposal_id)
    try:
        plan_questions(snapshot, candidate, at=at, clock=clock)
    except (EditRefused, EditConflict) as error:
        out.findings.append(Finding(EDIT_RULES, _plain(str(error)), proposal_id))
        return out
    out.proposal = candidate
    return out


def _stored_questions(
    snapshot: QuestionsSnapshot, item: QuestionsProposalReply, proposal_id: str
) -> StoredProposal:
    touched = [q for q in item.question_ids if q in {u.id for u in snapshot.questions}]
    units = [u for u in snapshot.questions if u.id in touched]
    return StoredProposal(
        id=proposal_id,
        op=item.op,
        fields=_fields_of(item),
        reason=" ".join(item.reason.split()),
        title="",
        detail="",
        status="pending",
        touched_ids=touched,
        fingerprint=_fingerprint(units, list(snapshot.order)),
    )


def _order_of(snapshot: QuestionsSnapshot) -> list[str]:
    return [u.id for u in gaps_read.ordered_questions(snapshot.questions, snapshot.order)]


def _removable(unit: Unit) -> bool:
    return unit.origin == "manual"


def plan_questions(
    snapshot: QuestionsSnapshot, proposal: StoredProposal, *, at: str, clock: Clock
) -> Plan:
    fields = proposal.fields
    ids = list(live_views.strings(fields, "question_ids") or ())
    units = {u.id: u for u in snapshot.questions}
    order = _order_of(snapshot)
    stored = list(snapshot.questions)
    op = proposal.op
    new_text = fields.get("new_text")
    try:
        if op == "reword" and isinstance(new_text, str):
            changed = findings_edits.edit_question(units[ids[0]], new_text, None, clock)
            return Plan(KIND_QUESTION, stored, _merge(stored, [changed], []), order, order)
        if op == "change_priority" and isinstance(fields.get("new_priority"), str):
            changed = findings_edits.edit_question(
                units[ids[0]], None, str(fields["new_priority"]), clock
            )
            return Plan(KIND_QUESTION, stored, _merge(stored, [changed], []), order, order)
        if op == "merge" and isinstance(new_text, str):
            others = ids[1:]
            if not all(_removable(units[i]) for i in others):
                raise EditConflict(
                    "A recorded question stays in the list, so it cannot be merged away."
                    + NOTHING_CHANGED
                )
            first = units[ids[0]]
            # The merged question may already read as the kept one: then only the others go.
            same = norm(new_text) == norm(first.label)
            changed = first if same else findings_edits.edit_question(first, new_text, None, clock)
            kept = [changed if u.id == ids[0] else u for u in stored if u.id not in others]
            return Plan(KIND_QUESTION, stored, kept, order, [i for i in order if i not in others])
        if op == "split":
            if not _removable(units[ids[0]]):
                raise EditConflict(
                    "A recorded question stays in the list, so it cannot be split."
                    + NOTHING_CHANGED
                )
            raw = fields.get("new_questions")
            assert isinstance(raw, list)
            current = [u for u in stored if u.id != ids[0]]
            made: list[Unit] = []
            for entry in raw:
                assert isinstance(entry, dict)
                made.append(
                    findings_edits.new_question(
                        # Numbered after every stored question, the one split away included, so an
                        # id the conversation already names is not given to another question.
                        [*stored, *made],
                        str(entry["question"]),
                        live_views.text(_extra(units[ids[0]]), "priority"),
                        None,
                        at,
                    )
                )
            position = order.index(ids[0])
            new_order = [*order[:position], *(u.id for u in made), *order[position + 1 :]]
            return Plan(
                KIND_QUESTION, stored, [*current, *made], order, new_order, [u.id for u in made]
            )
        if op == "reorder":
            target = fields.get("new_position")
            assert isinstance(target, int)
            moved = [i for i in order if i != ids[0]]
            index = min(max(target, 1), len(order)) - 1
            new_order = [*moved[:index], ids[0], *moved[index:]]
            if new_order == order:
                raise EditConflict("It is already there." + NOTHING_CHANGED)
            return Plan(KIND_QUESTION, stored, stored, order, new_order)
        if op == "remove":
            if not _removable(units[ids[0]]):
                raise EditConflict(
                    "A recorded question stays in the list. It can be edited and moved."
                    + NOTHING_CHANGED
                )
            return Plan(
                KIND_QUESTION,
                stored,
                [u for u in stored if u.id != ids[0]],
                order,
                [i for i in order if i != ids[0]],
            )
        if op == "add_from_item":
            item_id = fields.get("open_item_id")
            item = next((i for i in snapshot.items if i.id == item_id), None)
            if item is None:
                raise EditConflict("There is no such open item." + NOTHING_CHANGED)
            if item.id in snapshot.made:
                raise EditConflict("That open item is already a question." + NOTHING_CHANGED)
            unit = findings_edits.new_question(
                stored,
                gaps_read.seed_text(item),
                item.chip if item.chip in ("High", "Medium", "Low") else None,
                item.id,
                at,
            )
            return Plan(KIND_QUESTION, stored, [*stored, unit], order, [*order, unit.id], [unit.id])
    except review.ReviewRuleViolation as error:
        raise EditConflict(str(error)) from None
    raise EditRefused("This proposal is not complete." + NOTHING_CHANGED)


def describe_questions(snapshot: QuestionsSnapshot, proposal: StoredProposal) -> tuple[str, str]:
    fields = proposal.fields
    reason = _clean(proposal.reason)
    ids = fields.get("question_ids")
    listed = ", ".join(str(i) for i in ids) if isinstance(ids, list) else ""
    match proposal.op:
        case "reword":
            return f"Reword {listed}: “{_clean(str(fields.get('new_text') or ''))}”", reason
        case "merge":
            return f"Merge {listed} into one: “{_clean(str(fields.get('new_text') or ''))}”", reason
        case "split":
            raw = fields.get("new_questions")
            count = len(raw) if isinstance(raw, list) else 0
            return f"Split {listed} into {count} questions", reason
        case "reorder":
            return f"Move {listed} to position {fields.get('new_position')}", reason
        case "change_priority":
            return f"Set the priority of {listed} to {fields.get('new_priority')}", reason
        case "add_from_item":
            return f"Make {fields.get('open_item_id')} a question", reason
        case "remove":
            return f"Remove {listed}", reason
    return "Change the questions", reason  # pragma: no cover


__all__ = [
    "EDIT_RULES",
    "KIND_CELL",
    "KIND_QUESTION",
    "KIND_ROLE",
    "KIND_RULE",
    "MOVED_ON",
    "NOT_AS_LEFT",
    "NO_LONGER_FITS",
    "QUESTIONS_OPS",
    "ROLES_OPS",
    "Checked",
    "Plan",
    "QuestionsRefineReply",
    "QuestionsSnapshot",
    "RolesRefineReply",
    "RolesSnapshot",
    "check_questions",
    "check_roles",
    "describe_questions",
    "describe_roles",
    "kind_fingerprint",
    "kind_of_roles_op",
    "offer_fingerprint_questions",
    "offer_fingerprint_roles",
    "plan_questions",
    "plan_roles",
    "questions_context",
    "roles_context",
    "touched_roles",
]
