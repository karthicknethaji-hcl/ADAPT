"""Stage 1, "Reading the documents" (M5 plan sections 3a and 2 R4; spec 05 DIS-04, DIS-05; spec 02
AIS-15 to AIS-17).

Every page of every source is read or listed, never skipped:
- a page with a text layer is read by code: its lines are the lines of the PDF's text;
- a page with no usable text goes to `p02.transcribe_page`, one call per page,
  (asked about `env.concurrency` at a time, 23 Nov 2026) and its blocks are written out as page text
  by `serialise_blocks`. Its verification is forced to
  vision_spot_check_pending by code, whatever the model said (AIS-16);
- a page that could not be loaded or drawn, a page the model said it could not read, and a page
  whose call failed after retries are Not Read, with the reason, and listed.

A page already read in an earlier run of the same analysis is kept as it is (a Retry reads only what
is not yet read). Cancel stops at the next call boundary; the pages read so far are kept.
"""

import threading
from dataclasses import dataclass
from typing import Final, Literal

from ai.gateway import ImageInput
from ai.prompt_loader import RenderedPrompt
from ai.runs import RunContext
from ai.runs.context import ParsedReply
from ai.runs.models import RunFailed
from ai.verifiers.discover_units import (
    VISION_SPOT_CHECK_PENDING,
    UnitStatus,
    status_forced_to_vision_spot_check_pending_by_code,
)
from ai.verifiers.ran import VerifierRun
from discover.asks import (
    AskFailed,
    FailedAsk,
    ask,
    call_failed,
    excluded_terms_problem,
    parsed,
)
from discover.assemble import creator
from discover.batching import PRESSURE_KINDS, BatchEngine, Task
from discover.errors import PageNotRendered, SourceRefused
from discover.models import PageRecord, SourceRecord
from discover.page_text import page_location, read_text_pages
from discover.pdf_pages import render_page_png
from discover.plan import transcribe_call_id
from discover.replies import P02Reply
from discover.serialise import SERIALISER_VERSION, Block, serialise_blocks
from discover.stores import (
    REASON_FAILED,
    REASON_UNREADABLE,
    StoredLine,
    StoredPage,
    StoredRegion,
)
from discover.work import MAX_TOKENS_CEILING, MAX_TOKENS_PAGE, PROMPT_PAGE, Environment, Work
from repository.errors import RecordNotFound, RepositoryError

PNG: Final = "image/png"


def _not_read(
    record: PageRecord, reason: str, *, mode: Literal["vision"] | None, run_id: str
) -> StoredPage:
    return StoredPage(
        page_no=record.page_no,
        mode=mode,
        status="not_read",
        reason=reason,
        serialiser_version=SERIALISER_VERSION,
        run_id=run_id,
    )


def needs_transcription(record: PageRecord, stored: StoredPage | None) -> bool:
    """A page with no text layer that is not yet transcribed, or whose earlier call failed. A page
    the model said it could not read is final: asking again of the same image is not a Retry."""
    if record.kind != "no_text":
        return False
    if stored is None:
        return True
    return stored.status == "not_read" and stored.reason == REASON_FAILED


def _read_pdf(env: Environment, source: SourceRecord) -> bytes:
    try:
        return env.repository.read_upload(env.initiative_id, source.stored_name)
    except RecordNotFound, RepositoryError:
        raise RunFailed(
            "source_missing",
            f"The stored file of source {source.id} could not be read, so it cannot be analysed. "
            "Nothing was changed.",
            retryable=True,
        ) from None


def _store_text_and_unreadable(
    env: Environment, source: SourceRecord, data: bytes, run_id: str
) -> None:
    """Pages that need no call: text pages are read, unreadable pages are listed. One write."""
    stored = env.store.read_page_text(env.initiative_id)
    records = env.inventory[source.id]
    wanted = [
        r.page_no for r in records if r.kind == "text" and stored.page(source.id, r.page_no) is None
    ]
    try:
        text_pages = read_text_pages(data, wanted)
    except SourceRefused:
        raise RunFailed(
            "source_unreadable",
            f"The stored file of source {source.id} could not be read as a PDF now. Nothing was "
            "changed.",
            retryable=True,
        ) from None
    fresh: list[StoredPage] = []
    for record in records:
        if stored.page(source.id, record.page_no) is not None:
            continue
        if record.kind == "unreadable":
            fresh.append(_not_read(record, REASON_UNREADABLE, mode=None, run_id=run_id))
        elif record.kind == "text":
            page = text_pages.get(record.page_no)
            if page is None:
                fresh.append(_not_read(record, REASON_UNREADABLE, mode=None, run_id=run_id))
                continue
            fresh.append(
                StoredPage(
                    page_no=record.page_no,
                    mode="text",
                    status="read",
                    lines=[StoredLine(text=line.text, kind=line.kind) for line in page.lines],
                    serialiser_version=SERIALISER_VERSION,
                    run_id=run_id,
                )
            )
    if fresh:
        env.store.put_pages(env.initiative_id, source.id, fresh)


