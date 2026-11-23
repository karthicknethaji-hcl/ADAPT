"""Roles and RACI, read from stored units (M6a; spec 05 DIS-20 to DIS-27, DIS-43, DIS-44; 5.2).

Pure: it takes the stored units and records and returns the views of `findings_schemas`. It reads
the
reference initiative's loaded data and, with the same shapes, what the extraction run (M6b) will
store
for a live initiative. It never writes. Nothing is asked of a model: every count, flag and status
here
is computed by code (spec 02 4.2, "computed, not asked").

Rules, each tested:
- A letter is one stored `raci_cell` unit. A rejected letter (by a person or a verifier) stays on
  file
  and stops counting (FND-11).
- A row is flagged No Role (no letter at all), No A (letters but no Accountable role) or Joint A
  (two
  or more roles are Accountable). The coverage sentence counts rows, never percentages (DIS-22).
- A row needs review when it is flagged and no person has marked it reviewed, or when it holds an
  Inferred letter with Low confidence that no person has reviewed (5.2).
- A role's status is computed: named in Frame and found in the documents, named in Frame and not
  found,
  or found in the documents. Frame names are matched on exact text only [P].

Small decisions taken here, each [P] (a proposal, not agreed):
- [P] A "Joint A" row is a matrix flag only: no conflict item is made from it (Nethaji, 22 Nov
  2026).
- [P] Cells with no letter are not sent; the screen draws the empty cell and the "+" itself.
- [P] A rule's Must-Have value is shown as the stored word and its status stays "proposed" (DIS-43).
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Final, Literal

from pydantic import JsonValue

from discover import bulk_review, live_views
from discover.findings_schemas import (
    CellOut,
    ConflictOut,
    CoverageNumbers,
    EvidenceLine,
    Letter,
    LetterKind,
    LetterOut,
    RoleCounts,
    RoleDetails,
    RoleDetailsRow,
    RoleOut,
    RowFlag,
    RowOut,
    RuleOut,
)
from discover.views import NOT_RECORDED
from repository.models import Unit

LETTERS: Final[tuple[Letter, ...]] = ("R", "A", "C", "I")
MEANING: Final = {"R": "Responsible", "A": "Accountable", "C": "Consulted", "I": "Informed"}
KIND_CELL: Final = "raci_cell"
KIND_ROLE: Final = "role"
KIND_RESPONSIBILITY: Final = "responsibility"
KIND_AUTHORITY: Final = "authority"
KIND_RULE: Final = "rule"
KIND_CONFLICT: Final = "role_conflict"
ROWS_RECORD: Final = "raci_rows"
VERIFY_EXTERNALLY: Final = "verify_externally"
#: The Roles tab's plain wording for the row kinds the record holds.
CONTROL_PATH_KIND: Final = "cp"

StatusKind = Literal["framed_found", "framed_not_found", "documents"]


@dataclass(frozen=True, slots=True)
class RolesInputs:
    reference: bool
    roles: Sequence[Unit]
    responsibilities: Sequence[Unit]
    authorities: Sequence[Unit]
    cells: Sequence[Unit]
    rules: Sequence[Unit]
    conflicts: Sequence[Unit]
    #: The `raci_rows` record as stored, or None when nothing was extracted.
    rows: JsonValue | None
    #: Row ids a person marked reviewed.
    reviewed_rows: frozenset[str]
    #: Rule id to the id of the requirement made from it (DIS-28).
    requirements: Mapping[str, str]
    #: The audience names Frame holds, lower-cased (exact-text matching only).
    framed_names: frozenset[str]
    #: Ids of the open items that are already workshop questions.
    question_item_ids: frozenset[str]
    #: Conflict id to its open item id.
    conflict_items: Mapping[str, str]
    #: The evidence units by id, to tell whether a page check is still waited for (BRV-02).
    evidence: Mapping[str, Unit] = field(default_factory=dict)


# --- small readers --------------------------------------------------------------------------------


def _extra(unit: Unit) -> Mapping[str, JsonValue]:
    return live_views.extra_of(unit)


def _text(unit: Unit, key: str) -> str | None:
    return live_views.text(_extra(unit), key)


def _strings(unit: Unit, key: str) -> list[str]:
    return list(live_views.strings(_extra(unit), key) or ())


def is_counted(unit: Unit) -> bool:
    return unit.review != "rejected" and unit.verification != "rejected"


def foot(source_id: str, location: str) -> str | None:
    """ "S1, page 6" as recorded, or None when no source is recorded."""
    if not source_id.strip():
        return None
    return f"{source_id}, {location}" if location.strip() else source_id


def _kind_of(unit: Unit) -> LetterKind:
    if unit.basis == "Added by you":
        return "added"
    return "inferred" if unit.basis == "Inferred" else "stated"


def _letter(unit: Unit) -> LetterOut | None:
    value = _text(unit, "letter")
    if value not in LETTERS:
        return None
    letter: Letter = "R" if value == "R" else "A" if value == "A" else "C" if value == "C" else "I"
    return LetterOut(
        unit_id=unit.id,
        letter=letter,
        meaning=MEANING[letter],
        kind=_kind_of(unit),
        basis="Added by You" if unit.basis == "Added by you" else unit.basis,
        confidence=unit.confidence,
        review=unit.review,
        quote=unit.excerpt or None,
        source_id=unit.source_id,
        location=unit.location,
        verb=_text(unit, "verb"),
        note=_text(unit, "note"),
        rejected=not is_counted(unit),
    )


def _first_edit_reason(units: Sequence[Unit]) -> str | None:
    for unit in units:
        reason = _text(unit, "added_reason")
        if reason:
            return reason
        for entry in reversed(unit.history):
            if entry.action in ("edit", "reject") and entry.note:
                return entry.note
    return None


def _comments(units: Sequence[Unit]) -> list[str]:
    found: list[tuple[str, str]] = []
    for unit in units:
        found.extend(
            (entry.at, entry.note)
            for entry in unit.history
            if entry.action == "comment" and entry.note
        )
    return [text for _, text in sorted(found)]


# --- a cell ---------------------------------------------------------------------------------------


def _cell_review(
    units: Sequence[Unit],
) -> tuple[Literal["not_reviewed", "accepted", "edited", "rejected"], str]:
    kept = [unit for unit in units if is_counted(unit)]
    if not units:
        return "not_reviewed", "Nothing Stated"
    if not kept:
        return "rejected", "Rejected"
    changed = any(unit.origin == "manual" or unit.review == "edited" for unit in units) or any(
        unit.review == "rejected" for unit in units
    )
    if changed:
        return "edited", "Edited"
    if all(unit.review == "accepted" for unit in kept):
        return "accepted", "Accepted"
    return "not_reviewed", "Not Reviewed"


def _low_inferred(unit: Unit) -> bool:
    return is_counted(unit) and unit.basis == "Inferred" and unit.confidence == "Low"


def build_cell(row_id: str, role_id: str, units: Sequence[Unit]) -> CellOut:
    letters = [item for item in (_letter(unit) for unit in units) if item is not None]
    order: dict[str, int] = {letter: index for index, letter in enumerate(LETTERS)}
    letters.sort(key=lambda item: (order[item.letter], item.unit_id))
    review, label = _cell_review(units)
    needs = any(_low_inferred(unit) and unit.review == "not_reviewed" for unit in units)
    if review == "not_reviewed" and not needs and any(is_counted(unit) for unit in units):
        label = "No Issues Found"
    original = ", ".join(
        sorted(
            (item.letter for item in letters if _unit_is_original(units, item.unit_id)),
            key=lambda letter: order[letter],
        )
    )
    changed = any(unit.origin == "manual" or unit.review == "rejected" for unit in units)
    return CellOut(
        row_id=row_id,
        role_id=role_id,
        letters=letters,
        review=review,
        review_label=label,
        needs_review=needs,
        comments=_comments(units),
        original=(original or "no assignment") if changed else None,
        edit_reason=_first_edit_reason(units) if changed else None,
        can_accept=any(
            unit.verification != "rejected" and unit.review != "accepted" for unit in units
        ),
        can_reject=any(is_counted(unit) for unit in units),
        can_reset=any(unit.review != "not_reviewed" for unit in units),
    )


def _unit_is_original(units: Sequence[Unit], unit_id: str) -> bool:
    return any(unit.id == unit_id and unit.origin != "manual" for unit in units)


# --- rows -----------------------------------------------------------------------------------------


def _row_flags(cells: Sequence[CellOut]) -> list[RowFlag]:
    kept = [(cell.role_id, item) for cell in cells for item in cell.letters if not item.rejected]
    if not kept:
        return ["No Role"]
    accountable = {role for role, item in kept if item.letter == "A"}
    if not accountable:
        return ["No A"]
    if len(accountable) > 1:
        return ["Joint A"]
    return []


def row_records(rows: JsonValue | None) -> list[Mapping[str, JsonValue]]:
    if not isinstance(rows, list):
        return []
    return [item for item in rows if isinstance(item, dict)]


def _grouped_cells(cells: Sequence[Unit]) -> dict[tuple[str, str], list[Unit]]:
    grouped: dict[tuple[str, str], list[Unit]] = {}
    for unit in cells:
        row_id, role_id = _text(unit, "row_id"), _text(unit, "role_id")
        if row_id is None or role_id is None:
            continue
        grouped.setdefault((row_id, role_id), []).append(unit)
    return grouped


def build_rows(inputs: RolesInputs) -> list[RowOut]:
    grouped = _grouped_cells(inputs.cells)
    rows: list[RowOut] = []
    for record in row_records(inputs.rows):
        row_id = record.get("id")
        if not isinstance(row_id, str):
            continue
        roles = sorted({role for (rid, role) in grouped if rid == row_id})
        cells = [build_cell(row_id, role, grouped[(row_id, role)]) for role in roles]
        flags = _row_flags(cells)
        reviewed = row_id in inputs.reviewed_rows
        low = any(cell.needs_review for cell in cells)
        step = record.get("step")
        variant = record.get("pt")
        label = record.get("label")
        kind = record.get("kind")
        first = next(
            (
                u
                for cell in roles
                for u in grouped[(row_id, cell)]
                if u.source_id and is_counted(u) and u.origin != "manual"
            ),
            None,
        )
        rows.append(
            RowOut(
                id=row_id,
                step_id=step
                if isinstance(step, str) and step and kind != CONTROL_PATH_KIND
                else None,
                variant=variant if isinstance(variant, str) and variant else None,
                label=label if isinstance(label, str) and label else NOT_RECORDED,
                foot=foot(first.source_id, first.location) if first else None,
                kind="control_path" if kind == CONTROL_PATH_KIND else "step",
                flags=flags,
                needs_review=(bool(flags) and not reviewed) or low,
                reviewed_by_you=reviewed,
                cells=cells,
            )
        )
    return rows


def coverage(rows: Sequence[RowOut]) -> CoverageNumbers:
    """Counts of rows by how many Accountable roles they have (DIS-22)."""
    no_role = sum(1 for row in rows if "No Role" in row.flags)
    no_a = sum(1 for row in rows if "No A" in row.flags)
    joint = sum(1 for row in rows if "Joint A" in row.flags)
    total = len(rows)
    one = total - no_role - no_a - joint
    has = "has" if joint == 1 else "have"
    nones = "has" if no_a == 1 else "have"
    names = "names" if no_role == 1 else "name"
    sentence = (
        f"{one} of {total} rows have one Accountable role, {joint} {has} two, "
        f"{no_a} {nones} none, and {no_role} {names} no role."
    )
    return CoverageNumbers(
        total=total, one=one, joint=joint, no_a=no_a, no_role=no_role, sentence=sentence
    )


# --- roles ----------------------------------------------------------------------------------------


def _counts(role_id: str, rows: Sequence[RowOut]) -> RoleCounts:
    tally = {letter: 0 for letter in LETTERS}
    for row in rows:
        for cell in row.cells:
            if cell.role_id != role_id:
                continue
            for item in cell.letters:
                if not item.rejected:
                    tally[item.letter] += 1
    return RoleCounts(r=tally["R"], a=tally["A"], c=tally["C"], i=tally["I"])


def _role_rules(role_id: str, rules: Sequence[Unit]) -> list[Unit]:
    return [rule for rule in rules if role_id in _strings(rule, "actors")]


def _status(inputs: RolesInputs, role: Unit, counts: RoleCounts) -> tuple[str, StatusKind, str]:
    in_documents = (
        counts.r + counts.a + counts.c + counts.i > 0
        or any(_text(u, "role_id") == role.id for u in inputs.responsibilities)
        or any(_text(u, "role_id") == role.id for u in inputs.authorities)
        or bool(_role_rules(role.id, inputs.rules))
    )
    if role.label.strip().casefold() in inputs.framed_names:
        if in_documents:
            return (
                "Named in Frame, Confirmed",
                "framed_found",
                "Named in Frame as an audience, and found in your documents.",
            )
        return (
            "Named in Frame, Not Found in Documents",
            "framed_not_found",
            "Named in Frame as an audience, and not found in your documents.",
        )
    return "Found in Documents", "documents", "Found in your documents. It is not named in Frame."


@dataclass(frozen=True, slots=True)
class ReviewView:
    review: Literal["not_reviewed", "accepted", "edited", "rejected"]
    label: str
    can_review: bool
    can_reset: bool


def review_view(unit: Unit, evidence: Mapping[str, Unit]) -> ReviewView:
    """The person's review of a role or a rule, in the words of the Review column (BRV-10)."""
    waiting = bulk_review.still_waits_for_a_page_check(unit, evidence)
    failed = unit.verification == "rejected"
    if unit.review == "accepted":
        label = "Reviewed"
    elif unit.review == "edited":
        label = "Edited"
    elif unit.review == "rejected" or failed:
        label = "Rejected"
    elif waiting:
        label = "Waiting for Page Check"
    else:
        label = "Not Reviewed"
    return ReviewView(
        review=unit.review,
        label=label,
        can_review=unit.review == "not_reviewed" and not failed and not waiting,
        can_reset=unit.review == "accepted",
    )


