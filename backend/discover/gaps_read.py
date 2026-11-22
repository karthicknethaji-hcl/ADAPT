"""Gaps and Questions (M6a; spec 05 DIS-30, DIS-33 to DIS-35, DIS-42).

Pure. The open items of one initiative come from four places and are listed together:

- stored: Not Supplied and Difference (the model proposes these; the reference initiative's are the
  loaded `open_item` units and a live initiative's are the records of the analysis run);
- computed by code on read, never stored (DIS-42): Not Read, Outside the Map, Not Evidenced, Role
  Gap;
- Role Conflict: the conflicts the reference file records. A live initiative has none: nothing in
  the
  live run finds them, and a Joint A row is a matrix flag only (Nethaji, 22 Nov 2026).

The workshop questions are one clarification entity with a namespace (DIS-35): the recorded Q, OQ
and
RQ questions of the reference initiative keep their ids, and a question made here has namespace W.

Small decisions taken here, each [P] (a proposal, not agreed):
- [P] A computed item has no priority: its chip is None, "Not recorded". "Add All High Priority"
  adds
  only items recorded as High.
- [P] The Role Gap item is one item for all rows with no Accountable role, as the prototype draws
  it.
- [P] A question made from an item takes the question the item records; where none is recorded it
  takes
  the item's own title, which the person then edits. No wording is made up.
- [P] A recorded question cannot be removed (it is the file's record); it can be edited and moved.
"""

from collections.abc import Mapping, Sequence
from typing import Final

from pydantic import JsonValue

from discover import live_views
from discover.findings_schemas import (
    CoverageState,
    OpenItemDetails,
    OpenItemRow,
    OpenItemType,
    QuestionRow,
    RowOut,
)
from discover.views import ComputedItem
from repository.models import Unit

NS_WORKSHOP: Final = "W"
KIND_CLARIFICATION: Final = "clarification"
ORDER_RECORD: Final = "question_order"
ROLE_GAP_ID: Final = "RG-001"
ROLE_GAP_TITLE: Final = "Steps with no Accountable role"

TYPE_ORDER: Final[tuple[OpenItemType, ...]] = (
    "Not Evidenced",
    "Outside the Map",
    "Difference",
    "Not Supplied",
    "Not Read",
    "Role Gap",
    "Role Conflict",
)
QUESTIONS: Final[Mapping[str, str]] = {
    "Not Evidenced": "Is this capability part of the process, and where is it written down?",
    "Outside the Map": "Which capability does this step belong to?",
    "Not Read": "Can a readable copy of this page be supplied?",
    "Role Gap": ("Who is accountable for the steps where a role does the work but none is named?"),
}


def _extra(unit: Unit) -> Mapping[str, JsonValue]:
    return live_views.extra_of(unit)


def _text(unit: Unit, key: str) -> str | None:
    return live_views.text(_extra(unit), key)


def _type_of(value: str | None) -> OpenItemType | None:
    return next((kind for kind in TYPE_ORDER if kind == value), None)


def _strings_of(raw: JsonValue | None, key: str) -> list[str]:
    """The text values stored under `key` in a list of records, in order."""
    found: list[str] = []
    for entry in raw if isinstance(raw, list) else []:
        value = entry.get(key) if isinstance(entry, dict) else None
        if isinstance(value, str) and value:
            found.append(value)
    return found


class Item:
    """One open item with what Details needs. Plain data; built once per read."""

    __slots__ = ("chip", "cited", "id", "question", "says", "title", "type")

    def __init__(
        self,
        item_id: str,
        kind: OpenItemType,
        chip: str | None,
        title: str,
        says: list[str],
        question: str | None,
        cited: list[str],
    ) -> None:
        self.id = item_id
        self.type = kind
        self.chip = chip
        self.title = title
        self.says = says
        self.question = question
        self.cited = cited


# --- the items ------------------------------------------------------------------------------------


