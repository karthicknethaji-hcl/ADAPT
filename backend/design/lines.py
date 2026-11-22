"""The requirement and its fit-gap line: reading the stored shape and the rules of a person's change
(spec 06 DSV-14, DSV-15, DSV-16; spec 01 FND-11). Pure: units in, units out; no file, no clock of
its
own, no model.

A requirement is a `requirement` unit that M6's "Send to requirements" made from a rule (one rule is
one requirement, Q2). Its fit-gap line is the `fit_gap` field of the same unit, so a line never
exists without its requirement and deleting one removes both (DSV-15). The line's id is the
requirement's number: REQ-002 has FG-002.

Rules, each tested:
- A change needs a reason, and the original values stay in the unit's history (the review rule).
- Unsupported is saved only with a cited target unit and words that verify: they are in the unit and
  the unit says, in so many words, that the target cannot or does not do it (DSV-10).
- A fit (Standard Fit, Configurable, Local Process Change) with no unit behind it is kept, as "Added
  by you", with its evidence "Not recorded" (spec 06 5.4 against the p12 prompt: only Unsupported
  must have a quote).
- Not Evidenced cites nothing and carries a question (DSV-22).
- Delete keeps the unit as a hidden tombstone with its history, so the id is never used again
  (G18), and frees its rule to be sent again.
- A frozen version refuses every change (DSV-19); that rule is the service's.
"""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Final

from pydantic import JsonValue

from ai.verifiers import norm
from ai.verifiers.design_fitgap import (
    FitGapClaim,
    gap_type_matches_disposition,
    not_evidenced_cites_nothing,
    trigger_words_in_unit,
    unsupported_has_explicit_quote,
    unsupported_trigger_is_negative,
)
from app.services import review
from design.models import (
    CITING_DISPOSITIONS,
    DISPOSITIONS,
    GAP_TYPES,
    NOT_RECORDED,
)
from discover.edit_errors import EditConflict, EditRefused
from repository.clock import Clock, utc_now
from repository.models import Unit

REQ_ID: Final = re.compile(r"REQ-(?P<number>[0-9]+)")
MUST_HAVE_WORDS: Final = {
    "proposed_yes": "Yes (proposed)",
    "proposed_no": "No (proposed)",
}
MUST_HAVE_CHOICES: Final = {"yes": "proposed_yes", "no": "proposed_no", "not_recorded": None}
MAX_REASON_CHARS: Final = 2000
MAX_TEXT_CHARS: Final = 5000
NO_REASON: Final = "A reason is required. Nothing was changed."
NOTHING_CHANGED: Final = "Nothing would change. Nothing was changed."


def extra(unit: Unit) -> Mapping[str, JsonValue]:
    return unit.model_extra or {}


def fg_id(req_id: str) -> str:
    """FG-002 for REQ-002: the line takes the requirement's number."""
    match = REQ_ID.fullmatch(req_id)
    return f"FG-{match['number']}" if match else f"FG-{req_id}"


def req_of_fg(line_id: str) -> str:
    match = re.fullmatch(r"FG-(?P<number>[0-9]+)", line_id)
    return f"REQ-{match['number']}" if match else line_id


def is_live(unit: Unit) -> bool:
    """A requirement that was not deleted (a deleted one stays as a hidden tombstone)."""
    return extra(unit).get("deleted") is not True


def live(units: Sequence[Unit]) -> list[Unit]:
    return sorted((unit for unit in units if is_live(unit)), key=lambda unit: unit.id)


def fit_gap(unit: Unit) -> dict[str, JsonValue]:
    raw = extra(unit).get("fit_gap")
    return dict(raw) if isinstance(raw, dict) else {"disposition": None}


def fit_gap_text(unit: Unit, name: str) -> str | None:
    value = fit_gap(unit).get(name)
    return value if isinstance(value, str) and value.strip() else None


def disposition_of(unit: Unit) -> str | None:
    value = fit_gap(unit).get("disposition")
    return value if isinstance(value, str) and value in DISPOSITIONS else None


