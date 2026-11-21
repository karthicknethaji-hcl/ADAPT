"""A read-time adapter for the reference initiative (M5 plan section 5, R8; REF-09): it reads what
the M2 loader stored and returns the same views that live Discover data gives. It never writes, so
the reference data is never changed. A first edit stores an overlay unit elsewhere (copy-on-write);
this module knows nothing about that.

What it reads (M2 change request section 5):
  units/process_step.json    90 steps; variant in {CW, HW, CS}; lane and stage ids; `next`
  units/evidence_unit.json   336 units; mode; placement {l3_id, l4_ids}
  records/stages.json        one list of 6 stages
  records/lanes.json         {CW: 6, HW: 7, CS: 7}, ids repeat across variants
  records/handovers.json     {CW: 14, HW: 15, CS: 14}
  records/control_paths.json {CW, HW, CS}: 6 each
  records/sources.json       the source records
  records/page_coverage.json 103 rows, of the 1A deck only
  units/process_flow.json    NOT part of the loaded data: the person's edits of the flows (below)

Choices [P], each shown in the view and never hidden:
- The lane the file names as "Role Not Stated in Source" is not a named lane: a step in it gets
  `lane_id` None (the lane itself is kept in `lanes`, with `not_stated`), so R3 never treats it as
  a role (M5 plan R3, "Not stated in source").
- A reference step has no cited evidence units in the file, so its `unit_ids` is None, its `mode`
  is None and its `is_control` is None: all "Not recorded".
- A flow is derived from each step's recorded `next`. It carries the from-step's first recorded
  source and location, basis, confidence and provenance "Not recorded", verification "proposed".
- The file's control paths list their steps as lines of text with a slide, not as step ids. The
  adapter does not guess a link: `link_control_path_steps` links only by exact equality of text
  and says so.
- The edit overlay (M5b, DIS-14; the loaded units are never rewritten): a flow a person ADDED is a
  stored `process_flow` unit (origin manual, `from_id`, `to_id`) read as a flow of kind `added`; a
  derived flow a person REMOVED is a stored `process_flow` unit whose `removes` holds the derived
  flow's key `<from>><to>`, and that flow is read with `removed` true. A person's control-point
  answer on a step is read from the step's own `is_control` (the loaded file holds none).
"""

from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import Final, Literal

from pydantic import JsonValue

from discover.coverage_report import slide_number
from discover.errors import DiscoverError
from discover.views import (
    NOT_RECORDED,
    DiscoverView,
    FlowView,
    LaneView,
    PlacementView,
    RecordedControlPath,
    RecordedCoverageRow,
    RecordedHandover,
    ReviewState,
    SourceView,
    StageView,
    StepView,
    UnitView,
)
from loaders.reference_manifest import INITIATIVE_ID, PAGE_IMAGE_SOURCE, VARIANTS
from repository.interface import Repository
from repository.models import Unit

#: The map version of every placement in the reference data: the map is supplied, not versioned
#: here (M5 plan section 5).
REFERENCE_MAP_VERSION = "supplied"
#: The reference lane that holds steps whose role the source does not state. Matched in the lane's
#: recorded name, so a renamed id would not change the reading.
NOT_STATED_WORDS = "not stated"
ARROW = ">"
KIND_FLOW: Final = "process_flow"
#: A removal overlay unit names the derived flow it removes as "<from step><this><to step>".
FLOW_KEY_SEPARATOR: Final = ">"
_MODES: dict[str, Literal["text", "vision"]] = {"text": "text", "vision": "vision"}


class ReferenceDataUnreadable(DiscoverError):
    """A stored reference record or unit is not shaped as this adapter reads it. Nothing was
    returned. The message names the record and never repeats its content."""

    def __init__(self, what: str) -> None:
        super().__init__(
            f"The reference record {what} is not shaped as expected. Nothing was read."
        )


# --- reading helpers ------------------------------------------------------------------------------


def _list(value: JsonValue, what: str) -> list[JsonValue]:
    if not isinstance(value, list):
        raise ReferenceDataUnreadable(what)
    return value


