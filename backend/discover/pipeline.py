"""The P-03 pipeline: analyse the documents of an initiative (spec 05 DIS-08, DIS-09; spec 02 AIS-11
to AIS-13; M5 plan sections 2 and 3).

Five stages, named exactly as the screen shows them, and each one is a real step the product takes:
1. "Reading the documents"                 pages with a text layer are read by code, pages with none
                                           are transcribed by p02 (one call per page), pages that
                                           cannot be read are listed Not Read.
2. "Extracting steps and roles"            p03.extract_evidence_units in calls of consecutive pages
                                           of one source, then p03.propose_stages_and_lanes, then
                                           p03.extract_steps.
3. "Building the process map"              no model call: the stages, lanes, steps and flows that
                                           passed their checks are stored. Handovers and control
                                           points are NOT stored: they are derived on read.
4. "Linking steps to the capability map"   p06 against the confirmed baseline map; each unit's
                                           placement is stored with the map version.
5. "Finding gaps and unknowns"             p07: Not Supplied and Difference items. Not Read and
                                           Outside the Map are derived on read, never stored.

The model proposes; scripts verify; a unit that fails its verifier is rejected, never repaired; a
reply that fails its own checks is thrown away and asked again, up to three asks in all.

`check_can_start` is what a route calls FIRST. It refuses, with its reason, a run that must not
start: the reference initiative, a run already active, no As-Is source, a source that is not known
to be synthetic while the switch is off (R1), no confirmed Frame baseline, unread pages not
acknowledged (DIS-06), an analysis that has already completed, or sources changed after the process
map was built. A start after a failed or cancelled run is a Retry: it runs again only the calls that
failed or were cancelled.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Final

from ai.runs import PipelineDef, RunContext, RunService, StageDef
from discover.assemble import build_dispute
from discover.errors import AllowListUnreadable
from discover.guard import DEFAULT_ALLOW_LIST_PATH, live_ai_decision
from discover.ingest import DiscoverIngest
from discover.prefetch import Prefetch
from discover.prompt_inputs import exercise_input
from discover.stage_items import ItemsAsked, ask_items, find_open_items
from discover.stage_link import LinkAsked, ask_link, link_units
from discover.stage_read import read_documents
from discover.stage_stages import propose_stages_and_lanes
from discover.stage_steps import extract_steps
from discover.stage_units import extract_units
from discover.stores import KIND_FLOW, KIND_STEP, DiscoverStore, LanesFile, StagesFile
from discover.work import (
    PIPELINE_ID,
    STAGE_BUILDING,
    STAGE_EXTRACTING,
    STAGE_FINDING,
    STAGE_LINKING,
    STAGE_READING,
    Environment,
    Work,
    confirmed_baseline,
    sources_fingerprint,
)
from frame.store import MapStore
from repository.interface import Repository

STAGE_NAMES: Final = (
    STAGE_READING,
    STAGE_EXTRACTING,
    STAGE_BUILDING,
    STAGE_LINKING,
    STAGE_FINDING,
)

# Refusals. Each says what is wrong and that nothing was started. The R1 text is the guard's own.
REFUSED_REFERENCE: Final = (
    "The loaded reference data is not analysed again; it is shown as it was recorded. "
    "Nothing was started."
)
REFUSED_ACTIVE: Final = "An analysis is already running on this initiative. Nothing was started."
REFUSED_NO_AS_IS: Final = (
    "Add at least one source with the role As-Is before starting. Nothing was started."
)
REFUSED_NO_BASELINE: Final = (
    "Confirm the capability map baseline in Frame before starting. Nothing was started."
)
REFUSED_UNREAD: Final = (
    "Acknowledge the pages that cannot be read before starting. Nothing was started."
)
REFUSED_COMPLETED: Final = (
    "The analysis of this initiative has already completed, and a second full run is not "
    "available in this version. Nothing was started."
)
REFUSED_CHANGED: Final = (
    "Sources were added or their roles changed after the process map was built, and a second full "
    "run is not available in this version. Nothing was started."
)
ALL_STAGES_DONE: Final = ("assembled", "linked", "items")


def unreadable_pages(ingest: DiscoverIngest, initiative_id: str) -> dict[str, list[int]]:
    """The pages of the inventory that cannot be loaded or drawn, by source (DIS-05, DIS-06)."""
    report = ingest.coverage(initiative_id)
    return {c.source_id: list(c.unreadable_pages) for c in report.per_source if c.unreadable_pages}


def check_can_start(
    *,
    repository: Repository,
    store: DiscoverStore,
    ingest: DiscoverIngest,
    maps: MapStore,
    runs: RunService,
    initiative_id: str,
    switch_on: bool,
    allow_list_path: Path = DEFAULT_ALLOW_LIST_PATH,
) -> str | None:
    """Why an analysis must not start now, or None when it may. Raises RecordNotFound when there is
    no such initiative. Nothing is changed."""
    if repository.get_initiative(initiative_id).reference:
        return REFUSED_REFERENCE
    if runs.has_active_run(initiative_id):
        return REFUSED_ACTIVE
    sources = ingest.list_sources(initiative_id)
    if not any(source.role == "As-Is" for source in sources):
        return REFUSED_NO_AS_IS
    try:
        decision = live_ai_decision(
            [source.sha256 for source in sources],
            switch_on=switch_on,
            allow_list_path=allow_list_path,
        )
    except AllowListUnreadable as error:
        return str(error)
    if not decision.allowed:
        return decision.reason
    if confirmed_baseline(maps, initiative_id) is None:
        return REFUSED_NO_BASELINE
    unread = unreadable_pages(ingest, initiative_id)
    if unread:
        state = store.read_state(initiative_id)
        acknowledged = state.unread_acknowledged
        covered = acknowledged.pages if acknowledged is not None else {}
        if any(set(pages) - set(covered.get(source, [])) for source, pages in unread.items()):
            return REFUSED_UNREAD
    state = store.read_state(initiative_id)
    if all(stage in state.completed for stage in ALL_STAGES_DONE):
        return REFUSED_COMPLETED
    if "assembled" in state.completed and state.inputs_fingerprint != sources_fingerprint(sources):
        return REFUSED_CHANGED
    return None


def build_environment(
    *,
    store: DiscoverStore,
    ingest: DiscoverIngest,
    maps: MapStore,
    repository: Repository,
    initiative_id: str,
    switch_on: bool,
    allow_list_path: Path = DEFAULT_ALLOW_LIST_PATH,
) -> Environment:
    """The snapshot a run works from, read once when it starts (see work.py). The caller has
    called `check_can_start`; a missing baseline is still refused here, with the same words."""
    baseline = confirmed_baseline(maps, initiative_id)
    if baseline is None:
        raise StartRefused(REFUSED_NO_BASELINE)
    sources = tuple(ingest.list_sources(initiative_id))
    decision = live_ai_decision(
        [source.sha256 for source in sources], switch_on=switch_on, allow_list_path=allow_list_path
    )
    return Environment(
        repository=repository,
        store=store,
        initiative_id=initiative_id,
        exercise=_exercise_text(repository, initiative_id),
        sources=sources,
        inventory={
            source.id: tuple(ingest.list_pages(initiative_id, source.id)) for source in sources
        },
        baseline=baseline,
        non_synthetic_sources=decision.non_synthetic_count,
        switch_on=decision.switch_on,
    )


def _exercise_text(repository: Repository, initiative_id: str) -> str:
    """What the user wrote in New Initiative, as a prompt input. A record with no Frame text gives
    "Not provided" parts, never an invented one."""
    frame = repository.get_initiative(initiative_id).frame or {}
    inputs = frame.get("inputs")
    fields = inputs if isinstance(inputs, dict) else {}
    about, extra = fields.get("exercise_about"), fields.get("extra_context")
    return exercise_input(
        about if isinstance(about, str) else "", extra if isinstance(extra, str) else ""
    )


class StartRefused(Exception):
    """An analysis was not started, and why. `str(error)` is safe to show."""


def reading_stage(ctx: RunContext, env: Environment, work: Work) -> None:
    """Stage 1."""
    # A Retry carries on from the run before it: what that run kept is part of the total.
    work.kept_before = ctx.snapshot().kept or 0
    work.parameters["live_ai"] = {
        "non_synthetic_sources": env.non_synthetic_sources,
        "switch_on": env.switch_on,
    }
    read_documents(ctx, env, work)


def extracting_stage(ctx: RunContext, env: Environment, work: Work) -> None:
    """Stage 2: the units, then the stages and lanes, then the steps. When the process map was
    already built by an earlier run, only the units still missing are extracted."""
    extract_units(ctx, env, work)
    _start_early_calls(ctx, env, work)
    try:
        if "assembled" in env.store.read_state(env.initiative_id).completed:
            return
        ctx.checkpoint()
        propose_stages_and_lanes(ctx, env, work)
        work.keep(ctx)
        ctx.checkpoint()
        extract_steps(ctx, env, work)
        work.keep(ctx)
    except BaseException:
        if work.prefetch is not None:
            work.prefetch.close()  # a failed or cancelled stage does not wait for them
        raise


def _start_early_calls(ctx: RunContext, env: Environment, work: Work) -> None:
    """With more than one call allowed at a time, the calls of stages 4 and 5 start now: they read
    only the evidence units, which are final, so they run beside the stages and steps calls (see
    discover/prefetch.py). Nothing is stored until their own stage takes the reply."""
    if env.concurrency < 2:
        return
    completed = env.store.read_state(env.initiative_id).completed
    units = list(work.units)
    jobs: dict[str, Callable[[], object]] = {}
    if "linked" not in completed:
        jobs["link"] = lambda: ask_link(ctx, env, work, units)
    if "items" not in completed:
        jobs["items"] = lambda: ask_items(ctx, env, work, units)
    if jobs:
        work.prefetch = Prefetch(jobs)


def building_stage(ctx: RunContext, env: Environment, work: Work) -> None:
    """Stage 3: no model call. The stages, lanes, steps and flows that were proposed and checked are
    stored (a rejected one is stored too, as rejected, and never used). Handovers and control
    points are NOT stored: they are derived on read. When the process map was already built by an
    earlier run, nothing is rewritten."""
    ctx.checkpoint()
    store, initiative_id = env.store, env.initiative_id
    if "assembled" in store.read_state(initiative_id).completed:
        return
    with env.writing():  # the shared lock; refuses if the baseline was frozen meanwhile
        store.write_stages(
            initiative_id,
            StagesFile(
                stages=work.stage_records,
                disputes=[build_dispute(topic, ids) for topic, ids in work.disputes],
            ),
        )
        store.write_lanes(initiative_id, LanesFile(lanes=work.lane_records))
        store.replace_units(initiative_id, KIND_STEP, work.steps)
        store.replace_units(initiative_id, KIND_FLOW, work.flows)
        store.mark_complete(
            initiative_id, "assembled", fingerprint=sources_fingerprint(env.sources)
        )
    rejected_steps = {s.id for s in work.steps if s.verification == "rejected"}
    work.kept_assembled = (
        sum(1 for s in work.stage_records if s.verification == "verified")
        + sum(1 for lane in work.lane_records if lane.verification == "verified")
        + sum(1 for s in work.steps if s.verification != "rejected")
        + sum(
            1
            for flow in work.flows
            if (flow.model_extra or {}).get("from_id") not in rejected_steps
            and (flow.model_extra or {}).get("to_id") not in rejected_steps
        )
    )
    work.keep(ctx)


def linking_stage(ctx: RunContext, env: Environment, work: Work) -> None:
    """Stage 4: p06 against the confirmed baseline. Skipped when an earlier run linked the units."""
    ctx.checkpoint()
    if "linked" in env.store.read_state(env.initiative_id).completed:
        return
    early = work.prefetch.take(ctx, "link") if work.prefetch is not None else None
    link_units(ctx, env, work, early if isinstance(early, LinkAsked) else None)


def finding_stage(ctx: RunContext, env: Environment, work: Work) -> None:
    """Stage 5: p07. Skipped when an earlier run found the items."""
    ctx.checkpoint()
    if "items" in env.store.read_state(env.initiative_id).completed:
        return
    early = work.prefetch.take(ctx, "items") if work.prefetch is not None else None
    try:
        find_open_items(ctx, env, work, early if isinstance(early, ItemsAsked) else None)
    finally:
        if work.prefetch is not None:
            work.prefetch.close()


def build_pipeline(env: Environment) -> PipelineDef:
    """The five stages of the analysis, with a fresh `Work` for this run."""
    work = Work()
    return PipelineDef(
        PIPELINE_ID,
        (
            StageDef(STAGE_READING, lambda ctx: reading_stage(ctx, env, work)),
            StageDef(STAGE_EXTRACTING, lambda ctx: extracting_stage(ctx, env, work)),
            StageDef(STAGE_BUILDING, lambda ctx: building_stage(ctx, env, work)),
            StageDef(STAGE_LINKING, lambda ctx: linking_stage(ctx, env, work)),
            StageDef(STAGE_FINDING, lambda ctx: finding_stage(ctx, env, work)),
        ),
        carries_on=True,  # a Retry carries on from the run before it, counts and kept total
    )


__all__ = [
    "ALL_STAGES_DONE",
    "PIPELINE_ID",
    "REFUSED_ACTIVE",
    "REFUSED_CHANGED",
    "REFUSED_COMPLETED",
    "REFUSED_NO_AS_IS",
    "REFUSED_NO_BASELINE",
    "REFUSED_REFERENCE",
    "REFUSED_UNREAD",
    "STAGE_NAMES",
    "StartRefused",
    "build_environment",
    "build_pipeline",
    "building_stage",
    "finding_stage",
    "linking_stage",
    "check_can_start",
    "extracting_stage",
    "reading_stage",
    "unreadable_pages",
]
