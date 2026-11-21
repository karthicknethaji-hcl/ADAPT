"""Editing the disposition of a Not Supplied item (M5b; spec 05 DIS-07, DIS-16 pattern; spec 01
FND-11). The model proposes Needed or Decide; a person may change it to the other, with a reason.
The reason and the original stay in the item's history, and the model's proposal is never
overwritten.

Pure: the rules take the stored item (a live `OpenItemRecord`, or the reference initiative's
`open_item` unit) and return the changed one; nothing here reads a file or writes.

Rules, each tested:
- Only a Not Supplied item can be changed. Any other id is "no such item" (404).
- The reason is required. A change to the disposition the item already has is refused.
- A live item keeps its history on the record (`edits`), oldest first, with who, when, from and to.
  A reference item is a unit: the change is the review module's Edit, so its history entry holds the
  recorded value in `before`, exactly as a step's does (the same rule as a step's edit, REF-09).
- A reference item whose recorded disposition is neither Needed nor Decide (for example a
  conditional wording) is shown as recorded and can be changed to one of the two.

Small decisions taken here, each [P] (a proposal, not agreed):
- [P] `provenance_text` for a live item is "Proposed by the model" and, once a person changed it,
  "Proposed by the model, changed by you". Spec 05 section 5.2 has no wording for either (a spec
  gap). Once changed, the stored provenance is "Edited" (M5 review, finding 10), so the stored
  claim stays true; before, it still read "Automated".
  A reference item shows its recorded provenance ("Not recorded") and "Edited by you" once changed.
- [P] A reference item is `proposed_by_model` false: the file records it and the product did not
  propose it.
- [P] Changing a disposition back to the model's proposal is a change like any other and is kept.
"""

from typing import Final, Literal

from app.services import review
from discover import live_views
from discover.edit_errors import EditConflict, EditRefused
from discover.errors import DiscoverError
from discover.schemas import ItemEditOut, NotSuppliedItem
from discover.stores import ItemEdit, OpenItemRecord, OpenItemsFile
from repository.clock import Clock
from repository.models import Unit

Disposition = Literal["Needed", "Decide"]
DISPOSITIONS: Final = ("Needed", "Decide")
NOT_SUPPLIED: Final = "Not Supplied"
KIND_ITEM: Final = "open_item"
PROPOSED_BY_MODEL: Final = "Proposed by the model"
PROPOSED_AND_CHANGED: Final = "Proposed by the model, changed by you"
EDITED_BY_YOU: Final = "Edited by you"
CHECKED_BY_SCRIPT: Final = "Proposed by the model, checked by script"
NO_REASON: Final = "A reason is required. Nothing was changed."
NOT_FOUND_ITEMS: Final = "The documents have not been checked for Not Supplied items yet."


class NoSuchItem(DiscoverError):
    def __init__(self, item_id: str) -> None:
        super().__init__(
            f"There is no Not Supplied item {item_id} in this initiative. Nothing was changed."
        )
        self.item_id = item_id


def _clean_reason(reason: str) -> str:
    cleaned = " ".join(reason.split())
    if not cleaned:
        raise EditRefused(NO_REASON)
    return cleaned


def _same_as_now(current: str | None, to: str) -> EditConflict | None:
    if current == to:
        return EditConflict(f"The disposition is already {to}. Nothing was changed.")
    return None


# --- a live item ----------------------------------------------------------------------------------


def edit_live(
    file: OpenItemsFile, item_id: str, to: Disposition, reason: str, *, at: str, actor: str
) -> OpenItemsFile:
    """The items file with one Not Supplied item's disposition changed. Raises NoSuchItem,
    EditRefused (no reason) or EditConflict (already that)."""
    found = next(
        (item for item in file.items if item.id == item_id and item.kind == NOT_SUPPLIED), None
    )
    if found is None:
        raise NoSuchItem(item_id)
    why = _clean_reason(reason)
    current = found.disposition or found.disposition_proposal
    refusal = _same_as_now(current, to)
    if refusal is not None:
        raise refusal
    entry = ItemEdit(
        at=at,
        actor=actor,
        from_disposition=current,
        to_disposition=to,
        reason=why,
    )
    changed = found.model_copy(
        update={
            "disposition": entry.to_disposition,
            "edits": [*found.edits, entry],
            "provenance": "Edited",  # no longer only the model's: a person changed it
        }
    )
    return file.model_copy(
        update={"items": [changed if item.id == item_id else item for item in file.items]}
    )


def live_item_out(item: OpenItemRecord) -> NotSuppliedItem:
    changed = bool(item.edits)
    return NotSuppliedItem(
        id=item.id,
        name=item.name,
        disposition=item.disposition or item.disposition_proposal,
        disposition_is_proposal=item.disposition is None,
        provenance=item.provenance,
        provenance_wording=(
            CHECKED_BY_SCRIPT if item.provenance == "Automated" else PROPOSED_AND_CHANGED
        ),
        source_id=item.cited[0].source_id if item.cited else None,
        location=item.cited[0].location if item.cited else None,
        proposed_by_model=True,
        changed_by_you=changed,
        original=item.disposition_proposal if changed else None,
        provenance_text=PROPOSED_AND_CHANGED if changed else PROPOSED_BY_MODEL,
        history=[
            ItemEditOut(
                at=edit.at,
                actor=edit.actor,
                from_disposition=edit.from_disposition,
                to_disposition=edit.to_disposition,
                reason=edit.reason,
            )
            for edit in item.edits
        ],
    )


# --- a reference item -----------------------------------------------------------------------------


def is_reference_not_supplied(unit: Unit) -> bool:
    return unit.kind == KIND_ITEM and live_views.extra_of(unit).get("open_type") == NOT_SUPPLIED


def edit_reference(unit: Unit, to: Disposition, reason: str, clock: Clock) -> Unit:
    """The reference unit after a person's change, by the review module's Edit (the history keeps
    the recorded value in `before`). Raises EditRefused or EditConflict."""
    why = _clean_reason(reason)
    refusal = _same_as_now(live_views.text(live_views.extra_of(unit), "disposition"), to)
    if refusal is not None:
        raise refusal
    try:
        return review.edit(unit, {"disposition": to}, why, clock=clock)
    except review.ReviewRuleViolation as error:
        raise EditConflict(str(error)) from None


def _edits_of(unit: Unit) -> list[ItemEditOut]:
    found: list[ItemEditOut] = []
    for entry in unit.history:
        if entry.action != "edit" or not entry.after or "disposition" not in entry.after:
            continue
        before = (entry.before or {}).get("disposition")
        after = entry.after["disposition"]
        found.append(
            ItemEditOut(
                at=entry.at,
                actor=entry.actor,
                from_disposition=before if isinstance(before, str) else None,
                to_disposition=after if isinstance(after, str) else "",
                reason=entry.note,
            )
        )
    return found


def reference_item_out(unit: Unit) -> NotSuppliedItem:
    edits = _edits_of(unit)
    return NotSuppliedItem(
        id=unit.id,
        name=unit.label,
        disposition=live_views.text(live_views.extra_of(unit), "disposition"),
        disposition_is_proposal=False,
        provenance=unit.provenance,
        provenance_wording=unit.provenance,
        source_id=unit.source_id or None,
        location=unit.location or None,
        proposed_by_model=False,
        changed_by_you=bool(edits),
        original=edits[0].from_disposition if edits else None,
        provenance_text=EDITED_BY_YOU if edits else unit.provenance,
        history=edits,
    )
