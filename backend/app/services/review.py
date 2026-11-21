"""Review rules for a unit (spec 01 FND-11; spec 05 DIS-16; stories S-F5 and U2; spec 08 USR-03).

Pure functions. Each takes a unit and returns a new one; the input is never changed, and the result
is checked against the unit shape again, so a rule can never produce a malformed record. Unknown
(pass-through) fields are carried through every action untouched.

The rules, as decided in change request 2026-11-21-m1-foundation-spec-gaps (items 3 and 4):
- Accept, Edit, Reject and Comment are allowed from any review state. Reset is refused when the
  unit is already not reviewed. An action that would change nothing, such as Accept on an
  accepted unit, is refused, so the history never records a non-event.
- Edit needs a non-empty reason and keeps the original values in the history entry's `before`.
  It sets review to edited, provenance to Edited (a unit a person added stays Manual, so the
  fact that a person added it is not lost; the history records the edit), and reviewed_by and
  reviewed_at.
- A unit that failed a verifier (verification rejected) can be neither accepted nor edited: a
  failed unit is rejected, not repaired (non-negotiable 3, FND-10). Reject, Reset and Comment
  still work on it.
- An Edit or an Accept on a unit a person rejected counts it again. That is a de facto Restore
  until Restore is specified.
- Only `label` and fields that are not part of the shared unit shape can be edited. Everything in
  the shared shape, including the excerpt, which must stay verbatim for the quote verifier, is
  protected. `version` is never touched.
- Reject keeps the unit and marks it rejected. A reason is optional and recorded when given. (A
  required reason would contradict FND-11, DIS-16 and DIS-25 as written; see item 3.)
- Reset changes the review state only. Review returns to not reviewed and the reviewer stamp is
  cleared; the content stays as it is and provenance stays Edited if the unit was edited. The
  history keeps who reviewed and when.
- Comment adds a history entry and changes nothing else.
- Restore (DIS-16, M5b) is for a unit a PERSON rejected: it brings the unit back to the review state
  it had just before that rejection (the prototype's Restore un-rejects and nothing more), where
  Reset always goes to not reviewed. A unit a verifier rejected cannot be restored. [P]
- Mark page checked (M5 plan R2, V8) sets an image-read unit that waits for a check to
  verified_by_human and stamps the reviewer; the review state is unchanged and ONE history entry
  with the action page_checked is added. Withdrawing the check (Reset Review of a step) puts the
  unit back to waiting and adds a reset entry; both entries stay.
- Every history entry names the actor. v1 has one actor, "local" (USR-03).
"""

import json
import re
from collections.abc import Mapping
from typing import Final

from pydantic import JsonValue, ValidationError

from app.actor import LOCAL_ACTOR
from repository.clock import Clock, utc_now
from repository.models import HistoryAction, HistoryEntry, Review, Unit

UNCHANGED_NOTE: Final = "The unit was not changed."
SHARED_FIELDS: Final = frozenset(Unit.model_fields)
EDITABLE_SHARED_FIELDS: Final = frozenset({"label"})
_NEW_FIELD_NAME: Final = re.compile(r"[a-z][a-z0-9_]{0,63}")


class ReviewRuleViolation(Exception):
    """A review action was refused. The message says why and that the unit was not changed."""


def is_counted(unit: Unit) -> bool:
    """True if the unit counts toward coverage. A rejected unit stays visible but stops counting
    (FND-11), whether a person or a verifier rejected it. Coverage itself is for M5 and M6."""
    return unit.review != "rejected" and unit.verification != "rejected"


def _same(left: JsonValue, right: JsonValue) -> bool:
    """JSON equality. Python would say 1 == True and 1 == 1.0, which JSON does not."""
    return json.dumps(left, sort_keys=True) == json.dumps(right, sort_keys=True)