def _cited_quotes(unit: Unit, evidence: Mapping[str, Unit]) -> list[str]:
    ids = live_views.strings(_extra(unit), "unit_ids") or ()
    quotes = [evidence[item].excerpt for item in ids if item in evidence and evidence[item].excerpt]
    return quotes or ([unit.excerpt] if unit.excerpt else [])


def stored_reference_items(
    units: Sequence[Unit], evidence: Mapping[str, Unit], questions: Sequence[Unit]
) -> list[Item]:
    """The loaded Difference and Not Supplied units of the reference initiative."""
    linked: dict[str, str] = {}
    for question in questions:
        for link in question.links:
            if isinstance(link, dict) and link.get("kind") == "open_item":
                target = link.get("id")
                if isinstance(target, str) and target not in linked:
                    linked[target] = question.label
    items: list[Item] = []
    for unit in units:
        kind = _type_of(_text(unit, "open_type"))
        if kind not in ("Difference", "Not Supplied"):
            continue
        chip = _text(unit, "severity") if kind == "Difference" else _text(unit, "disposition")
        cited = list(live_views.strings(_extra(unit), "unit_ids") or ())
        items.append(
            Item(
                unit.id,
                kind,
                chip,
                unit.label,
                _cited_quotes(unit, evidence),
                linked.get(unit.id),
                cited,
            )
        )
    return items


def stored_live_items(records: Sequence[Mapping[str, JsonValue]]) -> list[Item]:
    """A live analysis run's stored Difference and Not Supplied items, read from their records."""
    items: list[Item] = []
    for record in records:
        raw_kind = record.get("kind")
        kind = _type_of(raw_kind if isinstance(raw_kind, str) else None)
        item_id, name = record.get("id"), record.get("name")
        if kind not in ("Difference", "Not Supplied") or not isinstance(item_id, str):
            continue
        chip_key = "severity_proposal" if kind == "Difference" else "disposition"
        fallback = None if kind == "Difference" else record.get("disposition_proposal")
        chip = record.get(chip_key) or fallback
        cited_raw = record.get("cited")
        cited = _strings_of(cited_raw, "unit_id")
        quotes = _strings_of(cited_raw, "quote")
        why = record.get("why")
        items.append(
            Item(
                item_id,
                kind,
                chip if isinstance(chip, str) else None,
                name if isinstance(name, str) else item_id,
                quotes or ([why] if isinstance(why, str) else []),
                None,
                cited,
            )
        )
    return items


def computed_items(computed: Sequence[ComputedItem], steps: Mapping[str, str]) -> list[Item]:
    """Not Read and Outside the Map, as the Process Map counts them (derive.computed_open_items)."""
    items: list[Item] = []
    for entry in computed:
        if entry.kind == "Not Read":
            title = f"{entry.source_id}, page {entry.page}"
            items.append(
                Item(entry.id, "Not Read", None, title, [entry.reason], QUESTIONS["Not Read"], [])
            )
        else:
            title = steps.get(entry.step_id or "", entry.step_id or entry.id)
            items.append(
                Item(
                    entry.id,
                    "Outside the Map",
                    None,
                    title,
                    [entry.reason],
                    QUESTIONS["Outside the Map"],
                    [],
                )
            )
    return items


def not_evidenced_items(coverage: CoverageState) -> list[Item]:
    items: list[Item] = []
    for group in coverage.groups:
        for row in group.rows:
            if row.status == "Not Evidenced":
                items.append(
                    Item(
                        f"NE-{row.id}",
                        "Not Evidenced",
                        None,
                        row.name,
                        ["No evidence unit from an As-Is source is placed on this capability."],
                        QUESTIONS["Not Evidenced"],
                        [],
                    )
                )
    return items


