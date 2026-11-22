"""The P-08 pipeline: Extract Roles, Rules and RACI (spec 05 DIS-20 to DIS-30; spec 02 AIS-11 to
AIS-13; the M6 amendments of 22 Nov 2026).

Three stages, named as the screen shows them, each a real step the product takes:
1. "Finding the roles"        p08.extract_roles: roles, their responsibilities and authority
                              statements, and the signature lines.
2. "Extracting the rules"     p08.extract_rules: the rules the sources state, each with a proposed
                              Must-Have.
3. "Assigning RACI"           p08.assign_raci: one row for every step of the process map and the
                              letters that are earned by a unit.

It runs on its own, after the analysis, once the analysis has built the process map. It reads
what the analysis stored and never changes it (stages 2 and 5 of P-03 are not touched). The model
proposes; scripts verify; a unit that fails its verifier is rejected, never repaired; a reply that
fails its own checks is thrown away and asked again, up to three asks in all.

`check_can_extract` is what a route calls FIRST. It refuses, with its reason, a run that must not
start: the reference initiative, a run already active, a process map not built yet, no evidence unit
or no step to work on, a source that is not known to be synthetic while the switch is off (R1), and
an extraction that has already finished. A start after a failed or cancelled run is a Retry: it runs
again only the stages that did not finish.
"""

from pathlib import Path
from typing import Final

from ai.runs import PipelineDef, RunContext, RunService, StageDef
from discover.errors import AllowListUnreadable
from discover.extract_work import (
    KIND_AUTHORITY,
    KIND_RESPONSIBILITY,
    KIND_ROLE,
    KIND_SIGNATURE,
    PIPELINE_ID,
    STAGE_RACI,
    STAGE_ROLES,
    STAGE_RULES,
    ExtractWork,
)
from discover.guard import DEFAULT_ALLOW_LIST_PATH, live_ai_decision
from discover.ingest import DiscoverIngest
from discover.pipeline import build_environment
from discover.prompt_inputs import usable_units
from discover.stage_raci import assign_raci
from discover.stage_roles import find_roles
from discover.stage_rules import extract_rules
from discover.stores import KIND_EVIDENCE, KIND_STEP, DiscoverStore
from discover.work import Environment
from frame.store import MapStore
from repository.interface import Repository
from repository.models import Unit

REFUSED_REFERENCE: Final = (
    "The loaded reference data is shown as it was recorded; roles, rules and RACI are not "
    "extracted from it again. Nothing was started."
)
REFUSED_ACTIVE: Final = "A run is already going on this initiative. Nothing was started."
REFUSED_NOT_ANALYSED: Final = (
    "The analysis has not built the process map yet. Run the analysis first. Nothing was started."
)
REFUSED_NO_EVIDENCE: Final = (
    "The analysis found no evidence unit in an As-Is source, so there is nothing to extract roles "
    "from. Nothing was started."
)
REFUSED_NO_STEPS: Final = (
    "The process map has no step that was not rejected, so there is no row to assign letters to. "
    "Nothing was started."
)
REFUSED_DONE: Final = (
    "Roles, rules and RACI were already extracted for this initiative, and a second extraction is "
    "not available in this version. Nothing was started."
)
STAGE_KEYS: Final = ("roles", "rules", "raci")


def _kept(units: list[Unit]) -> list[Unit]:
    return [unit for unit in units if unit.verification != "rejected" and unit.review != "rejected"]


