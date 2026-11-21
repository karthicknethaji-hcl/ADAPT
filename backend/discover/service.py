"""The Discover service: everything the Discover screens read and do before the analysis runs, and
the one read of the whole screen (M5 plan sections 2, 4 and 5; spec 05 DIS-01 to DIS-19).

Routes are thin and call this; storage goes through the repository; the run goes through the
existing RunService. A state read changes nothing.

Rules worth knowing (each is tested):
- A source is added only while no run is active, and never to the reference initiative (REF-09).
  The file is refused whole, with its reason, when it is not a PDF by its bytes, is encrypted, is
  empty or is already a source; nothing is kept then (DIS-02, FND-14).
- Unread pages can be acknowledged only when something cannot be read, by `local`, with the time
  (DIS-06). The acknowledgement counts only while it covers every page that cannot be read now.
- A page image comes only from the uploaded file (AIS-17): the stored PDF, drawn on request. The
  reference initiative's slide images are the files its loader stored.
- The state carries the R1 guard's exact texts and no switch name. The reference initiative's data
  is read through the read-time adapter and never written (REF-09).
- Not Read and Outside the Map are computed on read and never stored. They stay None ("Not
  recorded") until the analysis has produced what they are computed from.

Small decisions taken here, each [P] (a proposal, not agreed):
- [P] A step a verifier rejected is shown with review `rejected`, the same as one a person
  rejected, and its `verification` says which. It is never drawn as live and never counted.
- [P] `screen` is worked out here, so the screen never works it out from other fields.
- [P] A live initiative has no `Live` badge (M4 decision 49). The reference initiative has
  `reference`; nothing else has a badge.
- [P] The start check below is a local equivalent of the pipeline's own `check_can_start` and gives
  its texts. It does not import the pipeline, so the read side stands alone; one test pins the
  texts against the pipeline's when both are present.
"""

import hashlib
import logging
import threading
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Final

from pydantic import JsonValue

from ai.runs import RunRecord, RunService
from ai.runs.models import ACTIVE_STATUSES
from discover import derive
from discover.errors import (
    AllowListUnreadable,
    DiscoverError,
    NoSuchSource,
)
from discover.guard import DEFAULT_ALLOW_LIST_PATH, LiveAiDecision, live_ai_decision
from discover.ingest import DiscoverIngest
from discover.models import SourceCoverage, SourceRecord
from discover.pdf_pages import render_page_png
from discover.reference_adapter import link_control_path_steps, read_reference_view
from discover.schemas import (
    PHASE_STEP_NAMES,
    BackwardFlowOut,
    BaselineView,
    ControlPointOut,
    CoverageView,
    DiscoverState,
    Findings,
    FlagsOut,
    FlowOut,
    HandoverOut,
    LaneOut,
    LiveAiView,
    NotSuppliedItem,
    OpenCounts,
    OpenItemOut,
    PathOut,
    PhaseHeader,
    PhaseStepView,
    Screen,
    SourceItem,
    StageOut,
    StaleView,
    StepOut,
    StepState,
    Totals,
    UnreadSource,
    UnreadView,
)
from discover.stores import (
    KIND_EVIDENCE,
    KIND_FLOW,
    KIND_STEP,
    DiscoverStore,
)
from discover.stores import (
    DiscoverState as StoredState,
)
from discover.views import (
    ComputedOpenItems,
    ControlPointView,
    DiscoverView,
    FlowView,
    LaneView,
    PlacementView,
    ReviewState,
    StageView,
    StepView,
    UnitMode,
    UnitView,
)
from frame.store import MapStore
from loaders.reference_manifest import PAGE_IMAGE_SOURCE
from repository.clock import Clock, utc_now
from repository.errors import RecordNotFound
from repository.interface import Repository
from repository.models import InitiativeRecord, Unit

logger = logging.getLogger(__name__)

#: The pipeline id of the Discover analysis run (spec 02 section 4.1). [P] Written here so the read
#: side does not import the pipeline; a test pins it against the pipeline's own constant.
PIPELINE_ID: Final = "P-03"
PROCESS_MAP_VERSION: Final = "0.1"
PAGES_SUBFOLDER: Final = "pages"
REFERENCE_IMAGE_TYPE: Final = "image/jpeg"
PNG_TYPE: Final = "image/png"
NOT_STATED_LANE_WORDS: Final = "not stated"

