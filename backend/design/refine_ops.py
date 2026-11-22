"""What a Refine proposal on the fit-gap may do, how it is checked, and what Apply writes (M7c;
spec 06
5.3; spec 02 AIS-18, AIS-19; prompt p12.refine_fitgap v1).

The model PROPOSES one change at a time; the scripts VERIFY it here; a person APPLIES it. Pure: the
snapshot goes in, a verdict or a plan comes out; nothing here reads a file, asks a model or writes.

The seven operations (the prompt's): change_disposition, change_gap_type, request_recheck,
reword_requirement, set_must_have, add_question, add_comment. A proposal's fields that its operation
does not use must be null, and a field it needs must be present: anything else is rejected under
`schema_valid`, never repaired (the M6c rule). A proposal can only touch a line inside the scope the
person chose (`targets_within_scope`, AIS-19), and a unit it cites must exist and be a unit of the
target documents.

Rules each proposal is held to, by the same functions the fit-gap run uses:
- change_disposition follows `lines.edit_line` exactly: Unsupported needs a cited target unit,
words of
  it and a negation in it; a fit with no unit is kept as "Added by you"; Not Evidenced cites
  nothing.
- reword_requirement writes the Needed text, and must follow the form of the drafting prompt, add no
  number or name the rules lack and not name the target (`statement_words_trace_to_rules`,
  `scope_scan`).
- set_must_have: Yes needs criteria and trigger words that are words of the rule's own quote.
- add_question only on a line that is Not Evidenced.
- request_recheck needs a hint and makes a NEW classification of that one line when applied (a
  one-line run); it is not an edit and is not undone (the card says so).

Small decisions taken here, each [P]:
- [P] A reword changes the Needed text, not the requirement's own words (the rule's label), because
  the drafting rules (neutral words, nothing added) are the rules of the Needed text.
- [P] The units a request can cite are every unit of the target documents; the context gives the
  model as many as the classification does (`UNITS_BUDGET_CHARS`).
"""

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, JsonValue

from ai.verifiers import forbidden_terms_absent, id_resolves, targets_within_scope
from ai.verifiers.design_fitgap import (
    FitGapClaim,
    evidence_unit_exists_if_present,
    gap_type_matches_disposition,
    not_evidenced_cites_nothing,
    trigger_words_in_unit,
    units_are_target_only_for_dispositions,
    unsupported_has_explicit_quote,
    unsupported_trigger_is_negative,
)
from ai.verifiers.design_requirements import (
    DraftClaim,
    scope_scan,
    statement_words_trace_to_rules,
)
from ai.verifiers.findings import REJECT, Finding
from ai.verifiers.ran import VerifierRun
from ai.verifiers.text import norm
from app.services import review
from design import lines
from design.models import DISPOSITIONS, GAP_TYPES
from design.questions import make_question
from design.refine_store import StoredProposal
from discover.edit_errors import EditConflict, EditRefused
from discover.replies import Flag
from repository.clock import Clock
from repository.models import Unit

OPS: Final = frozenset(
    {
        "change_disposition",
        "change_gap_type",
        "request_recheck",
        "reword_requirement",
        "set_must_have",
        "add_question",
        "add_comment",
    }
)
EDIT_OPS: Final = OPS - {"request_recheck"}
MOVED_ON: Final = (
    "What this proposal touches has changed since it was offered, so it was not applied. "
    "Ask again. Nothing was changed."
)
NO_LONGER_FITS: Final = "This proposal no longer passes its checks. Nothing was changed."
NOT_AS_LEFT: Final = (
    "The lines have changed since this was applied, so it cannot be undone without losing "
    "that change. Nothing was changed."
)
_USED: Final[Mapping[str, frozenset[str]]] = {
    "change_disposition": frozenset(
        {"new_disposition", "new_gap_type", "evidence_unit_ids", "trigger_words"}
    ),
    "change_gap_type": frozenset({"new_gap_type"}),
    "request_recheck": frozenset({"recheck_hint"}),
    "reword_requirement": frozenset({"new_statement"}),
    "set_must_have": frozenset({"must_have"}),
    "add_question": frozenset({"question"}),
    "add_comment": frozenset({"comment"}),
}
_NEEDED: Final[Mapping[str, frozenset[str]]] = {
    "change_disposition": frozenset({"new_disposition"}),
    "change_gap_type": frozenset({"new_gap_type"}),
    "request_recheck": frozenset({"recheck_hint"}),
    "reword_requirement": frozenset({"new_statement"}),
    "set_must_have": frozenset({"must_have"}),
    "add_question": frozenset({"question"}),
    "add_comment": frozenset({"comment"}),
}