def _dict(value: JsonValue, what: str) -> dict[str, JsonValue]:
    if not isinstance(value, dict):
        raise ReferenceDataUnreadable(what)
    return value


def _str(value: JsonValue, what: str) -> str:
    if not isinstance(value, str):
        raise ReferenceDataUnreadable(what)
    return value


def _str_list(value: JsonValue, what: str) -> tuple[str, ...]:
    return tuple(_str(item, what) for item in _list(value, what))


def _per_variant(value: JsonValue, what: str) -> dict[str, list[dict[str, JsonValue]]]:
    block = _dict(value, what)
    result: dict[str, list[dict[str, JsonValue]]] = {}
    for variant in VARIANTS:
        if variant not in block:
            raise ReferenceDataUnreadable(f"{what}.{variant}")
        result[variant] = [
            _dict(item, f"{what}.{variant}") for item in _list(block[variant], f"{what}.{variant}")
        ]
    return result


def _extra(unit: Unit) -> dict[str, JsonValue]:
    return unit.model_extra or {}


# --- the parts ------------------------------------------------------------------------------------


def _stages(records: Mapping[str, JsonValue]) -> tuple[StageView, ...]:
    entries = [_dict(item, "stages") for item in _list(records["stages"], "stages")]
    return tuple(
        StageView(_str(entry.get("id"), "stages.id"), _str(entry.get("name"), "stages.name"))
        for entry in entries
    )


def _lanes(records: Mapping[str, JsonValue]) -> tuple[LaneView, ...]:
    lanes: list[LaneView] = []
    for variant, entries in _per_variant(records["lanes"], "lanes").items():
        for entry in entries:
            name = _str(entry.get("name"), "lanes")
            lanes.append(
                LaneView(
                    id=_str(entry.get("id"), "lanes"),
                    name=name,
                    variant=variant,
                    not_stated=NOT_STATED_WORDS in name.casefold(),
                )
            )
    return tuple(lanes)


def _review(unit: Unit) -> ReviewState:
    return unit.review


def _steps(units: Sequence[Unit], lanes: Sequence[LaneView]) -> tuple[StepView, ...]:
    not_stated = {(lane.variant, lane.id) for lane in lanes if lane.not_stated}
    steps: list[StepView] = []
    for unit in units:
        extra = _extra(unit)
        variant = _str(extra.get("variant"), "process_step.variant")
        lane = _str(extra.get("lane"), "process_step.lane")
        stage = _str(extra.get("stage"), "process_step.stage")
        control = extra.get("is_control")  # only a person's answer is ever stored here
        steps.append(
            StepView(
                id=unit.id,
                label=unit.label,
                lane_id=None if (variant, lane) in not_stated or not lane else lane,
                stage_id=stage or None,
                variant=variant,
                basis=unit.basis,
                confidence=unit.confidence,
                provenance=unit.provenance,
                verification=unit.verification,
                review=_review(unit),
                unit_ids=None,  # the file cites no evidence unit for a step: Not recorded
                is_control=control if isinstance(control, bool) else None,  # else Not recorded
                source_id=unit.source_id,
                location=unit.location,
                mode=None,
                added_by_person=unit.origin == "manual",
            )
        )
    return tuple(steps)


def _flows(units: Sequence[Unit]) -> tuple[FlowView, ...]:
    """One flow per recorded successor, in the file's order (M5 plan R8)."""
    flows: list[FlowView] = []
    for unit in units:
        extra = _extra(unit)
        variant = _str(extra.get("variant"), "process_step.variant")
        for successor in _str_list(extra.get("next"), "process_step.next"):
            flows.append(
                FlowView(
                    from_id=unit.id,
                    to_id=successor,
                    kind="reference",
                    removed=False,
                    variant=variant,
                    source_id=unit.source_id,
                    location=unit.location,
                    basis=NOT_RECORDED,
                    confidence=NOT_RECORDED,
                    provenance=NOT_RECORDED,
                    verification="proposed",
                )
            )
    return tuple(flows)


def flow_key(from_id: str, to_id: str) -> str:
    """The key a removal overlay unit carries to name the derived flow it removes."""
    return f"{from_id}{FLOW_KEY_SEPARATOR}{to_id}"