# The reasons Start is disabled, in the pipeline's order and with its words (pipeline.py). Each
# says what is wrong and that nothing was started.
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

REFERENCE_REFUSES_SOURCES: Final = (
    "The loaded reference data does not take new documents. Nothing was changed."
)
REFERENCE_REFUSES_ACKNOWLEDGE: Final = (
    "The loaded reference data has no pages to acknowledge. Nothing was changed."
)
RUN_ACTIVE_REFUSES_SOURCES: Final = (
    "An analysis is running, so documents cannot be added or changed now. Nothing was changed."
)
NOTHING_UNREAD: Final = "No page needs to be acknowledged. Nothing was changed."
PROPOSED_WORDING: Final = "Proposed by the model, checked by script"


class DiscoverRefused(DiscoverError):
    """A change was refused, and why. Nothing was changed. `str(error)` is safe to show."""


class ReferenceProtected(DiscoverRefused):
    """The loaded reference data takes no new documents and no acknowledgement (REF-09)."""


class RunInProgress(DiscoverRefused):
    """A run is active, so sources cannot be added or changed."""


class NothingToAcknowledge(DiscoverRefused):
    """No page is unreadable, so there is nothing to acknowledge."""


class NoSuchPage(DiscoverError):
    def __init__(self) -> None:
        super().__init__("There is no such page in this source. Nothing was changed.")


class PageImage:
    """The bytes of a page image and its media type."""

    __slots__ = ("data", "media_type")

    def __init__(self, data: bytes, media_type: str) -> None:
        self.data = data
        self.media_type = media_type


# --- small helpers over stored units -------------------------------------------------------------


def _text(extra: Mapping[str, JsonValue], key: str) -> str | None:
    value = extra.get(key)
    return value if isinstance(value, str) and value else None


def _strings(extra: Mapping[str, JsonValue], key: str) -> tuple[str, ...] | None:
    value = extra.get(key)
    if not isinstance(value, list):
        return None
    return tuple(item for item in value if isinstance(item, str))


def _extra(unit: Unit) -> Mapping[str, JsonValue]:
    return unit.model_extra or {}


def _placement(extra: Mapping[str, JsonValue]) -> PlacementView | None:
    raw = extra.get("placement")
    if not isinstance(raw, dict):
        return None
    l3 = raw.get("l3_id")
    version = raw.get("map_version")
    l4 = raw.get("l4_ids")
    return PlacementView(
        l3_id=l3 if isinstance(l3, str) and l3 else None,
        l4_ids=tuple(item for item in l4 if isinstance(item, str)) if isinstance(l4, list) else (),
        map_version=version if isinstance(version, str) else None,
    )


def _live_unit_views(evidence: Sequence[Unit]) -> dict[str, UnitView]:
    views: dict[str, UnitView] = {}
    for unit in evidence:
        extra = _extra(unit)
        mode = extra.get("mode")
        views[unit.id] = UnitView(
            id=unit.id,
            source_id=unit.source_id,
            location=unit.location,
            mode="text" if mode == "text" else "vision" if mode == "vision" else None,
            verification=unit.verification,
            placement=_placement(extra),
        )
    return views


def _step_mode(unit_ids: Sequence[str] | None, units: Mapping[str, UnitView]) -> UnitMode | None:
    modes = {units[uid].mode for uid in unit_ids or () if uid in units}
    modes.discard(None)
    if not modes:
        return None
    if modes == {"text"}:
        return "text"
    if modes == {"vision"}:
        return "vision"
    return "mixed"


def _review_of(unit: Unit) -> ReviewState:
    """A step a verifier rejected is shown as rejected too (see the module note)."""
    return "rejected" if unit.verification == "rejected" else unit.review


