"""Stage 5, "Finding gaps and unknowns" (M5 plan sections 2 V6 and 6; spec 05 DIS-07, DIS-42; prompt
p07.derive_open_items).

The model proposes only two kinds of open item, each citing units: a document the sources refer to
that was not supplied (Not Supplied), and two units that say different things (Difference). Not Read
and Outside the Map are derived on read and are not made here. One call carries the units of all the
sources and the items already recorded. The reply is checked as a whole (schema, an existing item id
that does not exist, an excluded term) and asked again, up to three asks in all; then each item is
checked on its own and one that fails is rejected and listed.

No issue and no precedence rank is collected in this version (V6): the prompt is given "Not
provided", `precedence_inputs_present` makes any precedence other than "none" a rejection, and every
stored Difference is labelled "precedence not provided". A Not Supplied item's Needed or Decide
is the model's proposal, kept as proposed; a reviewer edits it later. Item ids are OI-NS-01 and
OI-DF-01 in the order proposed; they are never reused. [P]
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass

from pydantic import JsonValue

from ai.prompt_loader import RenderedPrompt, json_input
from ai.runs import RunContext
from ai.runs.context import ParsedReply
from ai.verifiers import (
    id_resolves,
    name_appears_in_cited_unit,
    not_supplied_is_not_a_source,
)
from ai.verifiers.discover_items import (
    DifferenceClaim,
    precedence_inputs_present,
    precedence_matches_table,
    two_distinct_units,
)
from ai.verifiers.ran import VerifierRun
from discover.asks import (
    AskFailed,
    FailedAsk,
    ReplyProblem,
    ask,
    excluded_terms_problem,
    parsed,
    run_failure,
)
from discover.assemble import (
    build_difference_item,
    build_not_supplied_item,
    cited_units,
    creator,
)
from discover.models import SourceRecord
from discover.prompt_inputs import check_size, sources_table, units_json, usable_units
from discover.replies import ItemsReply
from discover.stage_read import record_failures
from discover.stores import OpenItemRecord, OpenItemsFile
from discover.work import MAX_TOKENS_CEILING, MAX_TOKENS_ITEMS, PROMPT_ITEMS, Environment, Work
from repository.models import Unit

_NUMBER = re.compile(r"OI-(?:NS|DF)-([0-9]+)")


def _existing_json(items: Sequence[OpenItemRecord]) -> str:
    rows: list[JsonValue] = [
        {
            "id": item.id,
            "kind": item.kind,
            "name": item.name,
            "unit_ids": [c.unit_id for c in item.cited],
        }
        for item in items
    ]
    return json_input(rows)


def _supplied_names(sources: Sequence[SourceRecord]) -> list[str]:
    names: list[str] = []
    for source in sources:
        stem = source.file_name.rsplit(".", 1)[0] if "." in source.file_name else source.file_name
        names.extend([source.id, source.file_name, stem])
    return names


def _reply_checks(reply: ParsedReply, rendered: RenderedPrompt, existing: set[str]) -> ItemsReply:
    page = parsed(ItemsReply, reply)
    named = [i.existing_item_id for i in page.not_supplied] + [
        i.existing_item_id for i in page.differences
    ]
    if any(name is not None and name not in existing for name in named):
        raise ReplyProblem("id_resolves", "an item refers to an existing item that does not exist")
    texts = {f"note {n}": note for n, note in enumerate(page.notes, start=1)}
    for n, item in enumerate(page.not_supplied, start=1):
        texts[f"not supplied {n} why"] = item.why
    for n, diff in enumerate(page.differences, start=1):
        texts[f"difference {n} what differs"] = diff.what_differs
        texts[f"difference {n} precedence note"] = diff.precedence_note
        texts[f"difference {n} severity criteria"] = diff.severity_criteria
        texts[f"difference {n} interpretation"] = diff.interpretation
    problem = excluded_terms_problem(texts, rendered.forbidden_terms)
    if problem is not None:
        raise problem
    return page


def _next(items: Sequence[OpenItemRecord], prefix: str) -> int:
    highest = 0
    for item in items:
        found = _NUMBER.fullmatch(item.id)
        if found and item.id.startswith(f"OI-{prefix}-"):
            highest = max(highest, int(found.group(1)))
    return highest + 1


@dataclass(frozen=True)
class ItemsAsked:
    """The model's reply about open items, checked as a whole, with what it was asked about."""

    units: list[Unit]
    by_id: dict[str, Unit]
    stored: list[OpenItemRecord]
    rendered: RenderedPrompt
    page: ItemsReply