def text_of(unit: Unit, name: str) -> str | None:
    value = extra(unit).get(name)
    return value if isinstance(value, str) and value.strip() else None


def strings_of(values: JsonValue | None) -> list[str]:
    return [item for item in values if isinstance(item, str)] if isinstance(values, list) else []


def rule_ids(unit: Unit) -> list[str]:
    ids: list[str] = []
    sources = extra(unit).get("sources")
    for source in sources if isinstance(sources, list) else []:
        if isinstance(source, dict) and source.get("kind") == "rule":
            value = source.get("id")
            if isinstance(value, str):
                ids.append(value)
    return ids


def must_have_value(unit: Unit) -> str | None:
    value = extra(unit).get("must_have")
    return value if value in MUST_HAVE_WORDS else None


def is_must_have(unit: Unit) -> bool:
    """A requirement the rule flagged Must-Have: "proposed" until the client defines the term."""
    return must_have_value(unit) == "proposed_yes"


# --- the fit-gap line as the model or the product makes it --------------------------------------


def line_record(
    *,
    disposition: str,
    gap_type: str,
    gap_reason: str | None,
    target_unit_ids: Sequence[str],
    trigger_words: Sequence[str],
    reading: str | None,
    local_change: str | None,
    question_to_ask: str | None,
    search_partial: bool,
    basis: str,
    confidence: str,
    provenance: str,
    verification: str,
    run_id: str | None,
    at: str,
    rejected_reason: str | None = None,
    proposed_disposition: str | None = None,
) -> dict[str, JsonValue]:
    """The stored `fit_gap` of a requirement. Every field a model did not give is None, shown as
    "Not recorded" (non-negotiable 1)."""
    return {
        "disposition": disposition,
        "gap_type": gap_type,
        "gap_reason": gap_reason,
        "target_unit_ids": list(target_unit_ids),
        "trigger_words": list(trigger_words),
        "reading": reading,
        "local_change": local_change,
        "question_to_ask": question_to_ask,
        "search_partial": search_partial,
        "basis": basis,
        "confidence": confidence,
        "provenance": provenance,
        "verification": verification,
        "run_id": run_id,
        "at": at,
        "rejected_reason": rejected_reason,
        "proposed_disposition": proposed_disposition,
    }


def with_fit_gap(unit: Unit, record: Mapping[str, JsonValue]) -> Unit:
    """The unit with a new fit-gap line written by a run (not a person's edit: no history entry)."""
    data = unit.to_json()
    data["fit_gap"] = dict(record)
    return Unit.from_json(data)


def with_needed(unit: Unit, text: str, *, run_id: str, prompt: str, at: str) -> Unit:
    """The unit with the neutral text `p10.draft_requirements` wrote (DSV-21), kept with where it
    came
    from. It is the model's words, never the rule's."""
    data = unit.to_json()
    data["needed"] = {"text": text, "run_id": run_id, "prompt": prompt, "at": at}
    return Unit.from_json(data)


def needed_text(unit: Unit) -> str | None:
    raw = extra(unit).get("needed")
    if isinstance(raw, dict):
        value = raw.get("text")
        if isinstance(value, str) and value.strip():
            return value
    return None


def today_text(unit: Unit) -> str | None:
    """The rule's exact words from the source (DSV-21), or None ("Not recorded")."""
    return unit.excerpt if unit.excerpt.strip() else None


# --- a person's change --------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class LineEdit:
    reason: str
    disposition: str | None = None
    gap_type: str | None = None
    must_have: str | None = None
    description: str | None = None
    cite_unit_ids: Sequence[str] | None = None
    trigger_words: Sequence[str] | None = None


def _claim(
    unit: Unit,
    disposition: str,
    gap_type: str,
    cited: Sequence[str],
    words: Sequence[str],
    question: str | None,
) -> FitGapClaim:
    return FitGapClaim(
        ref=unit.id,
        req_id=unit.id,
        disposition=disposition,
        gap_type=gap_type,
        target_unit_ids=list(cited),
        trigger_words=list(words),
        question_to_ask=question,
        search_partial=False,
    )