def _with_overlay(derived: Sequence[FlowView], overlay: Sequence[Unit]) -> tuple[FlowView, ...]:
    """The derived flows with a person's removals marked and a person's added flows after them."""
    removed = {
        key for unit in overlay if isinstance(key := _extra(unit).get("removes"), str) and key
    }
    flows = [
        replace(flow, removed=True) if flow_key(flow.from_id, flow.to_id) in removed else flow
        for flow in derived
    ]
    for unit in overlay:
        extra = _extra(unit)
        from_id, to_id = extra.get("from_id"), extra.get("to_id")
        if "removes" in extra or not isinstance(from_id, str) or not isinstance(to_id, str):
            continue
        variant = extra.get("variant")
        flows.append(
            FlowView(
                from_id=from_id,
                to_id=to_id,
                kind="added",
                removed=extra.get("removed") is True,
                variant=variant if isinstance(variant, str) else None,
                source_id=unit.source_id,
                location=unit.location,
                basis=unit.basis,
                confidence=unit.confidence,
                provenance=unit.provenance,
                verification=unit.verification,
            )
        )
    return tuple(flows)


def _unit_views(units: Sequence[Unit]) -> tuple[UnitView, ...]:
    views: list[UnitView] = []
    for unit in units:
        extra = _extra(unit)
        recorded_mode = extra.get("mode")
        if recorded_mode is not None and (
            not isinstance(recorded_mode, str) or recorded_mode not in _MODES
        ):
            raise ReferenceDataUnreadable("evidence_unit.mode")
        mode = None if recorded_mode is None else _MODES[str(recorded_mode)]
        placement = (
            _dict(extra["placement"], "evidence_unit.placement") if "placement" in extra else None
        )
        placed: PlacementView | None = None
        if placement is not None:
            l3 = placement.get("l3_id")
            if l3 is not None and not isinstance(l3, str):
                raise ReferenceDataUnreadable("evidence_unit.placement")
            placed = PlacementView(
                l3_id=l3 or None,
                l4_ids=_str_list(placement.get("l4_ids", []), "evidence_unit.placement"),
                map_version=REFERENCE_MAP_VERSION,
            )
        views.append(
            UnitView(
                id=unit.id,
                source_id=unit.source_id,
                location=unit.location,
                mode=mode,
                verification=unit.verification,
                placement=placed,
            )
        )
    return tuple(views)


def _recorded_handovers(
    records: Mapping[str, JsonValue],
    steps: Sequence[StepView],
    control_paths: Sequence[RecordedControlPath],
) -> tuple[RecordedHandover, ...]:
    known_steps = {(step.variant, step.id) for step in steps}
    known_paths = {(path.variant, path.id) for path in control_paths}
    handovers: list[RecordedHandover] = []
    for variant, entries in _per_variant(records["handovers"], "handovers").items():
        for entry in entries:
            at = _str(entry.get("at"), "handovers.at")
            tokens = [token.strip() for token in at.replace(ARROW, ",").split(",")]
            parts = [part.strip() for part in at.split(ARROW)]
            edge = (
                (parts[0], parts[1])
                if len(parts) == 2
                and (variant, parts[0]) in known_steps
                and (variant, parts[1]) in known_steps
                else None
            )
            handovers.append(
                RecordedHandover(
                    id=_str(entry.get("id"), "handovers.id"),
                    variant=variant,
                    from_role=_str(entry.get("from"), "handovers.from"),
                    to_role=_str(entry.get("to"), "handovers.to"),
                    at=at,
                    edge=edge,
                    step_ids=tuple(t for t in tokens if (variant, t) in known_steps),
                    control_paths=tuple(t for t in tokens if (variant, t) in known_paths),
                )
            )
    return tuple(handovers)


def _recorded_control_paths(records: Mapping[str, JsonValue]) -> tuple[RecordedControlPath, ...]:
    paths: list[RecordedControlPath] = []
    for variant, entries in _per_variant(records["control_paths"], "control_paths").items():
        for entry in entries:
            texts: list[str] = []
            for item in _list(entry.get("steps"), "control_paths.steps"):
                texts.append(_str(_list(item, "control_paths.steps")[0], "control_paths.steps"))
            paths.append(
                RecordedControlPath(
                    id=_str(entry.get("id"), "control_paths.id"),
                    variant=variant,
                    name=_str(entry.get("name"), "control_paths.name"),
                    ordered=entry.get("ordered") is True,
                    step_texts=tuple(texts),
                    line_count=len(_list(entry.get("lines"), "control_paths.lines")),
                )
            )
    return tuple(paths)


