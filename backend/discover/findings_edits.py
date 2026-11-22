"""The rules of the changes a person makes on the findings tabs (M6a; spec 05 DIS-25, DIS-28,
DIS-34;
spec 01 FND-11). Pure: each takes stored units and returns the new or changed units; nothing here
reads a
file, asks a clock or writes. The review module (`app/services/review.py`) owns the history entries.

Rules, each tested:
- A cell's Accept, Reject and Reset apply to every letter of the cell, each with its own history
  entry.
  A letter a verifier rejected can be neither accepted nor edited (FND-10).
- Edit a cell (DIS-25) names the letters the cell should hold and a reason. A letter taken away is
  rejected with the reason (it stays on file and stops counting); a letter added is a new unit with
  basis "Added by you", provenance Manual, and the reason. An edit that changes nothing is refused.
- A question made from an open item, a question added by hand and a question edited are units of
  kind
  `clarification`. A recorded question (Q, OQ, RQ) keeps its words in history when edited.
- Send to requirements (DIS-28, DSV-16) makes one requirement stub per rule: the rule id is the
  source
  reference, Must-Have is "proposed" with the rule's criteria and trigger words, the disposition is
  "Not recorded". A rule is sent once. The id format is PROVISIONAL until spec 06 is read in full
  [P].
"""

import re
from collections.abc import Sequence
from typing import Final

from pydantic import JsonValue

from app.services import review
from discover import live_views
from discover.edit_errors import EditConflict, EditRefused
from discover.edit_flows import NOT_CHANGED, NOT_STATED_IN_SOURCE, manual_unit
from discover.findings_schemas import Letter
from discover.gaps_read import KIND_CLARIFICATION, NS_WORKSHOP
from repository.clock import Clock
from repository.models import Unit

KIND_CELL: Final = "raci_cell"
KIND_REQUIREMENT: Final = "requirement"
EDIT_REASON_QUESTION: Final = "Edited in Gaps and Questions"
NO_REASON: Final = "A reason is required." + NOT_CHANGED
NO_LETTERS_CHANGED: Final = "That is the assignment already stored." + NOT_CHANGED
EMPTY_QUESTION: Final = "A question needs its words." + NOT_CHANGED
_NUMBER: Final = re.compile(r"[A-Z]+-(?P<number>[0-9]+)")


def _wrap(error: review.ReviewRuleViolation) -> EditConflict:
    return EditConflict(str(error))


# --- cells ---------------------------------------------------------------------------------------


def cell_units(cells: Sequence[Unit], row_id: str, role_id: str) -> list[Unit]:
    def same(unit: Unit) -> bool:
        extra = live_views.extra_of(unit)
        return extra.get("row_id") == row_id and extra.get("role_id") == role_id

    return sorted((unit for unit in cells if same(unit)), key=lambda unit: unit.id)


def review_cell(units: Sequence[Unit], action: str, note: str | None, clock: Clock) -> list[Unit]:
    """Accept, Reject or Reset every letter of a cell that the action applies to."""
    changed: list[Unit] = []
    try:
        for unit in units:
            counted = review.is_counted(unit)
            # Accepting a letter a person rejected counts it again (the review module's rule); a
            # letter a verifier rejected is never accepted.
            if action == "accept" and unit.verification != "rejected" and unit.review != "accepted":
                changed.append(review.accept(unit, clock=clock))
            elif action == "reject" and counted:
                changed.append(review.reject(unit, note, clock=clock))
            elif action == "reset" and unit.review != "not_reviewed":
                changed.append(review.reset(unit, clock=clock))
    except review.ReviewRuleViolation as error:
        raise _wrap(error) from None
    if not changed:
        said = {"accept": "accepted", "reject": "rejected", "reset": "reset"}[action]
        raise EditConflict(f"Nothing in this cell can be {said}." + NOT_CHANGED)
    return changed


def comment_cell(units: Sequence[Unit], text: str, clock: Clock) -> Unit:
    if not text.strip():
        raise EditRefused("A comment cannot be empty." + NOT_CHANGED)
    if not units:
        raise EditConflict("There is no assignment in this cell to comment on." + NOT_CHANGED)
    try:
        return review.comment(units[0], text, clock=clock)
    except review.ReviewRuleViolation as error:
        raise _wrap(error) from None


class CellEdit:
    """What an edit of a cell changes: units to replace (by id) and units to add."""

    __slots__ = ("added", "changed")

    def __init__(self, changed: list[Unit], added: list[Unit]) -> None:
        self.changed = changed
        self.added = added


def edit_cell(
    existing: Sequence[Unit],
    *,
    row_id: str,
    role_id: str,
    variant: str | None,
    letters: Sequence[Letter],
    reason: str,
    at: str,
    clock: Clock,
) -> CellEdit:
    why = reason.strip()
    if not why:
        raise EditRefused(NO_REASON)
    wanted = set(letters)
    by_letter = {live_views.text(live_views.extra_of(unit), "letter"): unit for unit in existing}
    changed: list[Unit] = []
    added: list[Unit] = []
    try:
        for held, current in by_letter.items():
            if held is None:
                continue
            if review.is_counted(current) and held not in wanted:
                changed.append(review.reject(current, why, clock=clock))
        for letter in sorted(wanted):
            unit = by_letter.get(letter)
            if unit is None:
                added.append(_new_letter(row_id, role_id, variant, letter, why, at))
            elif unit.verification == "rejected":
                raise EditConflict(
                    f"A check rejected {letter} in this cell, and a failed unit is not repaired."
                    + NOT_CHANGED
                )
            elif not review.is_counted(unit):
                changed.append(review.restore(unit, clock=clock))
    except review.ReviewRuleViolation as error:
        raise _wrap(error) from None
    if not changed and not added:
        raise EditRefused(NO_LETTERS_CHANGED)
    return CellEdit(changed, added)


