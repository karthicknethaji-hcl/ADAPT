"""The Process Map as stored, in one read (M5b): the stored units and the views the rules work on,
for an analysed initiative and for the reference initiative alike. The service reads the state from
it and the editing modules check a change against it, so a change is judged on exactly what is
drawn. Reading changes nothing.
"""

from collections.abc import Mapping
from dataclasses import dataclass

from discover import live_views
from discover.reference_adapter import read_reference_view
from discover.stores import KIND_EVIDENCE, KIND_FLOW, KIND_STEP, DiscoverStore
from discover.views import (
    FlowView,
    LaneView,
    RecordedControlPath,
    StageView,
    StepView,
    UnitView,
)
from repository.interface import Repository
from repository.models import Unit


@dataclass(frozen=True, slots=True)
class MapContext:
    reference: bool
    stages: tuple[StageView, ...]
    lanes: tuple[LaneView, ...]
    step_units: tuple[Unit, ...]
    steps: tuple[StepView, ...]
    #: The stored flow units. For the reference initiative only the person's overlay is stored.
    flow_units: tuple[Unit, ...]
    #: Every flow drawn or removed, as the views (the reference's derived ones included).
    flows: tuple[FlowView, ...]
    evidence: tuple[Unit, ...]
    units: Mapping[str, UnitView]
    recorded_control_paths: tuple[RecordedControlPath, ...]
    map_version: str | None

    def step(self, step_id: str) -> StepView | None:
        return next((step for step in self.steps if step.id == step_id), None)

    def step_unit(self, step_id: str) -> Unit | None:
        return next((unit for unit in self.step_units if unit.id == step_id), None)

    def stage_position(self, stage_id: str | None) -> int | None:
        """Where a stage sits, left to right; None for a step whose stage is not stated."""
        if stage_id is None:
            return None
        for position, stage in enumerate(self.stages):
            if stage.id == stage_id:
                return position
        return None


def load_live(repository: Repository, store: DiscoverStore, initiative_id: str) -> MapContext:
    stages_file = store.read_stages(initiative_id)
    lanes_file = store.read_lanes(initiative_id)
    evidence = repository.list_units(initiative_id, KIND_EVIDENCE)
    units = live_views.unit_views(evidence)
    step_units = repository.list_units(initiative_id, KIND_STEP)
    flow_units = repository.list_units(initiative_id, KIND_FLOW)
    return MapContext(
        reference=False,
        stages=tuple(
            StageView(stage.id, stage.name)
            for stage in (stages_file.stages if stages_file else [])
            if stage.verification == "verified"
        ),
        lanes=tuple(
            LaneView(lane.id, lane.name, lane.variant)
            for lane in (lanes_file.lanes if lanes_file else [])
            if lane.verification == "verified"
        ),
        step_units=tuple(step_units),
        steps=live_views.steps_view(step_units, units),
        flow_units=tuple(flow_units),
        flows=live_views.flows_view(flow_units, units),
        evidence=tuple(evidence),
        units=units,
        recorded_control_paths=(),
        map_version=store.read_state(initiative_id).map_version,
    )


def load_reference(repository: Repository, initiative_id: str) -> MapContext:
    view = read_reference_view(repository, initiative_id)
    return MapContext(
        reference=True,
        stages=view.stages,
        lanes=view.lanes,
        step_units=tuple(repository.list_units(initiative_id, KIND_STEP)),
        steps=view.steps,
        flow_units=tuple(repository.list_units(initiative_id, KIND_FLOW)),
        flows=view.flows,
        evidence=tuple(repository.list_units(initiative_id, KIND_EVIDENCE)),
        units={unit.id: unit for unit in view.units},
        recorded_control_paths=view.recorded_control_paths,
        map_version=view.map_version,
    )


def person_control_answers(step_units: tuple[Unit, ...]) -> dict[str, bool]:
    """The control-point answers a person gave: step id to Yes or No (R11, V10)."""
    answers: dict[str, bool] = {}
    for unit in step_units:
        extra = live_views.extra_of(unit)
        value = extra.get("is_control")
        if extra.get("control_by_person") is True and isinstance(value, bool):
            answers[unit.id] = value
    return answers