def _live_steps(steps: Sequence[Unit], units: Mapping[str, UnitView]) -> tuple[StepView, ...]:
    views: list[StepView] = []
    for unit in steps:
        extra = _extra(unit)
        unit_ids = _strings(extra, "unit_ids")
        control = extra.get("is_control")
        views.append(
            StepView(
                id=unit.id,
                label=unit.label,
                lane_id=_text(extra, "lane_id"),
                stage_id=_text(extra, "stage_id"),
                variant=_text(extra, "variant"),
                basis=unit.basis,
                confidence=unit.confidence,
                provenance=unit.provenance,
                verification=unit.verification,
                review=_review_of(unit),
                unit_ids=unit_ids,
                is_control=control if isinstance(control, bool) else None,
                source_id=unit.source_id,
                location=unit.location,
                mode=_step_mode(unit_ids, units),
                added_by_person=unit.origin == "manual",
            )
        )
    return tuple(views)


def _live_flows(flows: Sequence[Unit]) -> tuple[FlowView, ...]:
    views: list[FlowView] = []
    for unit in flows:
        extra = _extra(unit)
        from_id, to_id = _text(extra, "from_id"), _text(extra, "to_id")
        if from_id is None or to_id is None:
            continue
        views.append(
            FlowView(
                from_id=from_id,
                to_id=to_id,
                kind="added" if _text(extra, "flow_kind") == "added" else "stated",
                removed=extra.get("removed") is True,
                variant=_text(extra, "variant"),
                source_id=unit.source_id,
                location=unit.location,
                basis=unit.basis,
                confidence=unit.confidence,
                provenance=unit.provenance,
                verification=unit.verification,
            )
        )
    return tuple(views)


# --- the start check ------------------------------------------------------------------------------


def _unread_unacknowledged(
    unread: Mapping[str, Sequence[int]], stored: StoredState
) -> Mapping[str, list[int]]:
    """The unreadable pages the stored acknowledgement does not cover."""
    covered = stored.unread_acknowledged.pages if stored.unread_acknowledged else {}
    missing: dict[str, list[int]] = {}
    for source_id, pages in unread.items():
        gap = sorted(set(pages) - set(covered.get(source_id, [])))
        if gap:
            missing[source_id] = gap
    return missing


def start_refusal(
    *,
    reference: bool,
    active: bool,
    sources: Sequence[SourceRecord],
    live_ai: LiveAiView,
    baseline_confirmed: bool,
    unacknowledged: bool,
    stored: StoredState,
    fingerprint: str,
) -> str | None:
    """Why an analysis must not start now, or None. The order and the texts are the pipeline's."""
    if reference:
        return REFUSED_REFERENCE
    if active:
        return REFUSED_ACTIVE
    if not any(source.role == "As-Is" for source in sources):
        return REFUSED_NO_AS_IS
    if not live_ai.allowed:
        return live_ai.reason
    if not baseline_confirmed:
        return REFUSED_NO_BASELINE
    if unacknowledged:
        return REFUSED_UNREAD
    if all(stage in stored.completed for stage in ALL_STAGES_DONE):
        return REFUSED_COMPLETED
    if "assembled" in stored.completed and stored.inputs_fingerprint != fingerprint:
        return REFUSED_CHANGED
    return None


# --- the service ----------------------------------------------------------------------------------