_FAILURES_LOCK = threading.Lock()


def record_failures(work: Work, failed: list[FailedAsk]) -> None:
    """The asks that were thrown away go on the run: by call and temporary id, with the rule. Worker
    threads call it, so the list is changed under a lock."""
    with _FAILURES_LOCK:
        for item in failed:
            work.failed_asks.append(
                {
                    "call": item.call,
                    "unit": item.unit,
                    "temp_ids": list(item.temp_ids),
                    "rule": item.rule,
                    "detail": item.detail,
                }
            )
    failed.clear()


def _check_page(rendered: RenderedPrompt, reply: ParsedReply) -> P02Reply:
    page = parsed(P02Reply, reply)
    texts = {f"note {n}": note for n, note in enumerate(page.notes, start=1)}
    for n, region in enumerate(page.unreadable_regions, start=1):
        texts[f"region {n} description"] = region.description
        texts[f"region {n} reason"] = region.reason
    problem = excluded_terms_problem(texts, rendered.forbidden_terms)
    if problem is not None:
        raise problem
    return page


def _blocks(page: P02Reply) -> list[Block]:
    return [
        Block(
            kind=block.kind,
            text=block.text,
            rows=None if block.rows is None else tuple(tuple(row) for row in block.rows),
            from_text=block.from_text,
            to_text=block.to_text,
            covered_or_illegible=block.covered_or_illegible,
            lane=block.lane,
            label=block.label,
        )
        for block in page.blocks
    ]


def _stored_transcription(
    page: P02Reply, record: PageRecord, version: int, run_id: str
) -> StoredPage:
    """The page record of a transcribed page. A page the model could not read is Not Read; any
    other is read, and its verification is forced to pending by code (AIS-16)."""
    regions = [
        StoredRegion(description=r.description, reason=r.reason) for r in page.unreadable_regions
    ]
    lines = (
        [
            StoredLine(text=line.text, kind=line.kind)
            for line in serialise_blocks(_blocks(page)).lines
        ]
        if page.readable
        else []
    )
    return StoredPage(
        page_no=record.page_no,
        mode="vision",
        status="read" if page.readable else "not_read",
        reason=None if page.readable else REASON_UNREADABLE,
        lines=lines,
        serialiser_version=SERIALISER_VERSION,
        partly_read_regions=len(regions),
        unreadable_regions=regions,
        notes=list(page.notes),
        overall_confidence=page.overall_confidence,
        verification=VISION_SPOT_CHECK_PENDING if page.readable else None,
        no_process_content=page.no_process_content,
        created_by=creator(PROMPT_PAGE, version),
        run_id=run_id,
    )


@dataclass(frozen=True)
class _PageAsked:
    """What a worker brings back for one page: the prompt and the reply that passed its checks."""

    source: SourceRecord
    record: PageRecord
    call_id: str
    rendered: RenderedPrompt
    page: P02Reply


@dataclass(frozen=True)
class _PageFailed:
    """A page that gives no text: it is stored Not Read for `reason`."""

    source: SourceRecord
    record: PageRecord
    reason: str
    mode: Literal["vision"] | None
    warning: str | None


def _ask_page(
    ctx: RunContext,
    env: Environment,
    work: Work,
    source: SourceRecord,
    data: bytes,
    record: PageRecord,
) -> _PageAsked | _PageFailed:
    """Worker part of one page: draw it, ask the model, check the reply. Stores nothing. Raises
    RunFailed for pushback from the API (the batch engine waits and asks again)."""
    location = page_location(record.page_no)
    call_id = transcribe_call_id(source.id, record.page_no)
    try:
        png = render_page_png(data, record.page_no)
    except PageNotRendered, SourceRefused:
        return _PageFailed(source, record, REASON_UNREADABLE, None, None)
    rendered = ctx.render(PROMPT_PAGE, {"source_id": source.id, "page_id": location})
    failed: list[FailedAsk] = []
    try:
        _, page = ask(
            ctx,
            rendered,
            max_tokens=MAX_TOKENS_PAGE,
            max_tokens_ceiling=MAX_TOKENS_CEILING,
            unit=call_id,
            check=lambda reply: _check_page(rendered, reply),
            images=[ImageInput(media_type=PNG, data=png)],
            failed=failed,
        )
    except (AskFailed, RunFailed) as error:
        record_failures(work, failed)
        if isinstance(error, RunFailed):
            if call_failed(error) and error.kind in PRESSURE_KINDS:
                raise
            # A reply cut off at the output limit cannot be used and would be cut off again: it
            # fails this page only (Not Read, listed), not the run, as it does for an extraction
            # call.
            if not call_failed(error) and error.kind != "truncated":
                raise
        what = error.rule if isinstance(error, AskFailed) else error.kind
        return _PageFailed(
            source,
            record,
            REASON_FAILED,
            "vision",
            f"Page {location} of {source.id} could not be transcribed ({what}).",
        )
    record_failures(work, failed)
    return _PageAsked(source, record, call_id, rendered, page)