def ask_items(
    ctx: RunContext, env: Environment, work: Work, all_units: Sequence[Unit]
) -> ItemsAsked:
    """Ask for the open items. It reads only the units it is given, the sources and the items
    stored before, so it can run beside the stages that make the steps (discover/prefetch.py)."""
    units = usable_units(all_units, env.roles, as_is_only=False)
    by_id: dict[str, Unit] = {unit.id: unit for unit in units}
    stored = env.store.read_open_items(env.initiative_id).items
    payload = units_json(units, with_variant=False)
    table = sources_table(env.sources)
    existing = _existing_json(stored)
    check_size("the open items", payload, table, existing)
    rendered = ctx.render(
        PROMPT_ITEMS,
        {"sources_table": table, "units_json": payload, "existing_items_json": existing},
    )
    known_existing = {item.id for item in stored}
    failed: list[FailedAsk] = []
    try:
        _, page = ask(
            ctx,
            rendered,
            max_tokens=MAX_TOKENS_ITEMS,
            max_tokens_ceiling=MAX_TOKENS_CEILING,
            unit="open-items",
            check=lambda reply: _reply_checks(reply, rendered, known_existing),
            failed=failed,
        )
    except AskFailed as error:
        record_failures(work, failed)
        raise run_failure(PROMPT_ITEMS, error) from None
    record_failures(work, failed)
    return ItemsAsked(units, by_id, stored, rendered, page)


def find_open_items(
    ctx: RunContext, env: Environment, work: Work, asked: ItemsAsked | None = None
) -> None:
    """Stores the Not Supplied and Difference items that passed their checks. `asked` is the reply
    of a call made earlier; without it the call is made here."""
    if asked is None:
        asked = ask_items(ctx, env, work, list(work.units))
    units, by_id, stored, rendered, page = (
        asked.units,
        asked.by_id,
        asked.stored,
        asked.rendered,
        asked.page,
    )
    ns_refs = [f"NS-{n}" for n in range(1, len(page.not_supplied) + 1)]
    df_refs = [f"DF-{n}" for n in range(1, len(page.differences) + 1)]
    claims = [
        DifferenceClaim(ref, d.unit_a, d.unit_b, d.current_per_precedence)
        for ref, d in zip(df_refs, page.differences, strict=True)
    ]
    texts = {unit.id: unit.excerpt for unit in units}
    run = VerifierRun()
    run.run(
        id_resolves,
        [(r, u) for r, i in zip(ns_refs, page.not_supplied, strict=True) for u in i.unit_ids]
        + [
            (r, u)
            for r, d in zip(df_refs, page.differences, strict=True)
            for u in (d.unit_a, d.unit_b)
        ],
        set(by_id),
        what="unit",
    )
    run.run(two_distinct_units, claims)
    supplied = _supplied_names(env.sources)
    for ref, item in zip(ns_refs, page.not_supplied, strict=True):
        run.run(not_supplied_is_not_a_source, item.name_as_referred, supplied, unit_ref=ref)
        run.run(
            name_appears_in_cited_unit,
            item.name_as_referred,
            [texts[u] for u in item.unit_ids if u in texts],
            unit_ref=ref,
        )
    source_of = {unit.id: unit.source_id for unit in units}
    run.run(precedence_matches_table, claims, source_of, {})
    run.run(precedence_inputs_present, claims, inputs_provided=False)
    verified = set(ctx.account(rendered, [*ns_refs, *df_refs], run.findings, ran=run.names))

    made = creator(PROMPT_ITEMS, rendered.version)
    ns_number, df_number = _next(stored, "NS"), _next(stored, "DF")
    new_items: list[OpenItemRecord] = []
    for ref, ns in zip(ns_refs, page.not_supplied, strict=True):
        if ref not in verified or ns.existing_item_id is not None:
            continue
        new_items.append(
            build_not_supplied_item(
                item_id=f"OI-NS-{ns_number:02d}",
                name=ns.name_as_referred,
                cited=cited_units(ns.unit_ids, by_id),
                disposition_proposal=ns.disposition_proposal,
                why=ns.why,
                created_by=made,
                run_id=ctx.run_id,
            )
        )
        ns_number += 1
    for ref, diff in zip(df_refs, page.differences, strict=True):
        if ref not in verified or diff.existing_item_id is not None:
            continue
        new_items.append(
            build_difference_item(
                item_id=f"OI-DF-{df_number:02d}",
                topic=diff.topic,
                cited=cited_units([diff.unit_a, diff.unit_b], by_id),
                unit_a=diff.unit_a,
                unit_b=diff.unit_b,
                what_differs=diff.what_differs,
                precedence_note=diff.precedence_note,
                severity_proposal=diff.severity_proposal,
                severity_criteria=diff.severity_criteria,
                interpretation=diff.interpretation,
                created_by=made,
                run_id=ctx.run_id,
            )
        )
        df_number += 1
    with env.writing():  # the shared lock; refuses if the baseline was frozen meanwhile
        env.store.write_open_items(env.initiative_id, OpenItemsFile(items=[*stored, *new_items]))
        env.store.mark_complete(env.initiative_id, "items")
    work.kept_items = len(new_items)
    work.sections["open_items"] = {
        "proposed": len(ns_refs) + len(df_refs),
        "verified": len(verified),
        "rejected": len(ns_refs) + len(df_refs) - len(verified),
        "stored": len(new_items),
    }
    work.keep(ctx)


__all__ = ["find_open_items"]