def check_can_extract(
    *,
    repository: Repository,
    store: DiscoverStore,
    ingest: DiscoverIngest,
    runs: RunService,
    initiative_id: str,
    switch_on: bool,
    allow_list_path: Path = DEFAULT_ALLOW_LIST_PATH,
) -> str | None:
    """Why an extraction must not start now, or None when it may. Raises RecordNotFound when there
    is no such initiative. Nothing is changed."""
    if repository.get_initiative(initiative_id).reference:
        return REFUSED_REFERENCE
    if runs.has_active_run(initiative_id):
        return REFUSED_ACTIVE
    state = store.read_state(initiative_id)
    if "assembled" not in state.completed:
        return REFUSED_NOT_ANALYSED
    if all(key in state.completed for key in STAGE_KEYS):
        return REFUSED_DONE
    sources = ingest.list_sources(initiative_id)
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
    roles = {source.id: source.role for source in sources}
    if not usable_units(store.units(initiative_id, KIND_EVIDENCE), roles, as_is_only=True):
        return REFUSED_NO_EVIDENCE
    if not _kept(store.units(initiative_id, KIND_STEP)):
        return REFUSED_NO_STEPS
    return None


def build_extract_environment(
    *,
    store: DiscoverStore,
    ingest: DiscoverIngest,
    maps: MapStore,
    repository: Repository,
    initiative_id: str,
    switch_on: bool,
    allow_list_path: Path = DEFAULT_ALLOW_LIST_PATH,
) -> Environment:
    """The snapshot the run works from, read once when it starts: the same one the analysis
    takes (the sources, their inventory and the confirmed baseline)."""
    return build_environment(
        store=store,
        ingest=ingest,
        maps=maps,
        repository=repository,
        initiative_id=initiative_id,
        switch_on=switch_on,
        allow_list_path=allow_list_path,
    )


def _load(env: Environment, work: ExtractWork) -> None:
    """Read what the analysis stored, and what an earlier run of this one already stored."""
    iid = env.initiative_id
    work.units = usable_units(env.store.units(iid, KIND_EVIDENCE), env.roles, as_is_only=True)
    work.steps = _kept(env.store.units(iid, KIND_STEP))
    work.roles = sorted(env.store.units(iid, KIND_ROLE), key=lambda unit: unit.id)
    work.signatures = sorted(env.store.units(iid, KIND_SIGNATURE), key=lambda unit: unit.id)


def _done(env: Environment, key: str) -> bool:
    return key in env.store.read_state(env.initiative_id).completed


def roles_stage(ctx: RunContext, env: Environment, work: ExtractWork) -> None:
    ctx.checkpoint()
    work.parameters["live_ai"] = {
        "non_synthetic_sources": env.non_synthetic_sources,
        "switch_on": env.switch_on,
    }
    _load(env, work)
    if _done(env, "roles"):
        return
    find_roles(ctx, env, work)


def rules_stage(ctx: RunContext, env: Environment, work: ExtractWork) -> None:
    ctx.checkpoint()
    _load(env, work)
    if _done(env, "rules"):
        return
    extract_rules(ctx, env, work)


def raci_stage(ctx: RunContext, env: Environment, work: ExtractWork) -> None:
    ctx.checkpoint()
    _load(env, work)
    if _done(env, "raci"):
        return
    assign_raci(ctx, env, work)


def build_extract_pipeline(env: Environment) -> PipelineDef:
    """The three stages of the extraction, with a fresh `ExtractWork` for this run."""
    work = ExtractWork()
    return PipelineDef(
        PIPELINE_ID,
        (
            StageDef(STAGE_ROLES, lambda ctx: roles_stage(ctx, env, work)),
            StageDef(STAGE_RULES, lambda ctx: rules_stage(ctx, env, work)),
            StageDef(STAGE_RACI, lambda ctx: raci_stage(ctx, env, work)),
        ),
    )


__all__ = [
    "KIND_AUTHORITY",
    "KIND_RESPONSIBILITY",
    "REFUSED_ACTIVE",
    "REFUSED_DONE",
    "REFUSED_NOT_ANALYSED",
    "REFUSED_NO_EVIDENCE",
    "REFUSED_NO_STEPS",
    "REFUSED_REFERENCE",
    "STAGE_KEYS",
    "build_extract_environment",
    "build_extract_pipeline",
    "check_can_extract",
    "raci_stage",
    "roles_stage",
    "rules_stage",
]
