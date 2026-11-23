"""Stage 2a of "Extracting steps and roles": the evidence units (M5 plan section 3b and 3c; spec 05
DIS-39; prompt p03.extract_evidence_units).

The pages are split into calls by `plan_calls` (consecutive pages of one source, never split,
P03_MAX_PAGES_PER_CALL or P03_MAX_INPUT_CHARS, whichever binds first), and the calls run one after
another. For each call:
1. the model is asked, and a reply that fails a reply-level check (it does not fit its schema, a
   temporary id is used twice, a unit cites a page that is not in the call, a page gives no unit and
   is not listed, a page would hold more than 99 units, an excluded term appears in text the model
   wrote) is thrown away and the model is asked again, up to three asks in all;
2. code assigns the real ids, in the order the unit were returned (a rejected unit gets one too);
3. every unit is checked by the verifiers; a unit that fails is REJECTED, never repaired, and is
   stored as rejected with the reasons;
4. the units are stored, the pages are marked read and the call is recorded as done.
   A call is NOT one atomic write (three files change), so a failure between them is made safe by
   the order and by the Retry: the units go first, in one write; a page that has units is never
   extracted again (`calls_to_run`), and `settle_written_calls` finishes what the failure left (the
   pages marked read, the call recorded done) before the next call is planned. A Retry therefore
   never adds a second set of units for the same pages (M5 review, finding 2).
A call that fails (three failed asks, or a gateway failure after the gateway's retries) is listed,
its pages are Not Read with the reason, and the run goes on to the other calls. Cancel stops at the
next call boundary and keeps the verified units. When every call has been tried the run fails, with
Retry offered, if any call failed: a Retry runs again only the calls that failed or were cancelled.
"""

from collections.abc import Mapping, Sequence

from pydantic import JsonValue

from ai.prompt_loader import RenderedPrompt, json_input
from ai.runs import RunContext
from ai.runs.context import ParsedReply
from ai.runs.models import RunCancelled, RunFailed
from ai.verifiers import (
    coverage_pages_accounted,
    id_resolves,
    location_ok,
    quote_ok,
)
from ai.verifiers.discover_units import (
    UnitClaim,
    UnitLocation,
    UnitMode,
    mode_matches_page,
    scope_scan_if_profile_sets_terms,
    subject_appears_in_page_text,
    temp_ids_unique,
    unit_id_page_matches_location,
    variant_appears_in_page_heading,
)
from ai.verifiers.ran import VerifierRun
from discover.asks import (
    AskFailed,
    FailedAsk,
    ReplyProblem,
    ask,
    call_failed,
    excluded_terms_problem,
    parsed,
)
from discover.assemble import build_evidence_unit, creator
from discover.config import P03_MAX_INPUT_CHARS, P03_MAX_PAGE_CHARS, P03_MAX_PAGES_PER_CALL
from discover.ids import UnitIdAllocator, capacity_findings, line_index_of, relation_from_arrow
from discover.page_text import page_location, page_number
from discover.plan import CallPlan, PageInput, extract_call_id, plan_calls
from discover.prompt_inputs import sources_table, with_exercise
from discover.replies import P03UnitsReply
from discover.serialise import (
    SERIALISER_VERSION,
    PageLine,
    SerialisedPage,
    unreadable_marker_findings,
)
from discover.stage_read import record_failures
from discover.stores import (
    KIND_EVIDENCE,
    REASON_FAILED,
    REASON_TOO_LONG,
    CallRecord,
    PageTextFile,
    StoredPage,
)
from discover.work import MAX_TOKENS_UNITS, PROMPT_UNITS, Environment, Work
from repository.models import Unit

FAILED_CALL_REASON = REASON_FAILED


def serialised(page: StoredPage) -> SerialisedPage:
    """A stored page as the lines the model saw and a quote is checked against."""
    return SerialisedPage(
        tuple(PageLine(line.text, line.kind) for line in page.lines), SERIALISER_VERSION
    )


def _unit_page(unit: Unit) -> tuple[str, int] | None:
    page = page_number(unit.location)
    return None if page is None else (unit.source_id, page)


def pages_with_units(units: Sequence[Unit]) -> set[tuple[str, int]]:
    """The (source, page) pairs that already hold an evidence unit, rejected ones included: the
    page was extracted, whatever happened to the writes after."""
    return {pair for unit in units if (pair := _unit_page(unit)) is not None}