def _coverage(records: Mapping[str, JsonValue]) -> tuple[RecordedCoverageRow, ...]:
    rows: list[RecordedCoverageRow] = []
    for item in _list(records["page_coverage"], "page_coverage"):
        cells = _list(item, "page_coverage")
        if len(cells) < 3:
            raise ReferenceDataUnreadable("page_coverage")
        slide = _str(cells[0], "page_coverage")
        rows.append(
            RecordedCoverageRow(
                page_no=slide_number(slide),
                slide_id=slide,
                description=_str(cells[1], "page_coverage"),
                destination=_str(cells[2], "page_coverage"),
            )
        )
    return tuple(rows)


def _sources(records: Mapping[str, JsonValue]) -> tuple[SourceView, ...]:
    coverage = _coverage(records) or None
    views: list[SourceView] = []
    block = _dict(records["sources"], "sources")
    for item in _list(block.get("sources"), "sources"):
        entry = _dict(item, "sources")
        source_id = _str(entry.get("id"), "sources.id")
        recorded = entry.get("recorded")
        recorded_entry = _dict(recorded, "sources.recorded") if recorded is not None else None
        file_name = recorded_entry.get("file") if recorded_entry else None
        pages = recorded_entry.get("pages") if recorded_entry else None
        views.append(
            SourceView(
                id=source_id,
                recorded_file=file_name if isinstance(file_name, str) else None,
                recorded_pages=pages if isinstance(pages, str) else None,
                # Only the 1A deck has recorded coverage; every other file's is Not recorded.
                coverage=coverage if source_id == PAGE_IMAGE_SOURCE else None,
                slice_of_another_source=entry.get("slice_of_another_source") is True,
            )
        )
    return tuple(views)


# --- the entry points -----------------------------------------------------------------------------


def read_reference_view(repository: Repository, initiative_id: str = INITIATIVE_ID) -> DiscoverView:
    """The reference initiative as Discover views. Read only. Raises ReferenceDataUnreadable when a
    stored record is not shaped as expected, and the repository's own errors when the initiative or
    a record is missing."""
    records = {
        name: repository.read_records(initiative_id, name)
        for name in ("stages", "lanes", "handovers", "control_paths", "sources", "page_coverage")
    }
    step_units = repository.list_units(initiative_id, "process_step")
    evidence = repository.list_units(initiative_id, "evidence_unit")
    lanes = _lanes(records)
    steps = _steps(step_units, lanes)
    control_paths = _recorded_control_paths(records)
    return DiscoverView(
        stages=_stages(records),
        lanes=lanes,
        steps=steps,
        flows=_with_overlay(_flows(step_units), repository.list_units(initiative_id, KIND_FLOW)),
        units=_unit_views(evidence),
        sources=_sources(records),
        recorded_handovers=_recorded_handovers(records, steps, control_paths),
        recorded_control_paths=control_paths,
        map_version=REFERENCE_MAP_VERSION,
    )


def link_control_path_steps(
    paths: Sequence[RecordedControlPath], step_units: Sequence[Unit]
) -> dict[str, tuple[str, ...]]:
    """Link a recorded control path (by its id) to steps ONLY where one of its lines of text is
    exactly the label or the quote of a step of the same variant. This is not a reading of the
    file's meaning: the file gives no step ids for its paths [U], so most lines link to nothing and
    a path may link to no step."""
    linked: dict[str, tuple[str, ...]] = {}
    for path in paths:
        matched: list[str] = []
        for unit in step_units:
            if _extra(unit).get("variant") != path.variant or unit.id in matched:
                continue
            if any(text in (unit.label, unit.excerpt) for text in path.step_texts):
                matched.append(unit.id)
        linked[path.id] = tuple(matched)
    return linked