def _new_letter(
    row_id: str, role_id: str, variant: str | None, letter: str, reason: str, at: str
) -> Unit:
    return manual_unit(
        unit_id=f"{row_id}.{role_id}.{letter}",
        kind=KIND_CELL,
        label=f"{role_id} {letter} on {row_id}",
        extra={
            "row_id": row_id,
            "role_id": role_id,
            "letter": letter,
            "variant": variant,
            "added_reason": reason,
            "note": None,
            "evidence": None,
        },
        at=at,
    )


# --- questions -----------------------------------------------------------------------------------


def next_id(prefix: str, existing: Sequence[Unit]) -> str:
    numbers = [
        int(match["number"])
        for unit in existing
        if (match := _NUMBER.fullmatch(unit.id)) and unit.id.startswith(prefix + "-")
    ]
    return f"{prefix}-{max(numbers, default=0) + 1:03d}"


def new_question(
    existing: Sequence[Unit], text: str, priority: str | None, item_id: str | None, at: str
) -> Unit:
    words = " ".join(text.split())
    if not words:
        raise EditRefused(EMPTY_QUESTION)
    links: list[JsonValue] = [{"kind": "open_item", "id": item_id}] if item_id else []
    unit = manual_unit(
        unit_id=next_id("WQ", existing),
        kind=KIND_CLARIFICATION,
        label=words,
        extra={
            "namespace": NS_WORKSHOP,
            "priority": priority,
            "blocking": None,
            "status": None,
            "source_text": None,
        },
        at=at,
    )
    data = unit.to_json()
    data["links"] = links
    return Unit.from_json(data)


def edit_question(unit: Unit, text: str | None, priority: str | None, clock: Clock) -> Unit:
    changes: dict[str, JsonValue] = {}
    if text is not None:
        words = " ".join(text.split())
        if not words:
            raise EditRefused(EMPTY_QUESTION)
        changes["label"] = words
    if priority is not None:
        changes["priority"] = priority
        if live_views.extra_of(unit).get("blocking") is True:
            changes["blocking"] = None
    if not changes:
        raise EditRefused("Nothing was changed." + NOT_CHANGED)
    try:
        return review.edit(unit, changes, EDIT_REASON_QUESTION, clock=clock)
    except review.ReviewRuleViolation as error:
        raise _wrap(error) from None


def moved(order: Sequence[str], question_id: str, direction: str) -> list[str]:
    items = list(order)
    index = items.index(question_id)
    target = index - 1 if direction == "up" else index + 1
    if target < 0 or target >= len(items):
        raise EditConflict("It is already at the end of the list." + NOT_CHANGED)
    items[index], items[target] = items[target], items[index]
    return items


# --- requirements --------------------------------------------------------------------------------


def requirement_stub(existing: Sequence[Unit], rule: Unit, at: str) -> Unit:
    """The requirement a rule becomes (DIS-28, DSV-16): a stub in the shape of spec 06 5.2. The rule
    is
    its source, Must-Have is "proposed_yes" or "proposed_no" from the rule's flag (None, "Not
    recorded", when the flag is Unsure or absent), the rule's criteria and trigger words are carried
    over and stay proposed, and the disposition is null, which the screen words "Not recorded"."""
    extra = live_views.extra_of(rule)
    raw = extra.get("must_have")
    flag: dict[str, JsonValue] = dict(raw) if isinstance(raw, dict) else {}
    value = flag.get("value")
    proposed = "proposed_yes" if value == "Yes" else "proposed_no" if value == "No" else None
    detail: dict[str, JsonValue] = {
        "rule_value": value if isinstance(value, str) else None,
        "criteria": flag.get("criteria"),
        "trigger_words": flag.get("trigger_words"),
        "status": "proposed",
    }
    source = rule.source_id if rule.source_id.strip() else NOT_STATED_IN_SOURCE
    location = rule.location if rule.location.strip() else NOT_STATED_IN_SOURCE
    sources: list[JsonValue] = [{"kind": "rule", "id": rule.id}]
    unit = manual_unit(
        unit_id=next_id("REQ", existing),
        kind=KIND_REQUIREMENT,
        label=rule.label,
        extra={
            "description": rule.label,
            "sources": sources,
            "must_have": proposed,
            "must_have_detail": detail,
            "fit_gap": {"disposition": None},
            "edited": False,
        },
        at=at,
    )
    data = unit.to_json()
    data["source_id"] = source
    data["location"] = location
    data["excerpt"] = rule.excerpt
    data["links"] = [{"kind": "rule", "id": rule.id}]
    return Unit.from_json(data)