def role_gap_item(rows: Sequence[RowOut]) -> list[Item]:
    lacking = [row for row in rows if "No A" in row.flags or "No Role" in row.flags]
    if not lacking:
        return []
    says = [f"{row.id}: {row.label}" for row in lacking]
    return [
        Item(
            ROLE_GAP_ID,
            "Role Gap",
            None,
            ROLE_GAP_TITLE,
            says,
            QUESTIONS["Role Gap"],
            [row.id for row in lacking],
        )
    ]


def conflict_items(conflicts: Sequence[Unit]) -> list[Item]:
    items: list[Item] = []
    for unit in conflicts:
        quotes = _strings_of(_extra(unit).get("statements"), "quote")
        items.append(
            Item(
                unit.id,
                "Role Conflict",
                None,
                _text(unit, "topic") or unit.label,
                quotes,
                None,
                [],
            )
        )
    return items


def ordered(items: Sequence[Item]) -> list[Item]:
    rank = {kind: index for index, kind in enumerate(TYPE_ORDER)}
    return sorted(items, key=lambda item: rank[item.type])  # stable: input order inside a type


# --- the questions --------------------------------------------------------------------------------


def question_item_ids(questions: Sequence[Unit]) -> dict[str, str]:
    """Open item id to the id of the workshop question made from it."""
    made: dict[str, str] = {}
    for unit in questions:
        if _text(unit, "namespace") != NS_WORKSHOP:
            continue
        for link in unit.links:
            if isinstance(link, dict) and link.get("kind") == "open_item":
                target = link.get("id")
                if isinstance(target, str):
                    made[target] = unit.id
    return made


def ordered_questions(questions: Sequence[Unit], order: Sequence[str]) -> list[Unit]:
    by_id = {unit.id: unit for unit in questions}
    first = [by_id[item] for item in order if item in by_id]
    seen = {unit.id for unit in first}
    return [*first, *(unit for unit in questions if unit.id not in seen)]


def _priority_of(unit: Unit) -> str | None:
    extra = _extra(unit)
    if extra.get("blocking") is True:
        return "Blocking"
    value = _text(unit, "priority")
    return None if value is None or value == "Not recorded" else value


def question_rows(questions: Sequence[Unit], order: Sequence[str]) -> list[QuestionRow]:
    rows: list[QuestionRow] = []
    for number, unit in enumerate(ordered_questions(questions, order), start=1):
        namespace = _text(unit, "namespace")
        recorded = namespace in ("Q", "OQ", "RQ")
        item = next(
            (
                link["id"]
                for link in unit.links
                if isinstance(link, dict)
                and link.get("kind") == "open_item"
                and isinstance(link.get("id"), str)
            ),
            None,
        )
        manual = unit.origin == "manual"
        from_item = namespace == NS_WORKSHOP and item is not None
        rows.append(
            QuestionRow(
                id=unit.id,
                number=number,
                text=unit.label,
                source_label=(
                    unit.id if recorded else f"From {item}" if from_item else "Added by you"
                ),
                source_kind="recorded" if recorded else "from_item" if from_item else "added",
                priority=_priority_of(unit),
                can_remove=namespace == NS_WORKSHOP and manual,
                item_id=item if from_item else None,
                edited=unit.review == "edited",
            )
        )
    return rows


def open_item_rows(items: Sequence[Item], made: Mapping[str, str]) -> list[OpenItemRow]:
    return [
        OpenItemRow(
            id=item.id,
            type=item.type,
            chip=item.chip,
            title=item.title,
            in_questions=item.id in made,
            question_id=made.get(item.id),
        )
        for item in items
    ]


def open_item_details(item: Item) -> OpenItemDetails:
    return OpenItemDetails(
        id=item.id,
        type=item.type,
        chip=item.chip,
        says=item.says,
        question=item.question,
        cited=item.cited,
    )


def seed_text(item: Item) -> str:
    """The text a question made from this item starts with: its recorded question, else its
    title."""
    return item.question or item.title


def high_priority(items: Sequence[Item]) -> list[Item]:
    return [item for item in items if item.chip == "High"]