class _Reply(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class MustHaveFields(_Reply):
    value: Literal["Yes", "Unsure", "No"]
    criteria: list[str]
    trigger_words: list[str]


class RefineProposal(_Reply):
    op: Literal[
        "change_disposition",
        "change_gap_type",
        "request_recheck",
        "reword_requirement",
        "set_must_have",
        "add_question",
        "add_comment",
    ]
    line_id: str | None
    req_id: str | None
    new_disposition: (
        Literal[
            "Standard Fit", "Configurable", "Local Process Change", "Unsupported", "Not Evidenced"
        ]
        | None
    )
    new_gap_type: (
        Literal["Process", "Compliance or Control", "Feature", "Migration Blocker", "None"] | None
    )
    evidence_unit_ids: list[str]
    trigger_words: list[str]
    recheck_hint: str | None
    new_statement: str | None
    must_have: MustHaveFields | None
    question: str | None
    comment: str | None
    reason: str


class RefineReply(_Reply):
    message: str
    needs_clarification: str | None
    proposals: list[RefineProposal]
    flags: list[Flag]


@dataclass(frozen=True)
class Snapshot:
    """What the checks read: the requirements and their lines, the target units, the rules, the
    questions and the names of the chosen target."""

    requirements: Sequence[Unit]
    target_units: Sequence[Unit]
    rules: Mapping[str, Unit]
    questions: Sequence[Unit]
    role_names: Mapping[str, str]
    target_words: tuple[str, ...] = ()

    @property
    def by_id(self) -> dict[str, Unit]:
        return {unit.id: unit for unit in lines.live(self.requirements)}

    @property
    def quotes(self) -> dict[str, str]:
        return {unit.id: unit.excerpt for unit in self.target_units}


@dataclass(frozen=True)
class Checked:
    proposal: StoredProposal | None
    findings: list[Finding] = field(default_factory=list)


@dataclass(frozen=True)
class Plan:
    """What an Apply writes: the requirements (and the questions, when the change touches them) as
    they will be, as they were, and the ids it created."""

    requirements_before: Sequence[Unit]
    requirements_after: Sequence[Unit]
    questions_before: Sequence[Unit] | None
    questions_after: Sequence[Unit] | None
    created_ids: tuple[str, ...]


# --- fingerprints -------------------------------------------------------------------------------


def fingerprint(units: Sequence[Unit]) -> str:
    payload = json.dumps(
        [unit.to_json() for unit in sorted(units, key=lambda u: u.id)], sort_keys=True
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def state_fingerprint(requirements: Sequence[Unit], questions: Sequence[Unit] | None) -> str:
    return fingerprint([*requirements, *(questions or [])])


def offer_fingerprint(snapshot: Snapshot, proposal: StoredProposal) -> str:
    touched = [u for u in snapshot.requirements if u.id in proposal.touched_ids]
    extra = (
        list(snapshot.questions) if proposal.op in {"add_question", "change_disposition"} else []
    )
    return fingerprint([*touched, *extra])


# --- the context the model is given ---------------------------------------------------------------


def line_context(unit: Unit, snapshot: Snapshot) -> dict[str, JsonValue]:
    gap = lines.fit_gap(unit)
    rule_ids = lines.rule_ids(unit)
    rule = next((snapshot.rules[r] for r in rule_ids if r in snapshot.rules), None)
    return {
        "line_id": lines.fg_id(unit.id),
        "req_id": unit.id,
        "statement": lines.needed_text(unit) or lines.text_of(unit, "description") or unit.label,
        "description": lines.text_of(unit, "description") or unit.label,
        "rules": [
            {"id": r, "statement": snapshot.rules[r].label} for r in rule_ids if r in snapshot.rules
        ],
        "rule_quote": rule.excerpt if rule is not None else None,
        "disposition": gap.get("disposition"),
        "gap_type": gap.get("gap_type"),
        "target_unit_ids": [u for u in lines.strings_of(gap.get("target_unit_ids"))],
        "trigger_words": [w for w in lines.strings_of(gap.get("trigger_words"))],
        "confidence": gap.get("confidence"),
        "must_have": lines.must_have_value(unit),
    }


def context(snapshot: Snapshot, ids: Sequence[str] | None) -> tuple[str, list[str]]:
    """The context JSON (the lines in scope, their rules and every target unit) and the scope
    ids."""
    wanted = None if ids is None else set(ids)
    chosen = [
        u
        for u in lines.live(snapshot.requirements)
        if wanted is None or lines.fg_id(u.id) in wanted
    ]
    units: list[JsonValue] = [
        {
            "id": unit.id,
            "source_id": unit.source_id,
            "location": unit.location,
            "quote": unit.excerpt,
            "kind": "Target",
        }
        for unit in sorted(snapshot.target_units, key=lambda u: (u.source_id, u.location, u.id))
    ]
    from ai.prompt_loader import json_input

    payload: dict[str, JsonValue] = {
        "lines": [line_context(u, snapshot) for u in chosen],
        "target_units": units,
    }
    return json_input(payload), [lines.fg_id(u.id) for u in chosen]


# --- the check ---


def _fields(item: RefineProposal) -> dict[str, JsonValue]:
    data = item.model_dump(mode="json")
    data.pop("reason", None)
    return {k: v for k, v in data.items() if k not in {"op"}}


def _text(value: JsonValue | None) -> str | None:
    return value if isinstance(value, str) else None


def _empty(value: JsonValue) -> bool:
    return value is None or value == [] or value == ""


def ran_over_nothing(run: VerifierRun) -> None:
    """The verifiers the prompt names, recorded as run over nothing: used for a reply with no
    proposal, and for a proposal that was rejected before its operation could be looked at."""
    run.run_over_nothing(
        targets_within_scope,
        id_resolves,
        units_are_target_only_for_dispositions,
        trigger_words_in_unit,
        unsupported_has_explicit_quote,
        statement_words_trace_to_rules,
        evidence_unit_exists_if_present,
    )


def _field_findings(item: RefineProposal, ref: str) -> list[Finding]:
    data = _fields(item)
    used = _USED[item.op] | {"line_id", "req_id"}
    found: list[Finding] = []
    for name in sorted(set(data) - used):
        if not _empty(data[name]):
            found.append(Finding("schema_valid", f"{item.op} does not use {name}", ref))
    for name in sorted(_NEEDED[item.op]):
        if _empty(data.get(name)):
            found.append(Finding("schema_valid", f"{item.op} needs {name}", ref))
    if not (item.reason or "").strip():
        found.append(Finding("schema_valid", "a proposal needs its reason", ref))
    return found


def check(
    snapshot: Snapshot,
    item: RefineProposal,
    proposal_id: str,
    scope: Sequence[str],
    *,
    forbidden: Sequence[str],
    run: VerifierRun,
    at: str,
    clock: Clock,
) -> Checked:
    """Verify one proposal. A proposal with no reject finding is offered as a pending card."""
    findings: list[Finding] = []
    by_id = snapshot.by_id
    req_id = item.req_id or (lines.req_of_fg(item.line_id) if item.line_id else None)
    findings.extend(
        run.run(id_resolves, [(proposal_id, req_id or "")], set(by_id), what="requirement")
    )
    line = lines.fg_id(req_id) if req_id else ""
    findings.extend(
        run.run(
            targets_within_scope,
            [line],
            scope if len(scope) != len(by_id) else [],
            {lines.fg_id(rid): None for rid in by_id},
        )
    )
    findings = [
        Finding(f.verifier, f.reason, proposal_id, f.action) if f.unit_ref in (None, line) else f
        for f in findings
    ]
    findings.extend(_field_findings(item, proposal_id))
    unit = by_id.get(req_id or "")
    if unit is not None and not any(f.action == REJECT for f in findings):
        findings.extend(_op_findings(snapshot, item, unit, proposal_id, forbidden, run))
    else:
        ran_over_nothing(run)  # the other checks have nothing to look at, and the run says so
    # every verifier the prompt names has now run over something for this proposal
    findings.extend(_texts(item, proposal_id, forbidden, run))
    if any(f.action == REJECT for f in findings) or unit is None:
        return Checked(None, findings)
    stored = StoredProposal(
        id=proposal_id,
        op=item.op,
        fields=_fields(item),
        reason=" ".join(item.reason.split()),
        title="",
        detail="",
        status="pending",
        touched_ids=[unit.id],
        fingerprint="",
    )
    stored = stored.model_copy(update={"fingerprint": offer_fingerprint(snapshot, stored)})
    try:
        if item.op in EDIT_OPS:
            plan(snapshot, stored, at=at, clock=clock)
    except (EditRefused, EditConflict) as error:
        findings.append(
            Finding("schema_valid", str(error).replace(" Nothing was changed.", ""), proposal_id)
        )
        return Checked(None, findings)
    return Checked(stored, findings)


def _texts(
    item: RefineProposal, ref: str, forbidden: Sequence[str], run: VerifierRun
) -> list[Finding]:
    texts = {
        f"{ref} {name}": value
        for name, value in (
            ("reason", item.reason),
            ("question", item.question or ""),
            ("comment", item.comment or ""),
            ("statement", item.new_statement or ""),
            ("hint", item.recheck_hint or ""),
        )
        if value
    }
    return list(run.run(forbidden_terms_absent, texts, tuple(forbidden)))


def _claim(unit: Unit, item: RefineProposal, ref: str, disposition: str, gap: str) -> FitGapClaim:
    return FitGapClaim(
        ref=ref,
        req_id=unit.id,
        disposition=disposition,
        gap_type=gap,
        target_unit_ids=item.evidence_unit_ids,
        trigger_words=item.trigger_words,
        question_to_ask=None,
        search_partial=False,
    )


def _op_findings(
    snapshot: Snapshot,
    item: RefineProposal,
    unit: Unit,
    ref: str,
    forbidden: Sequence[str],
    run: VerifierRun,
) -> list[Finding]:
    found: list[Finding] = []
    current = lines.fit_gap(unit)
    all_ids = {u.id for u in snapshot.target_units}
    quotes = snapshot.quotes
    cited = [(ref, item.evidence_unit_ids)]
    is_disposition = item.op == "change_disposition"
    found.extend(
        run.run(
            units_are_target_only_for_dispositions,
            [(ref, item.evidence_unit_ids)] if is_disposition else [],
            all_ids,
        )
    )
    found.extend(run.run(evidence_unit_exists_if_present, cited if is_disposition else [], all_ids))
    disposition = item.new_disposition or _text(current.get("disposition"))
    gap = item.new_gap_type or _text(current.get("gap_type")) or "None"
    claims: list[FitGapClaim] = []
    if is_disposition and disposition:
        gap_for = item.new_gap_type or (
            "None" if disposition in {"Standard Fit", "Configurable", "Not Evidenced"} else gap
        )
        claims = [_claim(unit, item, ref, disposition, gap_for)]
    elif item.op == "change_gap_type" and disposition:
        claims = [_claim(unit, item, ref, disposition, item.new_gap_type or "None")]
    found.extend(run.run(unsupported_has_explicit_quote, claims if is_disposition else []))
    found.extend(run.run(unsupported_trigger_is_negative, claims if is_disposition else [], quotes))
    found.extend(run.run(trigger_words_in_unit, claims if is_disposition else [], quotes))
    found.extend(run.run(gap_type_matches_disposition, claims))
    found.extend(run.run(not_evidenced_cites_nothing, claims if is_disposition else []))
    draft: list[DraftClaim] = []
    if item.op == "reword_requirement" and item.new_statement:
        draft = [DraftClaim(ref, lines.rule_ids(unit), item.new_statement, None)]
    texts = _rule_texts(snapshot, unit)
    found.extend(run.run(statement_words_trace_to_rules, draft, texts))
    found.extend(
        run.run(
            scope_scan,
            {ref: item.new_statement} if draft and item.new_statement else {},
            terms=tuple(forbidden),
            target_words=snapshot.target_words,
        )
    )
    if item.op == "set_must_have" and item.must_have is not None:
        must = item.must_have
        if must.value == "Yes" and not (must.criteria and must.trigger_words):
            found.append(
                Finding("trigger_words_in_unit", "Must-Have Yes needs criteria and words", ref)
            )
        elif must.trigger_words:
            rule_quote = lines.today_text(unit) or ""
            haystack = norm(rule_quote)
            if not all(norm(w) and norm(w) in haystack for w in must.trigger_words):
                found.append(
                    Finding(
                        "trigger_words_in_unit",
                        "a trigger word is not words of the rule's own quote",
                        ref,
                    )
                )
    if item.op == "add_question" and lines.disposition_of(unit) != "Not Evidenced":
        found.append(
            Finding("schema_valid", "a question is added only to a Not Evidenced line", ref)
        )
    return found


def _rule_texts(snapshot: Snapshot, unit: Unit) -> dict[str, str]:
    result: dict[str, str] = {}
    for rule_id in lines.rule_ids(unit):
        rule = snapshot.rules.get(rule_id)
        if rule is None:
            continue
        names = (
            snapshot.role_names.get(a, a) for a in lines.strings_of(lines.extra(rule).get("actors"))
        )
        result[rule_id] = " ".join([rule.label, rule.excerpt, *names])
    return result


# --- the words a card shows, made by code from stored names
# ----------------------------------------


def describe(snapshot: Snapshot, proposal: StoredProposal) -> tuple[str, str]:
    fields = proposal.fields
    line = lines.fg_id(proposal.touched_ids[0]) if proposal.touched_ids else "a line"
    value = fields.get("new_disposition")
    match proposal.op:
        case "change_disposition":
            gap = fields.get("new_gap_type")
            cited = lines.strings_of(fields.get("evidence_unit_ids"))
            return (
                f"Change {line} to {value}",
                (f"Gap type {gap}. " if isinstance(gap, str) else "")
                + (
                    f"Evidence: {', '.join(cited)}."
                    if cited
                    else "No unit is cited: it is kept as added by you."
                ),
            )
        case "change_gap_type":
            return f"Change the gap type of {line} to {fields.get('new_gap_type')}", ""
        case "reword_requirement":
            return f"Reword the Needed text of {line}", str(fields.get("new_statement") or "")
        case "set_must_have":
            must = fields.get("must_have")
            word = must.get("value") if isinstance(must, dict) else None
            return f"Set Must-Have of {line} to {word} (proposed)", ""
        case "add_question":
            return f"Add a question to {line}", str(fields.get("question") or "")
        case "add_comment":
            return f"Comment on {line}", str(fields.get("comment") or "")
        case "request_recheck":
            return (
                f"Classify {line} again",
                f"Hint: {str(fields.get('recheck_hint') or '').strip().rstrip('.')}. "
                "This makes a new classification; it is not undone.",
            )
    return proposal.op, ""


# --- what Apply writes
# --------------------------------------------------------------------------------


def plan(snapshot: Snapshot, proposal: StoredProposal, *, at: str, clock: Clock) -> Plan:
    """The units after the change, from the stored ones. Raises EditRefused or EditConflict with a
    plain sentence (the same rules a person's own edit meets). A recheck has no plan."""
    if proposal.op == "request_recheck":
        raise EditRefused("A recheck is run, not applied as an edit. Nothing was changed.")
    by_id = snapshot.by_id
    unit = by_id.get(proposal.touched_ids[0]) if proposal.touched_ids else None
    if unit is None:
        raise EditConflict(MOVED_ON)
    fields = proposal.fields
    reason = proposal.reason
    questions: Sequence[Unit] | None = None
    created: tuple[str, ...] = ()
    changed: Unit
    new_questions: list[Unit] | None = None
    match proposal.op:
        case "change_disposition" | "change_gap_type":
            cited = lines.strings_of(fields.get("evidence_unit_ids"))
            words = lines.strings_of(fields.get("trigger_words"))
            disposition = fields.get("new_disposition")
            gap = fields.get("new_gap_type")
            changed, needs_question = lines.edit_line(
                unit,
                lines.LineEdit(
                    reason=reason,
                    disposition=disposition if isinstance(disposition, str) else None,
                    gap_type=gap if isinstance(gap, str) else None,
                    cite_unit_ids=cited if proposal.op == "change_disposition" else None,
                    trigger_words=words if proposal.op == "change_disposition" else None,
                ),
                snapshot.quotes,
                clock=clock,
            )
            if needs_question:
                changed = lines.with_fit_gap(
                    changed,
                    {**lines.fit_gap(changed), "question_to_ask": lines.default_question(changed)},
                )
            if proposal.op == "change_disposition":
                questions = snapshot.questions
                kept = [q for q in questions if (q.model_extra or {}).get("req_id") != unit.id]
                if lines.disposition_of(changed) == "Not Evidenced":
                    text = lines.fit_gap_text(changed, "question_to_ask") or lines.default_question(
                        changed
                    )
                    mine = [q for q in questions if (q.model_extra or {}).get("req_id") == unit.id]
                    new_questions = (
                        list(questions)
                        if mine
                        else [*kept, make_question(kept, changed, text, at, "refine")]
                    )
                else:
                    new_questions = kept
        case "reword_requirement":
            text = " ".join(str(fields.get("new_statement") or "").split())
            changed = review.edit(
                unit,
                {
                    "needed": {
                        "text": text,
                        "run_id": None,
                        "prompt": "p12.refine_fitgap",
                        "at": at,
                    },
                    "edited": True,
                },
                reason,
                clock=clock,
            )
        case "set_must_have":
            must = fields.get("must_have")
            data = must if isinstance(must, dict) else {}
            value = data.get("value")
            wanted = "proposed_yes" if value == "Yes" else "proposed_no" if value == "No" else None
            detail = {
                "rule_value": value,
                "criteria": data.get("criteria"),
                "trigger_words": data.get("trigger_words"),
                "status": "proposed",
            }
            changed = review.edit(
                unit,
                {"must_have": wanted, "must_have_detail": detail, "edited": True},
                reason,
                clock=clock,
            )
        case "add_comment":
            changed = review.comment(unit, str(fields.get("comment") or ""), clock=clock)
        case "add_question":
            text = " ".join(str(fields.get("question") or "").split())
            existing = list(snapshot.questions)
            made = make_question(existing, unit, text, at, "refine")
            new_questions = [*existing, made]
            questions = existing
            created = (made.id,)
            changed = unit
        case _:
            raise EditRefused("This operation is not available. Nothing was changed.")
    after = [changed if u.id == unit.id else u for u in snapshot.requirements]
    return Plan(
        requirements_before=list(snapshot.requirements),
        requirements_after=after,
        questions_before=None if new_questions is None else list(questions or []),
        questions_after=new_questions,
        created_ids=created,
    )


_ = (DISPOSITIONS, GAP_TYPES)

__all__ = [
    "EDIT_OPS",
    "MOVED_ON",
    "NOT_AS_LEFT",
    "NO_LONGER_FITS",
    "OPS",
    "Checked",
    "Plan",
    "RefineReply",
    "Snapshot",
    "check",
    "context",
    "describe",
    "fingerprint",
    "offer_fingerprint",
    "plan",
    "ran_over_nothing",
    "state_fingerprint",
]