def settle_written_calls(env: Environment, run_id: str, units: Sequence[Unit]) -> None:
    """Finish what a failure between the writes of a call left (M5 review, finding 2). A page that
    has units is marked read (clearing an earlier failure), and a call whose units are stored but
    which is not recorded done is recorded done, with the pages that hold its units. Nothing is
    rewritten that is already right, and no unit is written or removed.

    [P] Each unit stores the page set of the call that made it (`call_pages`), so the record is
    rebuilt whole, a page that gave no unit included. A unit stored before that field existed has no
    page set; its call is rebuilt from the pages that hold its units, and a page of that call that
    gave no unit is asked about once more, which adds no duplicate because it has no unit."""
    held = pages_with_units(units)
    stored = env.store.read_page_text(env.initiative_id)
    for source in env.sources:
        stale = [
            page.model_copy(update={"status": "read", "reason": None, "run_id": run_id})
            for page in stored.ordered(source.id)
            if (source.id, page.page_no) in held and (page.status != "read" or page.reason)
        ]
        if stale:
            env.store.put_pages(env.initiative_id, source.id, stale)
    recorded = {
        call.call_id
        for call in env.store.read_state(env.initiative_id).calls
        if call.status == "done"
    }
    by_call: dict[str, tuple[str, set[int], str]] = {}
    for unit in units:
        extra = unit.model_extra or {}
        call_id, made_in, whole = extra.get("call_id"), extra.get("run_id"), extra.get("call_pages")
        pair = _unit_page(unit)
        if not isinstance(call_id, str) or call_id in recorded or pair is None:
            continue
        _, pages, _ = by_call.setdefault(
            call_id, (pair[0], set(), made_in if isinstance(made_in, str) else run_id)
        )
        pages.add(pair[1])
        if isinstance(whole, list):
            pages.update(page for page in whole if isinstance(page, int))
    if by_call:
        env.store.record_calls(
            env.initiative_id,
            [
                CallRecord(
                    call_id=call_id,
                    source_id=source_id,
                    pages=sorted(pages),
                    status="done",
                    run_id=made_in,
                )
                for call_id, (source_id, pages, made_in) in sorted(by_call.items())
            ],
        )


def calls_to_run(env: Environment) -> list[CallPlan]:
    """The extraction calls still to be made: pages that have text, are not in a call that is done
    and hold no unit yet, in source order and page order. A page whose earlier call failed is
    included again; a page that already has units is never extracted a second time."""
    state = env.store.read_state(env.initiative_id)
    stored = env.store.read_page_text(env.initiative_id)
    done = {
        (call.source_id, page)
        for call in state.calls
        if call.status == "done"
        for page in call.pages
    } | pages_with_units(env.store.units(env.initiative_id, KIND_EVIDENCE))
    candidates: list[PageInput] = []
    for source in env.sources:
        for page in stored.ordered(source.id):
            if not page.lines or (source.id, page.page_no) in done:
                continue
            if page.status == "read" or page.reason == REASON_FAILED:
                candidates.append(PageInput(source.id, page.page_no, len(page.text)))
    return plan_calls(candidates, max_pages=P03_MAX_PAGES_PER_CALL, max_chars=P03_MAX_INPUT_CHARS)


def _pages_payload(call: CallPlan, pages: Mapping[int, StoredPage]) -> str:
    entries: list[JsonValue] = [
        {
            "source_id": call.source_id,
            "location": page_location(number),
            "mode": pages[number].mode,
            "text": pages[number].text,
        }
        for number in call.pages
    ]
    return json_input(entries)


def _reply_checks(
    reply: ParsedReply,
    call: CallPlan,
    rendered: RenderedPrompt,
    taken: Sequence[str],
) -> P03UnitsReply:
    """The checks that decide whether a reply is used at all. Any failure throws the reply away."""
    page = parsed(P03UnitsReply, reply)
    locations = {page_location(number) for number in call.pages}
    for unit in page.units:
        if unit.source_id != call.source_id or unit.location not in locations:
            raise ReplyProblem(
                "page_in_call",
                f"the unit {unit.temp_id} cites a page that is not one of the pages of this call",
            )
    duplicates = temp_ids_unique([unit.temp_id for unit in page.units])
    if duplicates:
        raise ReplyProblem("temp_ids_unique", duplicates[0].reason)
    pairs = [(unit.source_id, page_number(unit.location) or 0) for unit in page.units]
    full = capacity_findings(pairs, taken)
    if full:
        raise ReplyProblem("unit_id_capacity", full[0].reason)
    uncovered = coverage_pages_accounted(
        {call.source_id: sorted(locations)},
        {(unit.source_id, unit.location) for unit in page.units},
        {(item.source_id, item.location): item.reason for item in page.no_content_locations},
    )
    if uncovered:
        raise ReplyProblem(
            "coverage_pages_accounted", f"{uncovered[0].reason} ({uncovered[0].unit_ref})"
        )
    texts = {f"note {n}": note for n, note in enumerate(page.notes, start=1)}
    for n, item in enumerate(page.no_content_locations, start=1):
        texts[f"no-content reason {n}"] = item.reason
    problem = excluded_terms_problem(texts, rendered.forbidden_terms)
    if problem is not None:
        raise problem
    return page