class DiscoverService:
    def __init__(
        self,
        repository: Repository,
        runs: RunService,
        *,
        switch_on: bool,
        allow_list_path: Path = DEFAULT_ALLOW_LIST_PATH,
        clock: Clock = utc_now,
    ) -> None:
        self._repository = repository
        self._runs = runs
        self._switch_on = switch_on
        self._allow_list_path = allow_list_path
        self._ingest = DiscoverIngest(repository, clock=clock, allow_list_path=allow_list_path)
        self._store = DiscoverStore(repository, clock=clock)
        self._maps = MapStore(repository)
        self._lock = threading.RLock()

    # --- changing things ----------------------------------------------------------------------

    def _live_record(self, initiative_id: str, reference_message: str) -> InitiativeRecord:
        record = self._repository.get_initiative(initiative_id)
        if record.reference:
            raise ReferenceProtected(reference_message)
        return record

    def add_source(self, initiative_id: str, file_name: str, data: bytes) -> SourceRecord:
        """Add one PDF with the role As-Is (DIS-02). Raises ReferenceProtected, RunInProgress or
        SourceRefused (a file refused whole); nothing is kept then."""
        with self._lock:
            self._live_record(initiative_id, REFERENCE_REFUSES_SOURCES)
            if self._runs.has_active_run(initiative_id):
                raise RunInProgress(RUN_ACTIVE_REFUSES_SOURCES)
            return self._ingest.add_source(initiative_id, file_name, data)

    def set_role(self, initiative_id: str, source_id: str, role: str) -> SourceRecord:
        """Change a source's role (DIS-03). Raises ReferenceProtected, RunInProgress, NoSuchSource
        or RoleRefused; nothing is changed then."""
        with self._lock:
            self._live_record(initiative_id, REFERENCE_REFUSES_SOURCES)
            if self._runs.has_active_run(initiative_id):
                raise RunInProgress(RUN_ACTIVE_REFUSES_SOURCES)
            return self._ingest.set_role(initiative_id, source_id, role)

    def acknowledge_unread(self, initiative_id: str) -> None:
        """Record that the pages that cannot be read are acknowledged: who (`local`) and when
        (DIS-06). Raises NothingToAcknowledge when every page can be read."""
        with self._lock:
            self._live_record(initiative_id, REFERENCE_REFUSES_ACKNOWLEDGE)
            unread = self._unread_pages(initiative_id)
            if not unread:
                raise NothingToAcknowledge(NOTHING_UNREAD)
            self._store.acknowledge_unread(initiative_id, unread)

    def page_image(self, initiative_id: str, source_id: str, page_no: int) -> PageImage:
        """The page drawn from the stored file (AIS-17). Raises NoSuchSource, NoSuchPage or
        PageNotRendered. Reads only."""
        record = self._repository.get_initiative(initiative_id)
        if record.reference:
            return self._reference_image(initiative_id, source_id, page_no)
        source = self._ingest.get_source(initiative_id, source_id)
        if not 1 <= page_no <= source.pages:
            raise NoSuchPage
        try:
            data = self._repository.read_upload(initiative_id, source.stored_name)
        except RecordNotFound:
            raise NoSuchPage from None
        return PageImage(render_page_png(data, page_no), PNG_TYPE)

    def _reference_image(self, initiative_id: str, source_id: str, page_no: int) -> PageImage:
        """The slide image the reference loader stored. Only the source it holds images for has
        any; the name is built from a checked source id and a number, never from the request."""
        view = read_reference_view(self._repository, initiative_id)
        if source_id not in {source.id for source in view.sources}:
            raise NoSuchSource(source_id)
        if source_id != PAGE_IMAGE_SOURCE or page_no < 1:
            raise NoSuchPage
        try:
            data = self._repository.read_upload(
                initiative_id, f"{source_id}_s{page_no:03d}.jpg", subfolder=PAGES_SUBFOLDER
            )
        except RecordNotFound:
            raise NoSuchPage from None
        return PageImage(data, REFERENCE_IMAGE_TYPE)

    # --- reading the state --------------------------------------------------------------------

    def state(self, initiative_id: str) -> DiscoverState:
        """Everything the Discover screens need, in one read. Raises RecordNotFound for an
        initiative that does not exist. Changes nothing."""
        record = self._repository.get_initiative(initiative_id)
        if record.reference:
            return self._reference_state(record)
        return self._live_state(record)

    def _latest_run(self, initiative_id: str) -> RunRecord | None:
        runs = [r for r in self._runs.list_runs(initiative_id).runs if r.pipeline == PIPELINE_ID]
        return runs[-1] if runs else None

    def _unread_pages(self, initiative_id: str) -> dict[str, list[int]]:
        report = self._ingest.coverage(initiative_id)
        return {
            c.source_id: list(c.unreadable_pages) for c in report.per_source if c.unreadable_pages
        }

    def _baseline(self, initiative_id: str, *, reference: bool) -> tuple[BaselineView, str | None]:
        """The Frame baseline and the version Frame holds now (R9). Read through the Frame store."""
        versions = self._maps.read_versions(initiative_id)
        capability_map = self._maps.read_map(initiative_id)
        current = capability_map.version if capability_map is not None else None
        if versions:
            latest = max(
                (record.version for record in versions),
                key=lambda text: tuple(int(p) if p.isdecimal() else 0 for p in text.split(".")),
            )
            return BaselineView(
                status="confirmed", confirmed=True, version=latest, current_version=current
            ), current
        supplied = reference and capability_map is not None
        return (
            BaselineView(
                status="supplied" if supplied else "not_confirmed",
                confirmed=False,
                version=None,
                current_version=current,
            ),
            current,
        )

    def _decision(self, sources: Sequence[SourceRecord]) -> LiveAiView:
        try:
            decision: LiveAiDecision = live_ai_decision(
                [source.sha256 for source in sources],
                switch_on=self._switch_on,
                allow_list_path=self._allow_list_path,
            )
        except AllowListUnreadable as error:
            return LiveAiView(allowed=False, reason=str(error), notice=None)
        return LiveAiView(allowed=decision.allowed, reason=decision.reason, notice=decision.notice)

    # --- an initiative with its own sources ---------------------------------------------------

    def _live_state(self, record: InitiativeRecord) -> DiscoverState:
        initiative_id = record.id
        # The run is read before the stored state: a run that finishes between the two reads is
        # then seen as running with its older state, and the next read shows the finished one.
        run = self._latest_run(initiative_id)
        sources = self._ingest.list_sources(initiative_id)
        report = self._ingest.coverage(initiative_id)
        stored = self._store.read_state(initiative_id)
        by_source = {c.source_id: c for c in report.per_source}
        items = [self._source_item(source, by_source.get(source.id)) for source in sources]
        unread = {
            c.source_id: list(c.unreadable_pages) for c in report.per_source if c.unreadable_pages
        }
        missing = _unread_unacknowledged(unread, stored)
        baseline, current_version = self._baseline(initiative_id, reference=False)
        live_ai = self._decision(sources)
        active = run is not None and run.status in ACTIVE_STATUSES
        refusal = start_refusal(
            reference=False,
            active=active,
            sources=sources,
            live_ai=live_ai,
            baseline_confirmed=baseline.confirmed,
            unacknowledged=bool(missing),
            stored=stored,
            fingerprint=_fingerprint(sources),
        )
        analysed = "assembled" in stored.completed
        findings: Findings | None = None
        placed_against: list[str | None] = []
        if analysed:
            findings, placed_against = self._live_findings(initiative_id, stored)
        screen: Screen = (
            "running"
            if active
            else "process_map"
            if analysed
            else "assess"
            if sources or run is not None
            else "collect"
        )
        return DiscoverState(
            initiative_id=initiative_id,
            name=record.name,
            screen=screen,
            phase=_phase(screen),
            badge=None,
            reference=False,
            sources=items,
            totals=_totals(items),
            unread=_unread_view(unread, stored),
            mentioned_not_supplied=self._not_supplied(initiative_id, stored),
            baseline=baseline,
            stale=StaleView(
                stale=derive.is_stale(placed_against, current_version),
                links_made_against=stored.map_version,
                current_version=current_version,
            ),
            live_ai=live_ai,
            can_start=refusal is None,
            cannot_start_reason=refusal,
            can_retry=refusal is None and run is not None and run.status in ("failed", "cancelled"),
            run=run,
            findings=findings,
        )

    @staticmethod
    def _source_item(source: SourceRecord, coverage: SourceCoverage | None) -> SourceItem:
        counted = coverage is not None and coverage.pages_total > 0
        return SourceItem(
            id=source.id,
            file_name=source.file_name,
            role=source.role,
            pages=source.pages,
            pages_recorded=None,
            size_bytes=source.size_bytes,
            added_at=source.added_at,
            synthetic=source.synthetic,
            coverage=(
                CoverageView(
                    read_as_text=coverage.read_as_text,
                    read_from_images=coverage.read_from_images,
                    cannot_be_read=coverage.cannot_be_read,
                )
                if coverage is not None and counted
                else None
            ),
        )

    def _not_supplied(
        self, initiative_id: str, stored: StoredState
    ) -> list[NotSuppliedItem] | None:
        """The stored Not Supplied items once the analysis has found them, else None."""
        if "items" not in stored.completed:
            return None
        found = self._store.read_open_items(initiative_id).items
        return [
            NotSuppliedItem(
                id=item.id,
                name=item.name,
                disposition=item.disposition or item.disposition_proposal,
                disposition_is_proposal=item.disposition is None,
                provenance=item.provenance,
                provenance_wording=PROPOSED_WORDING
                if item.provenance == "Automated"
                else item.provenance,
                source_id=item.cited[0].source_id if item.cited else None,
                location=item.cited[0].location if item.cited else None,
            )
            for item in found
            if item.kind == "Not Supplied"
        ]

    def _live_findings(
        self, initiative_id: str, stored: StoredState
    ) -> tuple[Findings, list[str | None]]:
        """The process map the analysis stored, in the shape the reference initiative also has, and
        the map version of each placement (R9)."""
        stages_file = self._store.read_stages(initiative_id)
        lanes_file = self._store.read_lanes(initiative_id)
        stages = tuple(
            StageView(stage.id, stage.name)
            for stage in (stages_file.stages if stages_file else [])
            if stage.verification == "verified"
        )
        lanes = tuple(
            LaneView(lane.id, lane.name, lane.variant)
            for lane in (lanes_file.lanes if lanes_file else [])
            if lane.verification == "verified"
        )
        evidence = self._repository.list_units(initiative_id, KIND_EVIDENCE)
        units = _live_unit_views(evidence)
        steps = _live_steps(self._repository.list_units(initiative_id, KIND_STEP), units)
        flows = _live_flows(self._repository.list_units(initiative_id, KIND_FLOW))
        linked = "linked" in stored.completed
        inventory = {
            source.id: self._ingest.list_pages(initiative_id, source.id)
            for source in self._ingest.list_sources(initiative_id)
        }
        not_read = self._store.not_read_pages(initiative_id, inventory)
        computed = derive.computed_open_items(
            not_read.unreadable,
            not_read.failed,
            steps if linked else None,
            units if linked else None,
        )
        view = DiscoverView(
            stages=stages,
            lanes=lanes,
            steps=steps,
            flows=flows,
            units=tuple(units.values()),
            sources=(),
            recorded_handovers=(),
            recorded_control_paths=(),
            map_version=stored.map_version,
        )
        findings = _findings(
            view,
            computed=computed,
            units=units,
            linked=linked,
            control=derive.control_points(steps),
        )
        placed = [u.placement.map_version for u in units.values() if u.placement is not None]
        return findings, placed

    # --- the reference initiative -------------------------------------------------------------

    def _reference_state(self, record: InitiativeRecord) -> DiscoverState:
        initiative_id = record.id
        baseline, current_version = self._baseline(initiative_id, reference=True)
        findings: Findings | None
        items: list[SourceItem] = []
        try:
            view = read_reference_view(self._repository, initiative_id)
        except RecordNotFound as error:
            if error.what == "initiative":
                raise
            view = None  # the reference data was not loaded: nothing is shown, nothing is invented
        if view is None:
            findings = None
        else:
            items = [
                SourceItem(
                    id=source.id,
                    file_name=source.recorded_file,
                    role=None,
                    pages=None,
                    pages_recorded=source.recorded_pages,
                    size_bytes=None,
                    added_at=None,
                    synthetic=False,
                    coverage=None,
                    slice_of_another_source=source.slice_of_another_source,
                )
                for source in view.sources
            ]
            findings = self._reference_findings(initiative_id, view)
        screen: Screen = "process_map" if findings is not None else "assess"
        return DiscoverState(
            initiative_id=initiative_id,
            name=record.name,
            screen=screen,
            phase=_phase(screen),
            badge="reference",
            reference=True,
            sources=items,
            totals=Totals(
                sources=len(items),
                pages=None,
                read_as_text=None,
                read_from_images=None,
                cannot_be_read=None,
            ),
            unread=UnreadView(
                has_unreadable=False,
                pages=[],
                acknowledged=False,
                acknowledged_by=None,
                acknowledged_at=None,
            ),
            mentioned_not_supplied=self._reference_not_supplied(initiative_id)
            if findings is not None
            else None,
            baseline=baseline,
            stale=StaleView(stale=False, links_made_against=None, current_version=current_version),
            live_ai=None,
            can_start=False,
            cannot_start_reason=REFUSED_REFERENCE,
            can_retry=False,
            run=None,
            findings=findings,
        )

    def _reference_findings(self, initiative_id: str, view: DiscoverView) -> Findings:
        units = {unit.id: unit for unit in view.units}
        step_units = self._repository.list_units(initiative_id, KIND_STEP)
        linked: dict[str, tuple[str, ...]] = {}
        for variant in {path.variant for path in view.recorded_control_paths}:
            paths = [p for p in view.recorded_control_paths if p.variant == variant]
            linked.update(link_control_path_steps(paths, step_units))
        names = {path.id: path.name for path in view.recorded_control_paths}
        by_name = {names[path_id]: ids for path_id, ids in linked.items()}
        # Nothing here was computed: the reference steps cite no evidence units and the pages were
        # not inventoried, so every computed count stays "Not recorded" (M5 plan R12).
        computed = derive.computed_open_items(None, None, None, None)
        return _findings(
            view,
            computed=computed,
            units=units,
            linked=False,
            control=derive.control_points(view.steps, by_name),
        )

    def _reference_not_supplied(self, initiative_id: str) -> list[NotSuppliedItem]:
        found: list[NotSuppliedItem] = []
        for unit in self._repository.list_units(initiative_id, "open_item"):
            extra = _extra(unit)
            if extra.get("open_type") != "Not Supplied":
                continue
            found.append(
                NotSuppliedItem(
                    id=unit.id,
                    name=unit.label,
                    disposition=_text(extra, "disposition"),
                    disposition_is_proposal=False,
                    provenance=unit.provenance,
                    provenance_wording=unit.provenance,
                    source_id=unit.source_id or None,
                    location=unit.location or None,
                )
            )
        return found