def _apply(
    unit: Unit,
    *,
    action: HistoryAction,
    review_after: Review,
    note: str | None,
    actor: str,
    at: str,
    updates: Mapping[str, JsonValue],
    before: dict[str, JsonValue] | None = None,
    after: dict[str, JsonValue] | None = None,
) -> Unit:
    entry = HistoryEntry(
        at=at,
        actor=actor,
        action=action,
        note=note,
        review_before=unit.review,
        review_after=review_after,
        before=before,
        after=after,
    )
    try:
        data = unit.to_json()
        data.update(updates)
        data["review"] = review_after
        data["history"] = [item.model_dump(mode="json") for item in (*unit.history, entry)]
        return Unit.from_json(data)
    except ValidationError as error:  # before ValueError: pydantic's error is a ValueError too
        fields = sorted({".".join(str(step) for step in item["loc"]) for item in error.errors()})
        raise ReviewRuleViolation(
            f"{action.capitalize()} refused: the result would not fit the unit shape "
            f"({', '.join(fields)}). {UNCHANGED_NOTE}"
        ) from None
    except RecursionError, ValueError:  # deep pass-through data cannot be copied or stored
        raise ReviewRuleViolation(
            f"{action.capitalize()} refused: the unit holds data nested too deeply to copy. "
            f"{UNCHANGED_NOTE}"
        ) from None


def _stamp(actor: str, at: str) -> dict[str, JsonValue]:
    return {"reviewed_by": actor, "reviewed_at": at}


def _refuse_if_failed_verifier(unit: Unit, action: str) -> None:
    if unit.verification == "rejected":
        raise ReviewRuleViolation(
            f"{action} refused: a verifier rejected this unit, and a failed unit is rejected, "
            f"not repaired. {UNCHANGED_NOTE}"
        )


def accept(unit: Unit, *, actor: str = LOCAL_ACTOR, clock: Clock = utc_now) -> Unit:
    _refuse_if_failed_verifier(unit, "Accept")
    if unit.review == "accepted":
        raise ReviewRuleViolation(f"Accept refused: the unit is already accepted. {UNCHANGED_NOTE}")
    at = clock()
    return _apply(
        unit,
        action="accept",
        review_after="accepted",
        note=None,
        actor=actor,
        at=at,
        updates=_stamp(actor, at),
    )


def edit(
    unit: Unit,
    changes: Mapping[str, JsonValue],
    reason: str,
    *,
    actor: str = LOCAL_ACTOR,
    clock: Clock = utc_now,
) -> Unit:
    _refuse_if_failed_verifier(unit, "Edit")
    note = reason.strip()
    if not note:
        raise ReviewRuleViolation(f"Edit refused: a reason is required. {UNCHANGED_NOTE}")
    protected = sorted(
        name for name in changes if name in SHARED_FIELDS and name not in EDITABLE_SHARED_FIELDS
    )
    if protected:
        raise ReviewRuleViolation(
            f"Edit refused: {', '.join(protected)} cannot be edited. {UNCHANGED_NOTE}"
        )
    current = unit.to_json()
    badly_named = sorted(
        name for name in changes if name not in current and not _NEW_FIELD_NAME.fullmatch(name)
    )
    if badly_named:
        raise ReviewRuleViolation(
            f"Edit refused: a new field name must be lowercase letters, digits and underscores, "
            f"starting with a letter. {UNCHANGED_NOTE}"
        )
    changed = {
        name: value
        for name, value in changes.items()
        if name not in current or not _same(current[name], value)
    }
    if not changed:
        raise ReviewRuleViolation(f"Edit refused: nothing would change. {UNCHANGED_NOTE}")
    at = clock()
    return _apply(
        unit,
        action="edit",
        review_after="edited",
        note=note,
        actor=actor,
        at=at,
        updates={
            **changed,
            "provenance": "Manual" if unit.provenance == "Manual" else "Edited",
            **_stamp(actor, at),
        },
        before={name: current.get(name) for name in changed},
        after=changed,
    )


def reject(
    unit: Unit, note: str | None = None, *, actor: str = LOCAL_ACTOR, clock: Clock = utc_now
) -> Unit:
    if unit.review == "rejected":
        raise ReviewRuleViolation(f"Reject refused: the unit is already rejected. {UNCHANGED_NOTE}")
    at = clock()
    return _apply(
        unit,
        action="reject",
        review_after="rejected",
        note=(note or "").strip() or None,
        actor=actor,
        at=at,
        updates=_stamp(actor, at),
    )