def _unit_findings(
    ids: Sequence[str],
    page: P03UnitsReply,
    call: CallPlan,
    stored: Mapping[int, StoredPage],
    rendered: RenderedPrompt,
    known_sources: Sequence[str],
) -> VerifierRun:
    """Every check the prompt names, and the ones the plan adds, over the units of one call."""
    locations = {page_location(n): stored[n].text for n in call.pages}
    kinds = {(call.source_id, page_location(n)): stored[n].mode or "no_text" for n in call.pages}
    first = min(call.pages)
    # A variant is named by the source's own heading, which may be on an earlier page of this call
    # (the model sees only these pages); the pages up to and including the cited one are searched.
    upto = {
        (call.source_id, page_location(n)): "\n".join(
            stored[m].text for m in call.pages if first <= m <= n
        )
        for n in call.pages
    }
    here = {(call.source_id, location): text for location, text in locations.items()}
    pairs = list(zip(ids, page.units, strict=True))
    run = VerifierRun()
    if not pairs:
        # A call that proposed no unit is a valid empty result (a page of no content). Coverage
        # still has to account for its pages; the per-unit checks have nothing to look at.
        run.run_over_nothing(quote_ok, location_ok)
    for uid, unit in pairs:
        run.run(quote_ok, unit.quote, locations[unit.location], unit_ref=uid)
        run.run(location_ok, unit.quote, unit.location, locations, unit_ref=uid)
    run.findings.extend(unreadable_marker_findings([(uid, u.quote) for uid, u in pairs]))
    run.run(id_resolves, [(uid, u.source_id) for uid, u in pairs], known_sources, what="source")
    run.run(
        mode_matches_page,
        [UnitMode(uid, u.source_id, u.location, u.mode) for uid, u in pairs],
        kinds,
    )
    run.run(
        scope_scan_if_profile_sets_terms,
        {
            f"{uid} {field}": value
            for uid, u in pairs
            for field, value in (("subject", u.subject), ("variant", u.variant))
            if value
        },
        rendered.forbidden_terms,
    )
    run.run(
        variant_appears_in_page_heading,
        [UnitClaim(uid, u.source_id, u.location, u.variant) for uid, u in pairs],
        upto,
    )
    run.run(
        subject_appears_in_page_text,
        [UnitClaim(uid, u.source_id, u.location, u.subject) for uid, u in pairs],
        here,
    )
    run.run(
        coverage_pages_accounted,
        {call.source_id: sorted(locations)},
        {(u.source_id, u.location) for _, u in pairs},
        {(i.source_id, i.location): i.reason for i in page.no_content_locations},
    )
    run.run(
        unit_id_page_matches_location,
        [UnitLocation(uid, u.source_id, u.location) for uid, u in pairs],
    )
    return run