def _commit_page(
    ctx: RunContext, env: Environment, work: Work, result: _PageAsked | _PageFailed
) -> None:
    """Coordinator part of one page: the check of its stored state, then the page is stored."""
    if isinstance(result, _PageFailed):
        if result.warning:
            ctx.warn(result.warning)
        env.store.put_pages(
            env.initiative_id,
            result.source.id,
            [_not_read(result.record, result.reason, mode=result.mode, run_id=ctx.run_id)],
        )
        return
    source, record, call_id = result.source, result.record, result.call_id
    location = page_location(record.page_no)
    ref = f"{source.id}/{location}"
    stored_page = _stored_transcription(result.page, record, result.rendered.version, ctx.run_id)
    # The check runs on the state the page record is about to be stored in (M5 review, finding 9),
    # not on a constant, so a fault in how the record is built is caught. A page the model could
    # not read has no verification to check.
    run = VerifierRun()
    states = (
        []
        if stored_page.verification is None and stored_page.status == "not_read"
        else [UnitStatus(ref, stored_page.mode or "text", stored_page.verification or "none")]
    )
    run.run(status_forced_to_vision_spot_check_pending_by_code, states)
    verified = ctx.account(result.rendered, [ref], run.findings, ran=run.names)
    if states and ref not in verified:
        # A record that fails its own check is not kept as read: the page is listed Not Read and
        # the rejection stays on the run. Nothing is repaired.
        ctx.warn(f"Page {location} of {source.id} was not kept: its stored state failed a check.")
        env.store.put_pages(
            env.initiative_id,
            source.id,
            [_not_read(record, REASON_FAILED, mode="vision", run_id=ctx.run_id)],
        )
        return
    env.store.put_pages(env.initiative_id, source.id, [stored_page])
    work.kept_pages += 1
    work.transcribed.append(call_id)
    work.keep(ctx)


def _page_task(
    ctx: RunContext,
    env: Environment,
    work: Work,
    source: SourceRecord,
    data: bytes,
    record: PageRecord,
) -> Task:
    def run() -> object:
        return _ask_page(ctx, env, work, source, data, record)

    def commit(result: object) -> None:
        assert isinstance(result, (_PageAsked, _PageFailed))
        _commit_page(ctx, env, work, result)

    def give_up(reason: str) -> None:
        kind = reason.rsplit(": ", 1)[-1]
        location = page_location(record.page_no)
        failure = _PageFailed(
            source,
            record,
            REASON_FAILED,
            "vision",
            f"Page {location} of {source.id} could not be transcribed ({kind}).",
        )
        _commit_page(ctx, env, work, failure)

    call_id = transcribe_call_id(source.id, record.page_no)
    return Task(call_id, 1, run, commit, lambda: None, give_up)


def read_documents(ctx: RunContext, env: Environment, work: Work) -> None:
    """Stage 1 of the analysis. The pages that need the model are asked about `env.concurrency`
    at a time; what is stored is written one page at a time, by this thread."""
    env.store.record_run(env.initiative_id, ctx.run_id)
    jobs: list[tuple[SourceRecord, bytes, PageRecord]] = []
    for source in env.sources:
        data = _read_pdf(env, source)
        _store_text_and_unreadable(env, source, data, ctx.run_id)
        for record in env.inventory[source.id]:
            ctx.checkpoint()
            stored = env.store.read_page_text(env.initiative_id).page(source.id, record.page_no)
            if needs_transcription(record, stored):
                jobs.append((source, data, record))
    if jobs:
        tasks = [_page_task(ctx, env, work, source, data, record) for source, data, record in jobs]
        BatchEngine(ctx, concurrency=env.concurrency).run(tasks)
        work.transcribed.sort()  # the order of the pages, whichever call finished first
    work.keep(ctx)


__all__ = ["needs_transcription", "read_documents", "record_failures"]