def reset(unit: Unit, *, actor: str = LOCAL_ACTOR, clock: Clock = utc_now) -> Unit:
    if unit.review == "not_reviewed":
        raise ReviewRuleViolation(
            f"Reset refused: the unit has not been reviewed. {UNCHANGED_NOTE}"
        )
    return _apply(
        unit,
        action="reset",
        review_after="not_reviewed",
        note=None,
        actor=actor,
        at=clock(),
        updates={"reviewed_by": None, "reviewed_at": None},
    )


def restore(unit: Unit, *, actor: str = LOCAL_ACTOR, clock: Clock = utc_now) -> Unit:
    """Bring a unit a person rejected back to the review state it had before. Refused for a unit a
    verifier rejected, and for a unit that is not rejected."""
    _refuse_if_failed_verifier(unit, "Restore")
    if unit.review != "rejected":
        raise ReviewRuleViolation(f"Restore refused: the unit is not rejected. {UNCHANGED_NOTE}")
    earlier: Review = next(
        (
            entry.review_before
            for entry in reversed(unit.history)
            if entry.review_after == "rejected" and entry.review_before != "rejected"
        ),
        "not_reviewed",
    )
    at = clock()
    updates: dict[str, JsonValue] = (
        {"reviewed_by": None, "reviewed_at": None}
        if earlier == "not_reviewed"
        else _stamp(actor, at)
    )
    return _apply(
        unit,
        action="restore",
        review_after=earlier,
        note=None,
        actor=actor,
        at=at,
        updates=updates,
    )


PENDING_PAGE_CHECK: Final = "vision_spot_check_pending"
PAGE_CHECKED: Final = "verified_by_human"


def awaits_page_check(unit: Unit) -> bool:
    """An image-read unit that no person has checked, and that no verifier rejected."""
    return (unit.model_extra or {}).get(
        "mode"
    ) == "vision" and unit.verification == PENDING_PAGE_CHECK


def was_page_checked(unit: Unit) -> bool:
    """An image-read unit a person marked as checked (its last history entry says so)."""
    return (
        (unit.model_extra or {}).get("mode") == "vision"
        and unit.verification == PAGE_CHECKED
        and bool(unit.history)
        and unit.history[-1].action == "page_checked"
    )


def mark_page_checked(unit: Unit, *, actor: str = LOCAL_ACTOR, clock: Clock = utc_now) -> Unit:
    """One person's check of the page this unit is on (M5 plan R2, V8). Refused for a unit that is
    not waiting for a check, and never for one a verifier rejected."""
    if not awaits_page_check(unit):
        raise ReviewRuleViolation(
            f"Mark checked refused: the unit does not wait for a page check. {UNCHANGED_NOTE}"
        )
    at = clock()
    return _apply(
        unit,
        action="page_checked",
        review_after=unit.review,
        note=None,
        actor=actor,
        at=at,
        updates={"verification": PAGE_CHECKED, **_stamp(actor, at)},
        before={"verification": unit.verification},
        after={"verification": PAGE_CHECKED},
    )


def withdraw_page_check(
    unit: Unit, note: str, *, actor: str = LOCAL_ACTOR, clock: Clock = utc_now
) -> Unit:
    """Put a unit whose page a person checked back to waiting. The earlier entry stays."""
    if not was_page_checked(unit):
        raise ReviewRuleViolation(
            f"Withdraw refused: the unit's page was not checked by a person. {UNCHANGED_NOTE}"
        )
    return _apply(
        unit,
        action="reset",
        review_after=unit.review,
        note=note,
        actor=actor,
        at=clock(),
        updates={"verification": PENDING_PAGE_CHECK, "reviewed_by": None, "reviewed_at": None},
        before={"verification": PAGE_CHECKED},
        after={"verification": PENDING_PAGE_CHECK},
    )


def comment(unit: Unit, text: str, *, actor: str = LOCAL_ACTOR, clock: Clock = utc_now) -> Unit:
    note = text.strip()
    if not note:
        raise ReviewRuleViolation(f"Comment refused: the comment is empty. {UNCHANGED_NOTE}")
    return _apply(
        unit,
        action="comment",
        review_after=unit.review,
        note=note,
        actor=actor,
        at=clock(),
        updates={},
    )
