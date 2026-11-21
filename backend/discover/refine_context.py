"""The context Refine with AI is given and the facts its proposals are checked against (M5 plan
sections 2 and 4; spec 02 AIS-18, AIS-19, section 4.7; the p12.refine_process prompt).

The context is built BY THE SYSTEM from stored data, never by the model: the steps in scope (lane,
stage, order, basis, confidence, unit ids), the stages and lanes, and the units those steps cite
(id, location, quote). Pure: nothing here reads a file, the clock or the network; `read_map` is the
one function that reads, through the stores the Discover service already uses.

Small decisions taken here, each [P] (a proposal, not agreed):
- [P] Scope "all" is every step that is not rejected, resolved when the request is asked and kept on
  the run as the listed ids. A scope that names a step that does not exist or one that is rejected
  is refused whole, in plain words, rather than shortened without saying so.
- [P] The units the model is shown, and so the only units a proposal may cite, are the units the
  steps in scope cite, less the units that are rejected. The prompt says "the units they cite"; a
  unit no step cites cannot be named by a proposal, which narrows what an `add_step` can ever cite.
  A v2 context that also lists units no step uses is for Nethaji to decide.
- [P] "order" is each step's successors among the steps in scope, from the flows that are not
  removed. A flow to a step outside the scope is not shown, so the model is not pointed at a step
  it may not touch.
- [P] Lane and stage names offered for a reassignment are the data's own, without the lane that
  stands for "role not stated": a proposal to move a step into "not stated" is never offered.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Final

from pydantic import JsonValue

from ai.prompt_loader import json_input
from discover import live_views
from discover.edit_errors import EditConflict
from discover.ingest import DiscoverIngest
from discover.map_context import MapContext, load_live, load_reference
from discover.models import SourceRecord
from discover.refine_errors import NOTHING_CHANGED, RefineRefused
from discover.refine_store import StoredScope
from discover.stores import DiscoverStore
from discover.views import LaneView, StepView
from repository.errors import RecordNotFound
from repository.interface import Repository
from repository.models import Unit

ALL_STEPS_LABEL: Final = "All steps"
NO_MAP_YET: Final = "There is no process map to refine yet." + NOTHING_CHANGED
SCOPE_NOT_ON_MAP: Final = "The chosen scope is not on the process map." + NOTHING_CHANGED
SCOPE_REJECTED: Final = "A rejected step cannot be refined. Choose steps that are not rejected."
NOTHING_IN_SCOPE: Final = "There are no steps to refine in this scope." + NOTHING_CHANGED
NOT_STATED: Final = "Not stated in source"


def read_map(repository: Repository, store: DiscoverStore, initiative_id: str) -> MapContext:
    """The process map as stored, for the reference initiative and an analysed one alike. Raises
    RecordNotFound for an initiative that does not exist and EditConflict when there is no map."""
    record = repository.get_initiative(initiative_id)
    if record.reference:
        try:
            return load_reference(repository, initiative_id)
        except RecordNotFound as error:
            if error.what == "initiative":
                raise
            raise EditConflict(NO_MAP_YET) from None  # the reference data was not loaded
    if "assembled" not in store.read_state(initiative_id).completed:
        raise EditConflict(NO_MAP_YET)
    return load_live(repository, store, initiative_id)


def sources_of(
    repository: Repository, ingest: DiscoverIngest, initiative_id: str
) -> list[SourceRecord]:
    """The sources an initiative holds that were added to it. The reference initiative holds none of
    its own (its `sources` record is the loader's, in another shape), so it sends no page and no
    source role is known for it."""
    if repository.get_initiative(initiative_id).reference:
        return []
    return ingest.list_sources(initiative_id)


# --- the scope ------------------------------------------------------------------------------------


def step_ids_in_scope(ctx: MapContext, scope: StoredScope) -> list[str]:
    """The ids of the steps a request is about, in the map's order. Raises RefineRefused."""
    live = [step for step in ctx.steps if step.review != "rejected"]
    if scope.ids == "all":
        chosen = [step.id for step in live]
    else:
        named = list(dict.fromkeys(scope.ids))
        known = {step.id: step for step in ctx.steps}
        if any(step_id not in known for step_id in named):
            raise RefineRefused(SCOPE_NOT_ON_MAP)
        if any(known[step_id].review == "rejected" for step_id in named):
            raise RefineRefused(SCOPE_REJECTED + NOTHING_CHANGED)
        chosen = [step.id for step in ctx.steps if step.id in named]
    if not chosen:
        raise RefineRefused(NOTHING_IN_SCOPE)
    return chosen


def scope_label(ctx: MapContext, scope: StoredScope, step_ids: Sequence[str]) -> str:
    """ "All steps", or each chosen step as "<id> <label>"."""
    if scope.ids == "all":
        return ALL_STEPS_LABEL
    by_id = {step.id: step for step in ctx.steps}
    return "; ".join(
        f"{step_id} {by_id[step_id].label}" if step_id in by_id else step_id for step_id in step_ids
    )


# --- names ----------------------------------------------------------------------------------------


def lane_name(ctx: MapContext, step: StepView) -> str | None:
    for lane in ctx.lanes:
        if lane.id == step.lane_id and lane.variant in (None, step.variant):
            return lane.name
    return None


def stage_name(ctx: MapContext, stage_id: str | None) -> str | None:
    return next((stage.name for stage in ctx.stages if stage.id == stage_id), None)


def named_lanes(ctx: MapContext, variant: str | None = None) -> list[LaneView]:
    """The lanes a step of this variant may be moved to (every lane when no variant is given),
    without the lane that stands for a role the source does not name."""
    return [
        lane
        for lane in ctx.lanes
        if not lane.not_stated and (variant is None or lane.variant in (None, variant))
    ]


def lane_choices(ctx: MapContext, variant: str | None = None) -> set[str]:
    """Lane names and ids a proposal may use for a step of this variant."""
    lanes = named_lanes(ctx, variant)
    return {lane.name for lane in lanes} | {lane.id for lane in lanes}


def stage_choices(ctx: MapContext) -> set[str]:
    return {stage.name for stage in ctx.stages} | {stage.id for stage in ctx.stages}


def canonical_stage(ctx: MapContext, value: str | None) -> str | None:
    """A stage given by id or by name, as its name; the value itself when it is neither (the stage
    check then refuses it)."""
    if value is None:
        return None
    wanted = " ".join(value.split())
    for stage in ctx.stages:
        if wanted in (stage.id, stage.name):
            return stage.name
    return value


# --- what is checked against ----------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Facts:
    """What a proposal is checked against: the steps in scope and the units they cite. `units` are
    the cited units that can be cited (not rejected); the three maps are the ones the verifiers
    take."""

    scope_ids: tuple[str, ...]
    units: Mapping[str, Unit]
    unit_source: Mapping[str, str]
    unit_texts: Mapping[str, str]
    source_role: Mapping[str, str]


def facts_for(ctx: MapContext, step_ids: Sequence[str], roles: Mapping[str, str]) -> Facts:
    by_id = {unit.id: unit for unit in ctx.evidence}
    wanted = set(step_ids)
    cited: dict[str, Unit] = {}
    for step in ctx.steps:
        if step.id not in wanted:
            continue
        for unit_id in step.unit_ids or ():
            unit = by_id.get(unit_id)
            if unit is None or unit.review == "rejected" or unit.verification == "rejected":
                continue
            cited[unit_id] = unit
    return Facts(
        scope_ids=tuple(step_ids),
        units=cited,
        unit_source={unit_id: unit.source_id for unit_id, unit in cited.items()},
        unit_texts={unit_id: unit.excerpt for unit_id, unit in cited.items()},
        source_role=dict(roles),
    )


# --- what the model is shown ----------------------------------------------------------------------


def _step_json(ctx: MapContext, step: StepView, successors: Sequence[str]) -> dict[str, JsonValue]:
    return {
        "id": step.id,
        "label": step.label,
        "lane": lane_name(ctx, step),
        "lane_id": step.lane_id,
        "stage": stage_name(ctx, step.stage_id),
        "stage_id": step.stage_id,
        "variant": step.variant,
        "next": list(successors),
        "basis": step.basis,
        "confidence": step.confidence,
        "unit_ids": None if step.unit_ids is None else list(step.unit_ids),
    }


def context_json(ctx: MapContext, step_ids: Sequence[str], facts: Facts) -> str:
    """The `context_json` input of the prompt: the steps in scope with their lane, stage, order,
    basis, confidence and unit ids; the stages and lanes; and the units they cite. Angle brackets
    are escaped by `json_input`, so a document cannot carry a closing tag into the prompt."""
    wanted = set(step_ids)
    successors: dict[str, list[str]] = {}
    for flow in ctx.flows:
        if flow.removed or flow.from_id not in wanted or flow.to_id not in wanted:
            continue
        found = successors.setdefault(flow.from_id, [])
        if flow.to_id not in found:
            found.append(flow.to_id)
    steps: list[JsonValue] = [
        _step_json(ctx, step, successors.get(step.id, []))
        for step in ctx.steps
        if step.id in wanted
    ]
    stages: list[JsonValue] = [{"id": s.id, "name": s.name} for s in ctx.stages]
    lanes: list[JsonValue] = [
        {"id": lane.id, "name": lane.name, "variant": lane.variant} for lane in named_lanes(ctx)
    ]
    units: list[JsonValue] = [
        {
            "id": unit_id,
            "source_id": unit.source_id,
            "location": unit.location,
            "quote": unit.excerpt,
        }
        for unit_id, unit in facts.units.items()
    ]
    return json_input({"steps": steps, "stages": stages, "lanes": lanes, "units": units})


def variant_of_unit(unit: Unit) -> str | None:
    return live_views.text(live_views.extra_of(unit), "variant")


__all__ = [
    "ALL_STEPS_LABEL",
    "NOT_STATED",
    "Facts",
    "canonical_stage",
    "context_json",
    "facts_for",
    "lane_choices",
    "lane_name",
    "named_lanes",
    "read_map",
    "scope_label",
    "sources_of",
    "stage_choices",
    "stage_name",
    "step_ids_in_scope",
    "variant_of_unit",
]