# --- assembling the state -------------------------------------------------------------------------


def _fingerprint(sources: Sequence[SourceRecord]) -> str:
    """What the analysis was made from: each source's id, hash and role (the pipeline's rule)."""
    lines = sorted(f"{source.id}:{source.sha256}:{source.role}" for source in sources)
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


def _phase(screen: Screen) -> PhaseHeader:
    states: tuple[StepState, StepState, StepState, StepState]
    if screen == "collect":
        states = ("current", "todo", "todo", "todo")
    elif screen in ("assess", "running"):
        states = ("done", "current", "todo", "todo")
    else:
        states = ("done", "done", "current", "todo")
    return PhaseHeader(
        chip="In Progress",
        version=PROCESS_MAP_VERSION,
        approved=False,
        steps=[
            PhaseStepView(name=n, state=s) for n, s in zip(PHASE_STEP_NAMES, states, strict=True)
        ],
    )


def _totals(items: Sequence[SourceItem]) -> Totals:
    counted = all(item.coverage is not None for item in items)
    covered = [item.coverage for item in items if item.coverage is not None]
    return Totals(
        sources=len(items),
        pages=sum(item.pages or 0 for item in items),
        read_as_text=sum(c.read_as_text for c in covered) if counted else None,
        read_from_images=sum(c.read_from_images for c in covered) if counted else None,
        cannot_be_read=sum(c.cannot_be_read for c in covered) if counted else None,
    )