def default_question(unit: Unit) -> str:
    """The question a Not Evidenced line adds when the model gave none: the requirement's own words,
    asked of the client or the vendor. Nothing is invented."""
    words = " ".join(unit.label.split())
    return f"What do the target documents say about: {words}?"


def _check_enumerations(edit: LineEdit) -> None:
    if edit.disposition is not None and edit.disposition not in DISPOSITIONS:
        raise EditRefused(
            "The disposition is one of " + ", ".join(DISPOSITIONS) + ". " + NOTHING_CHANGED
        )
    if edit.gap_type is not None and edit.gap_type not in GAP_TYPES:
        raise EditRefused("The gap type is one of " + ", ".join(GAP_TYPES) + ". " + NOTHING_CHANGED)
    if edit.must_have is not None and edit.must_have not in MUST_HAVE_CHOICES:
        raise EditRefused(
            "Must-Have is Yes (proposed), No (proposed) or Not recorded. " + NOTHING_CHANGED
        )


def edit_line(
    unit: Unit,
    edit: LineEdit,
    target_quotes: Mapping[str, str],
    *,
    clock: Clock = utc_now,
) -> tuple[Unit, bool]:
    """Apply a person's change to a requirement and its line. Returns the new unit and whether the
    line is now Not Evidenced with no question yet (the service adds the question). Raises
    EditRefused with a plain reason; the unit is not changed then."""
    reason = edit.reason.strip()
    if not reason:
        raise EditRefused(NO_REASON)
    if len(reason) > MAX_REASON_CHARS:
        raise EditRefused(
            f"The reason is longer than {MAX_REASON_CHARS} characters. " + NOTHING_CHANGED
        )
    _check_enumerations(edit)
    current = fit_gap(unit)
    changes: dict[str, JsonValue] = {}

    if edit.description is not None:
        words = " ".join(edit.description.split())
        if not words:
            raise EditRefused("The requirement needs its words. " + NOTHING_CHANGED)
        if len(words) > MAX_TEXT_CHARS:
            raise EditRefused(
                f"The requirement is longer than {MAX_TEXT_CHARS} characters. " + NOTHING_CHANGED
            )
        if words != (text_of(unit, "description") or ""):
            changes["description"] = words

    if edit.must_have is not None:
        wanted = MUST_HAVE_CHOICES[edit.must_have]
        if wanted != must_have_value(unit):
            changes["must_have"] = wanted

    new_line = _new_line(unit, edit, current, target_quotes, clock)
    if new_line is not None:
        changes["fit_gap"] = new_line
    if not changes:
        raise EditConflict(NOTHING_CHANGED)
    changes["edited"] = True
    changed = review.edit(unit, changes, reason, clock=clock)
    needs_question = (
        new_line is not None
        and new_line.get("disposition") == "Not Evidenced"
        and not isinstance(new_line.get("question_to_ask"), str)
    )
    return changed, needs_question