def build_roles(inputs: RolesInputs, rows: Sequence[RowOut]) -> list[RoleOut]:
    roles: list[RoleOut] = []
    for unit in sorted(inputs.roles, key=lambda item: item.id):
        counts = _counts(unit.id, rows)
        status, kind, _ = _status(inputs, unit, counts)
        seen = review_view(unit, inputs.evidence)
        roles.append(
            RoleOut(
                id=unit.id,
                name=unit.label,
                tier=_text(unit, "tier"),
                counts=counts,
                responsibilities=sum(
                    1 for item in inputs.responsibilities if _text(item, "role_id") == unit.id
                ),
                rules=len(_role_rules(unit.id, inputs.rules)),
                status=status,
                status_kind=kind,
                review=seen.review,
                review_label=seen.label,
                can_review=seen.can_review,
                can_reset_review=seen.can_reset,
            )
        )
    return roles


def role_details(inputs: RolesInputs, rows: Sequence[RowOut], role_id: str) -> RoleDetails | None:
    unit = next((item for item in inputs.roles if item.id == role_id), None)
    if unit is None:
        return None
    counts = _counts(role_id, rows)
    status, kind, note = _status(inputs, unit, counts)
    involvement: list[RoleDetailsRow] = []
    for row in rows:
        letters = ", ".join(
            item.letter
            for cell in row.cells
            if cell.role_id == role_id
            for item in cell.letters
            if not item.rejected
        )
        if letters:
            involvement.append(
                RoleDetailsRow(row_id=row.id, step_id=row.step_id, label=row.label, letters=letters)
            )
    responsibilities = [
        EvidenceLine(
            text=item.label, foot=foot(item.source_id, item.location) or item.location or None
        )
        for item in sorted(inputs.responsibilities, key=lambda u: u.id)
        if _text(item, "role_id") == role_id
    ]
    authority = [
        EvidenceLine(text=item.label, foot=foot(item.source_id, item.location))
        for item in sorted(inputs.authorities, key=lambda u: u.id)
        if _text(item, "role_id") == role_id
    ]
    no_evidence = not involvement and not responsibilities and not authority
    return RoleDetails(
        id=unit.id,
        name=unit.label,
        tier=_text(unit, "tier"),
        status=status,
        status_kind=kind,
        status_note=note,
        counts=counts,
        involvement=involvement,
        responsibilities=responsibilities,
        authority=authority,
        rules=[rule.id for rule in _role_rules(role_id, inputs.rules)],
        question="Is this role involved in the process, and where is it written down?"
        if no_evidence
        else None,
    )