def _unread_view(unread: Mapping[str, Sequence[int]], stored: StoredState) -> UnreadView:
    acknowledged = stored.unread_acknowledged
    covered = (
        bool(unread) and acknowledged is not None and not _unread_unacknowledged(unread, stored)
    )
    return UnreadView(
        has_unreadable=bool(unread),
        pages=[UnreadSource(source_id=s, pages=list(p)) for s, p in sorted(unread.items())],
        acknowledged=covered,
        acknowledged_by=acknowledged.by if covered and acknowledged else None,
        acknowledged_at=acknowledged.at if covered and acknowledged else None,
    )


def _findings(
    view: DiscoverView,
    *,
    computed: ComputedOpenItems,
    units: Mapping[str, UnitView],
    linked: bool,
    control: Sequence[ControlPointView],
) -> Findings:
    """The read model of the Process Map from a view: handovers by the R3 rule, control points,
    flags, the Needs Review count and the computed counts, all from `derive.py`."""
    handover = derive.compute_handovers(view.steps, view.flows, view.stages, view.lanes)
    open_of_step: dict[str, list[str]] = {}
    for item in computed.items:
        if item.step_id is not None:
            open_of_step.setdefault(item.step_id, []).append(item.id)
    steps: list[StepOut] = []
    needing = 0
    for step in view.steps:
        mine = open_of_step.get(step.id, [])
        flags = derive.review_flags(step, units, mine)
        needs = derive.needs_review(step, units, mine)
        needing += 1 if needs else 0
        known = linked and step.unit_ids is not None
        steps.append(
            StepOut(
                id=step.id,
                label=step.label,
                lane_id=step.lane_id,
                stage_id=step.stage_id,
                variant=step.variant,
                basis=step.basis,
                confidence=step.confidence,
                provenance=step.provenance,
                verification=step.verification,
                review=step.review,
                unit_ids=None if step.unit_ids is None else list(step.unit_ids),
                is_control=step.is_control,
                source_id=step.source_id,
                location=step.location,
                mode=step.mode,
                added_by_person=step.added_by_person,
                flags=FlagsOut(
                    image_read_unchecked=flags.image_read_unchecked,
                    inferred_low=flags.inferred_low,
                    has_open_item=flags.has_open_item,
                ),
                needs_review=needs,
                capability_paths=(
                    [
                        PathOut(l3_id=p.l3_id, l4_id=p.l4_id)
                        for p in derive.step_capability_paths(step.unit_ids, units)
                    ]
                    if known
                    else None
                ),
                outside_the_map=derive.is_outside_the_map(step.unit_ids, units) if known else None,
            )
        )
    variants = list(dict.fromkeys(step.variant for step in view.steps if step.variant))
    return Findings(
        stages=[StageOut(id=s.id, name=s.name) for s in view.stages],
        lanes=[
            LaneOut(id=lane.id, name=lane.name, variant=lane.variant, not_stated=lane.not_stated)
            for lane in view.lanes
        ],
        variants=variants,
        steps=steps,
        flows=[
            FlowOut(
                from_id=f.from_id,
                to_id=f.to_id,
                kind=f.kind,
                removed=f.removed,
                variant=f.variant,
                source_id=f.source_id,
                location=f.location,
                basis=f.basis,
                confidence=f.confidence,
                provenance=f.provenance,
                verification=f.verification,
            )
            for f in view.flows
        ],
        handovers=[
            HandoverOut(
                id=h.id,
                variant=h.variant,
                from_lane=h.from_lane,
                to_lane=h.to_lane,
                from_step=h.from_step,
                to_step=h.to_step,
                backward=h.backward,
            )
            for h in handover.handovers
        ],
        unknown_lane_edges=handover.unknown_lane_count,
        unresolved_flows=handover.unresolved_flow_count,
        backward_flows=[
            BackwardFlowOut(variant=b.variant, from_step=b.from_step, to_step=b.to_step)
            for b in handover.backward_flows
        ],
        control_points=[
            ControlPointOut(
                step_id=c.step_id, variant=c.variant, via=c.via, path_names=list(c.path_names)
            )
            for c in control
        ],
        open_items=[
            OpenItemOut(
                kind=i.kind,
                id=i.id,
                source_id=i.source_id,
                page=i.page,
                step_id=i.step_id,
                reason=i.reason,
            )
            for i in computed.items
        ],
        open_counts=OpenCounts(
            not_read=computed.not_read,
            outside_the_map=computed.outside_the_map,
            total=computed.total,
        ),
        needs_review=needing,
        map_version=view.map_version,
    )