def _new_line(
    unit: Unit,
    edit: LineEdit,
    current: Mapping[str, JsonValue],
    target_quotes: Mapping[str, str],
    clock: Clock,
) -> dict[str, JsonValue] | None:
    asked = (
        edit.disposition is not None
        or edit.gap_type is not None
        or edit.cite_unit_ids is not None
        or edit.trigger_words is not None
    )
    if not asked:
        return None
    before = current.get("disposition")
    disposition = edit.disposition or (before if isinstance(before, str) else None)
    if disposition is None:
        raise EditRefused("Choose a disposition first. " + NOTHING_CHANGED)
    moved = disposition != before
    was_gap = current.get("gap_type")
    gap_type = edit.gap_type or (
        "None"
        if moved and disposition in {"Standard Fit", "Configurable", "Not Evidenced"}
        else (was_gap if isinstance(was_gap, str) else None)
    )
    if gap_type is None or (
        gap_type == "None" and disposition in {"Local Process Change", "Unsupported"}
    ):
        raise EditRefused(f"Choose a gap type for {disposition}. " + NOTHING_CHANGED)
    cited = (
        list(edit.cite_unit_ids)
        if edit.cite_unit_ids is not None
        else strings_of(current.get("target_unit_ids"))
        if not moved or disposition in CITING_DISPOSITIONS
        else []
    )
    words = (
        list(edit.trigger_words)
        if edit.trigger_words is not None
        else strings_of(current.get("trigger_words"))
        if cited
        else []
    )
    if disposition == "Not Evidenced":
        cited, words = [], []
    unknown = [unit_id for unit_id in cited if unit_id not in target_quotes]
    if unknown:
        raise EditRefused("A cited unit is not from the target documents. " + NOTHING_CHANGED)
    claim = _claim(unit, disposition, gap_type, cited, words, None)
    problems = [
        *gap_type_matches_disposition([claim]),
        *not_evidenced_cites_nothing([claim]),
        *unsupported_has_explicit_quote([claim]),
        *trigger_words_in_unit([claim], target_quotes),
        *unsupported_trigger_is_negative([claim], target_quotes),
    ]
    if problems:
        raise EditRefused(_problem_words(problems[0].verifier, disposition) + " " + NOTHING_CHANGED)
    now = clock()
    question = current.get("question_to_ask") if disposition == "Not Evidenced" else None
    return line_record(
        disposition=disposition,
        gap_type=gap_type,
        gap_reason=None,
        target_unit_ids=cited,
        trigger_words=words,
        reading=None,
        local_change=_str_or_none(current.get("local_change")) if moved is False else None,
        question_to_ask=question if isinstance(question, str) else None,
        search_partial=current.get("search_partial") is True and disposition == "Not Evidenced",
        basis="Inferred" if cited else "Added by you",
        confidence=NOT_RECORDED,
        provenance="Edited",
        verification="verified_by_human",
        run_id=_str_or_none(current.get("run_id")),
        at=now,
    )


def _str_or_none(value: JsonValue | None) -> str | None:
    return value if isinstance(value, str) else None


def _problem_words(verifier: str, disposition: str) -> str:
    return {
        "gap_type_matches_disposition": f"The gap type does not go with {disposition}: a fit or "
        "silence has the gap type None, and any other disposition needs a real gap type.",
        "not_evidenced_cites_nothing": "Not Evidenced cites no unit and gives no words.",
        "unsupported_has_explicit_quote": "Unsupported needs a quote from the target documents. "
        "Choose the unit and the words that show it.",
        "trigger_words_in_unit": "The words are not words of the unit you chose.",
        "unsupported_trigger_is_negative": "Unsupported needs a unit that says, in so many words, "
        "that the target cannot or does not do it. The unit you chose does not.",
    }.get(verifier, "The change does not pass its checks.")


def delete_requirement(unit: Unit, reason: str, *, clock: Clock = utc_now) -> Unit:
    """Remove the requirement and its line (DSV-15). The unit stays, hidden, with its history, so
    its
    id is never used again; its rule is free to be sent again."""
    note = reason.strip() or "Deleted by you."
    return review.edit(
        unit,
        {
            "deleted": True,
            "deleted_sources": extra(unit).get("sources", []),
            "sources": [],
            "fit_gap": {"disposition": None},
            "edited": True,
        },
        note,
        clock=clock,
    )


def norm_equal(left: str, right: str) -> bool:
    return norm(left) == norm(right)


__all__ = [
    "MUST_HAVE_WORDS",
    "LineEdit",
    "default_question",
    "delete_requirement",
    "disposition_of",
    "edit_line",
    "extra",
    "fg_id",
    "fit_gap",
    "fit_gap_text",
    "is_live",
    "is_must_have",
    "line_record",
    "live",
    "must_have_value",
    "needed_text",
    "req_of_fg",
    "rule_ids",
    "strings_of",
    "text_of",
    "today_text",
    "with_fit_gap",
    "with_needed",
]