def _run_call(
    ctx: RunContext, env: Environment, work: Work, call: CallPlan, allocator: UnitIdAllocator
) -> CallRecord:
    stored = env.store.read_page_text(env.initiative_id)
    pages = {number: _page(stored, call.source_id, number) for number in call.pages}
    too_long = [n for n in call.pages if len(pages[n].text) > P03_MAX_PAGE_CHARS]
    if too_long:
        # One page is sent whole and never cut, so a page over the limit cannot be asked about: the
        # call fails without a model call and the page is listed Not Read with that reason.
        ctx.warn(
            f"The call {call.call_id} was not made: a page is longer than {P03_MAX_PAGE_CHARS} "
            "characters. It is listed Not Read."
        )
        _mark_pages(env, call, ctx.run_id, read=False, pages=pages, reason=REASON_TOO_LONG)
        return CallRecord(
            call_id=call.call_id,
            source_id=call.source_id,
            pages=list(call.pages),
            status="failed",
            reason=f"{REASON_TOO_LONG} (limit {P03_MAX_PAGE_CHARS} characters)",
            run_id=ctx.run_id,
        )
    rendered = ctx.render(
        PROMPT_UNITS,
        with_exercise(
            ctx,
            PROMPT_UNITS,
            {
                "sources_table": sources_table(env.sources),
                "pages_json": _pages_payload(call, pages),
            },
            env.exercise,
        ),
    )
    failed: list[FailedAsk] = []
    taken = [unit.id for unit in work.units]
    try:
        _, page = ask(
            ctx,
            rendered,
            max_tokens=MAX_TOKENS_UNITS,
            unit=call.call_id,
            check=lambda reply: _reply_checks(reply, call, rendered, taken),
            items_key="units",
            failed=failed,
        )
    except (AskFailed, RunFailed) as error:
        record_failures(work, failed)
        if isinstance(error, RunFailed) and _truncated(error) and len(call.pages) > 1:
            # The reply filled the whole output limit. It is thrown away, never repaired or cut:
            # the same pages are asked about again as two smaller calls (M5, 22 Nov 2026).
            ctx.warn(
                f"The reply for {call.call_id} was cut off at the output limit. "
                "Its pages are asked about again in two smaller calls."
            )
            return _run_halves(ctx, env, work, call, pages, allocator)
        if isinstance(error, RunFailed) and not call_failed(error) and not _truncated(error):
            raise
        rule = error.rule if isinstance(error, AskFailed) else error.kind
        detail = error.detail if isinstance(error, AskFailed) else error.message
        ctx.warn(f"The call {call.call_id} failed after retries ({rule}). Its pages are Not Read.")
        _mark_pages(env, call, ctx.run_id, read=False, pages=pages)
        return CallRecord(
            call_id=call.call_id,
            source_id=call.source_id,
            pages=list(call.pages),
            status="failed",
            reason=f"{FAILED_CALL_REASON} ({rule}: {detail})"[:300],
            run_id=ctx.run_id,
        )
    record_failures(work, failed)
    pairs = [(unit.source_id, page_number(unit.location) or 0) for unit in page.units]
    ids = allocator.assign(pairs)
    run = _unit_findings(ids, page, call, pages, rendered, [s.id for s in env.sources])
    verified = set(ctx.account(rendered, ids, run.findings, ran=run.names))
    new_units = []
    for uid, unit in zip(ids, page.units, strict=True):
        serial = serialised(pages[page_number(unit.location) or 0])
        index = line_index_of(unit.quote, serial)
        new_units.append(
            build_evidence_unit(
                unit_id=uid,
                source_id=unit.source_id,
                page_no=page_number(unit.location) or 0,
                quote=unit.quote,
                statement_kind=unit.kind,
                subject=unit.subject,
                variant=unit.variant,
                mode=unit.mode,
                legal_reference=unit.legal_reference,
                line_index=index,
                from_arrow=relation_from_arrow(index, serial),
                call_id=call.call_id,
                call_pages=call.pages,
                temp_id=unit.temp_id,
                run_id=ctx.run_id,
                created_by=creator(PROMPT_UNITS, rendered.version),
                findings=[f for f in run.findings if f.unit_ref == uid],
            )
        )
    work.units.extend(new_units)
    with env.writing():  # the shared lock; refuses if the baseline was frozen meanwhile
        env.store.replace_units(env.initiative_id, KIND_EVIDENCE, work.units)
    work.kept_units += len(verified)
    _mark_pages(env, call, ctx.run_id, read=True, pages=pages)
    work.sections.setdefault("no_content_locations", [])
    listed = work.sections["no_content_locations"]
    assert isinstance(listed, list)
    listed.extend(
        {"source_id": i.source_id, "location": i.location, "reason": i.reason}
        for i in page.no_content_locations
    )
    return CallRecord(
        call_id=call.call_id,
        source_id=call.source_id,
        pages=list(call.pages),
        status="done",
        run_id=ctx.run_id,
    )


def _truncated(error: RunFailed) -> bool:
    """The gateway stopped at max_tokens: the reply is not complete and cannot be used."""
    return error.kind == "truncated"


def _halves(call: CallPlan, pages: Mapping[int, StoredPage]) -> tuple[CallPlan, CallPlan]:
    """The same pages as two calls, the first half and the rest. Pages stay whole and in order."""
    middle = len(call.pages) // 2
    first, second = call.pages[:middle], call.pages[middle:]

    def part(numbers: tuple[int, ...]) -> CallPlan:
        return CallPlan(
            extract_call_id(call.source_id, numbers[0], numbers[-1]),
            call.source_id,
            numbers,
            sum(len(pages[n].text) for n in numbers),
        )

    return part(first), part(second)