# --- rules and conflicts --------------------------------------------------------------------------


def _must_have(unit: Unit) -> dict[str, JsonValue]:
    raw = _extra(unit).get("must_have")
    return raw if isinstance(raw, dict) else {}


def build_rules(inputs: RolesInputs) -> list[RuleOut]:
    rules: list[RuleOut] = []
    for unit in sorted(inputs.rules, key=lambda item: item.id):
        must = _must_have(unit)
        value, status = must.get("value"), must.get("status")
        criteria, words = must.get("criteria"), must.get("trigger_words")
        seen = review_view(unit, inputs.evidence)
        rules.append(
            RuleOut(
                id=unit.id,
                rule_type=_text(unit, "rule_type") or NOT_RECORDED,
                statement=unit.label,
                roles=_strings(unit, "actors"),
                variants=_strings(unit, "variants"),
                source_id=unit.source_id,
                location=unit.location,
                foot=foot(unit.source_id, unit.location),
                verify_externally=VERIFY_EXTERNALLY in unit.flags,
                must_have=value if isinstance(value, str) else None,
                must_have_status=status if isinstance(status, str) else None,
                criteria=[c for c in criteria if isinstance(c, str)]
                if isinstance(criteria, list)
                else None,
                trigger_words=[w for w in words if isinstance(w, str)]
                if isinstance(words, list)
                else None,
                basis=unit.basis,
                requirement_id=inputs.requirements.get(unit.id),
                review=seen.review,
                review_label=seen.label,
                can_review=seen.can_review,
                can_reset_review=seen.can_reset,
            )
        )
    return rules


def _statements(unit: Unit) -> list[str]:
    raw = _extra(unit).get("statements")
    if not isinstance(raw, list):
        return []
    quotes = [item.get("quote") for item in raw if isinstance(item, dict)]
    return [quote for quote in quotes if isinstance(quote, str) and quote]


def build_conflicts(inputs: RolesInputs) -> list[ConflictOut]:
    conflicts: list[ConflictOut] = []
    for unit in sorted(inputs.conflicts, key=lambda item: item.id):
        item_id = inputs.conflict_items.get(unit.id)
        interpretation = _text(unit, "interpretation")
        conflicts.append(
            ConflictOut(
                id=unit.id,
                topic=_text(unit, "topic") or unit.label,
                roles=_strings(unit, "roles"),
                variants=_strings(unit, "variants"),
                says=_statements(unit),
                interpretation=interpretation,
                source_id=unit.source_id,
                location=unit.location,
                item_id=item_id,
                in_questions=item_id in inputs.question_item_ids if item_id else False,
            )
        )
    return conflicts


def rule_types(rules: Sequence[RuleOut]) -> list[str]:
    return sorted({rule.rule_type for rule in rules})
