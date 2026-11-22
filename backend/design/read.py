"""The requirements and the fit-gap as the two tabs show them (spec 06 DSV-11 to DSV-18). Pure:
stored
units and records in, views out. Every count is computed here from what is stored; none is typed.

Small decisions taken here, each [P]:
- [P] A line's "Target Source" is the first cited unit, "T1, page 12", as the prototype writes it;
  a Not Evidenced line says "None found" (the prototype's words), and a partial search says so.
- [P] A line with no recorded disposition reads "Not recorded" everywhere, in its source, gap type
  and counts (DSV-16, FND-06).
- [P] "Edited" is true once a person changed the requirement or its line.
"""

from collections.abc import Mapping, Sequence

from design import lines
from design.documents import TargetSet
from design.models import DISPOSITIONS, NOT_RECORDED, DesignState
from design.schemas import (
    CountsOut,
    HistoryItemOut,
    LineOut,
    SampleOut,
    UnitRefOut,
)
from repository.models import HistoryEntry, Unit

NONE_FOUND = "None found"
NONE_FOUND_PARTIAL = "None found (partial search)"
SAMPLE_RULE = (
    "Every fifth line with a recorded disposition, in id order, starting with the first; "
    "Unsupported lines are always included. Selected by code, not by the model."
)


def _unit_ref(unit: Unit) -> UnitRefOut:
    return UnitRefOut(
        unit_id=unit.id, source_id=unit.source_id, location=unit.location, quote=unit.excerpt
    )


def target_source_text(cited: Sequence[Unit], disposition: str | None, partial: bool) -> str | None:
    """The "Target Source" cell. None is "Not recorded" (no disposition yet)."""
    if disposition is None:
        return None
    if cited:
        first = cited[0]
        return f"{first.source_id}, {first.location}"
    if disposition == "Not Evidenced":
        return NONE_FOUND_PARTIAL if partial else NONE_FOUND
    return NOT_RECORDED


def line_out(unit: Unit, target: Mapping[str, Unit]) -> LineOut:
    gap = lines.fit_gap(unit)
    disposition = lines.disposition_of(unit)
    cited = [target[i] for i in lines.strings_of(gap.get("target_unit_ids")) if i in target]
    partial = gap.get("search_partial") is True
    must = lines.must_have_value(unit)
    gap_type = gap.get("gap_type")

    def word(name: str) -> str | None:
        value = gap.get(name)
        return value if isinstance(value, str) and value.strip() else None

    rule = lines.rule_ids(unit)
    return LineOut(
        req_id=unit.id,
        fg_id=lines.fg_id(unit.id),
        description=lines.text_of(unit, "description") or unit.label,
        today=lines.today_text(unit),
        needed=lines.needed_text(unit),
        must_have=must,
        must_have_word=lines.MUST_HAVE_WORDS.get(must or "", NOT_RECORDED),
        disposition=disposition,
        gap_type=gap_type if disposition is not None and isinstance(gap_type, str) else None,
        target_source=target_source_text(cited, disposition, partial),
        target_units=[_unit_ref(item) for item in cited],
        trigger_words=lines.strings_of(gap.get("trigger_words")),
        reading=word("reading"),
        local_change=word("local_change"),
        question=word("question_to_ask"),
        search_partial=partial,
        basis=word("basis"),
        confidence=word("confidence"),
        provenance=word("provenance"),
        verification=word("verification"),
        rejected_reason=word("rejected_reason"),
        proposed_disposition=word("proposed_disposition"),
        edited=lines.extra(unit).get("edited") is True,
        rule_id=rule[0] if rule else None,
        source_id=unit.source_id,
        location=unit.location,
        run_id=word("run_id"),
        at=word("at"),
    )


def all_lines(requirements: Sequence[Unit], target: TargetSet) -> list[LineOut]:
    by_id = target.by_id
    return [line_out(unit, by_id) for unit in lines.live(requirements)]


def counts(requirements: Sequence[Unit]) -> CountsOut:
    live = lines.live(requirements)
    by: dict[str, int] = dict.fromkeys(DISPOSITIONS, 0)
    for unit in live:
        disposition = lines.disposition_of(unit)
        if disposition is not None:
            by[disposition] += 1
    recorded = sum(by.values())
    open_ids = [
        unit.id for unit in live if lines.is_must_have(unit) and lines.disposition_of(unit) is None
    ]
    return CountsOut(
        requirements=len(live),
        with_disposition=recorded,
        not_recorded=len(live) - recorded,
        standard_fit=by["Standard Fit"],
        configurable=by["Configurable"],
        local_process_change=by["Local Process Change"],
        unsupported=by["Unsupported"],
        not_evidenced=by["Not Evidenced"],
        must_have_proposed=sum(1 for unit in live if lines.is_must_have(unit)),
        must_have_open=open_ids,
    )


def sample_lines(requirements: Sequence[Unit]) -> list[str]:
    """The lines a person is asked to read: every fifth line with a recorded disposition, plus every
    Unsupported line (a claim about a limit is always worth a second look). Deterministic: the same
    lines give the same sample."""
    recorded = [unit for unit in lines.live(requirements) if lines.disposition_of(unit) is not None]
    chosen = {unit.id for position, unit in enumerate(recorded) if position % 5 == 0}
    chosen.update(unit.id for unit in recorded if lines.disposition_of(unit) == "Unsupported")
    return [lines.fg_id(unit.id) for unit in recorded if unit.id in chosen]


def sample_out(state: DesignState) -> SampleOut | None:
    if state.sample is None:
        return None
    return SampleOut(
        line_ids=state.sample.line_ids,
        selected_at=state.sample.selected_at,
        rule=state.sample.rule,
        agreement=NOT_RECORDED,
        read=0,
    )


def history_items(history: Sequence[HistoryEntry]) -> list[HistoryItemOut]:
    items: list[HistoryItemOut] = []
    for entry in history:
        changes = sorted((entry.after or {}).keys())
        items.append(
            HistoryItemOut(
                at=entry.at,
                actor=entry.actor,
                action=entry.action,
                note=entry.note,
                changes=[name for name in changes if name != "edited"],
            )
        )
    return items


__all__ = [
    "NONE_FOUND",
    "NONE_FOUND_PARTIAL",
    "SAMPLE_RULE",
    "all_lines",
    "counts",
    "history_items",
    "line_out",
    "sample_lines",
    "sample_out",
    "target_source_text",
]