def _run_halves(
    ctx: RunContext,
    env: Environment,
    work: Work,
    call: CallPlan,
    pages: Mapping[int, StoredPage],
    allocator: UnitIdAllocator,
) -> CallRecord:
    """Ask again about a call whose reply was cut off, as two smaller calls. Each half is recorded
    under its own id; the whole is `done` only when both halves are, so a half that failed is
    asked about again by a Retry and the other is not."""
    records = []
    for half in _halves(call, pages):
        record = _run_call(ctx, env, work, half, allocator)
        env.store.record_calls(env.initiative_id, [record])
        records.append(record)
    if all(record.status == "done" for record in records):
        return CallRecord(
            call_id=call.call_id,
            source_id=call.source_id,
            pages=list(call.pages),
            status="done",
            run_id=ctx.run_id,
        )
    reasons = "; ".join(f"{r.call_id}: {r.reason}" for r in records if r.status != "done")
    return CallRecord(
        call_id=call.call_id,
        source_id=call.source_id,
        pages=list(call.pages),
        status="failed",
        reason=reasons[:300],
        run_id=ctx.run_id,
    )


def _page(stored: PageTextFile, source_id: str, number: int) -> StoredPage:
    found = stored.page(source_id, number)
    if found is None:
        raise RunFailed(
            "page_missing",
            f"Page {number} of source {source_id} has no stored text.",
            retryable=True,
        )
    return found


def _mark_pages(
    env: Environment,
    call: CallPlan,
    run_id: str,
    *,
    read: bool,
    pages: Mapping[int, StoredPage],
    reason: str = REASON_FAILED,
) -> None:
    """After a call: its pages are read (clearing an earlier failure), or Not Read for `reason`
    (the call failed after retries, or a page is too long). The page text is kept either way."""
    updated = [
        pages[number].model_copy(
            update={
                "status": "read" if read else "not_read",
                "reason": None if read else reason,
                "run_id": run_id,
            }
        )
        for number in call.pages
    ]
    env.store.put_pages(env.initiative_id, call.source_id, updated)


def _log(work: Work, call: CallPlan, status: str, reason: str | None) -> dict[str, JsonValue]:
    return {
        "call_id": call.call_id,
        "prompt": PROMPT_UNITS,
        "source_id": call.source_id,
        "pages": list(call.pages),
        "chars": call.chars,
        "status": status,
        "reason": reason,
    }


def extract_units(ctx: RunContext, env: Environment, work: Work) -> None:
    """Stage 2a: run every call still to be made. Raises RunFailed, with Retry offered, when any
    call failed."""
    store = env.store
    work.units = store.units(env.initiative_id, KIND_EVIDENCE)
    allocator = UnitIdAllocator(unit.id for unit in work.units)
    settle_written_calls(env, ctx.run_id, work.units)
    plan = calls_to_run(env)
    work.parameters.update(
        {
            "p03_max_pages_per_call": P03_MAX_PAGES_PER_CALL,
            "p03_max_input_chars": P03_MAX_INPUT_CHARS,
            "serialiser_version": SERIALISER_VERSION,
        }
    )
    work.calls = [_log(work, call, "pending", None) for call in plan]
    work.keep(ctx)
    failed = 0
    for position, call in enumerate(plan):
        try:
            record = _run_call(ctx, env, work, call, allocator)
        except RunCancelled:
            rest = plan[position:]
            store.record_calls(
                env.initiative_id,
                [
                    CallRecord(
                        call_id=c.call_id,
                        source_id=c.source_id,
                        pages=list(c.pages),
                        status="cancelled",
                        run_id=ctx.run_id,
                    )
                    for c in rest
                ],
            )
            for index in range(position, len(plan)):
                work.calls[index] = _log(work, plan[index], "cancelled", None)
            work.keep(ctx)
            raise
        store.record_calls(env.initiative_id, [record])
        work.calls[position] = _log(work, call, record.status, record.reason)
        # A page too long for one request fails its call for good: a Retry cannot help, so it does
        # not fail the run. The page is listed Not Read and the call stays on the run record.
        failed += record.status == "failed" and not (record.reason or "").startswith(
            REASON_TOO_LONG
        )
        work.keep(ctx)
    if failed:
        raise RunFailed(
            "extraction_failed",
            f"{failed} of {len(plan)} extraction call(s) failed after retries, so their pages are "
            f"Not Read. {work.kept_units} verified unit(s) were kept. Retry runs again only the "
            "calls that failed.",
            retryable=True,
        )


__all__ = ["calls_to_run", "extract_units", "serialised"]
