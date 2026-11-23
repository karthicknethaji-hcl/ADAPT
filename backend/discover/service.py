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

import logging
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from ai.prompt_loader import PromptError
from ai.runs import RunRecord, RunService
from ai.runs.models import ACTIVE_STATUSES
from app.services import review
from app.services.origin import has_live_content
from discover import (
    approve,
    derive,
    dispositions,
    edit_flows,
    edit_steps,
    live_views,
    page_check,
    step_details,
)
from discover.analysis import DiscoverAnalysis
from discover.edit_errors import EditConflict, NoSuchStep
from discover.errors import (
    AllowListUnreadable,
    DiscoverError,
    NoSuchSource,
)
from discover.extract_pipeline import REFUSED_ACTIVE as EXTRACT_REFUSED_ACTIVE
from discover.extract_pipeline import STAGE_KEYS as EXTRACT_STAGE_KEYS
from discover.extract_service import DiscoverExtract
from discover.extract_work import PIPELINE_ID as EXTRACT_PIPELINE_ID
from discover.guard import DEFAULT_ALLOW_LIST_PATH, LiveAiDecision, live_ai_decision
from discover.ingest import DiscoverIngest
from discover.locks import initiative_lock
from discover.map_context import (
    MapContext,
    load_live,
    load_reference,
    person_control_answers,
)
from discover.models import SourceCoverage, SourceRecord
from discover.pdf_pages import render_page_png
from discover.pipeline import PIPELINE_ID, REFUSED_ACTIVE, REFUSED_REFERENCE, StartRefused
from discover.reference_adapter import link_control_path_steps, read_reference_view
from discover.schemas import (
    PHASE_STEP_NAMES,
    AddStepBody,
    ApprovalBlockers,
    ApprovalVersionOut,
    ApprovalView,
    BackwardFlowOut,
    BaselineView,
    ControlPointOut,
    CoverageView,
    DiscoverState,
    DispositionBody,
    ExtractState,
    Findings,
    FlagsOut,
    FlowOut,
    HandoverOut,
    LaneOut,
    LiveAiView,
    NotSuppliedItem,
    OpenCounts,
    OpenItemOut,
    PageCheckResult,
    PathOut,
    PhaseHeader,
    PhaseStepView,
    Screen,
    SourceItem,
    StageOut,
    StaleView,
    StepDetails,
    StepEditBody,
    StepOut,
    StepReviewAction,
    StepState,
    Totals,
    UnreadSource,
    UnreadView,
)
from discover.stores import (
    ACTOR,
    KIND_EVIDENCE,
    KIND_FLOW,
    KIND_STEP,
    DiscoverStore,
    VersionCounts,
    VersionsFile,
)
from discover.stores import (
    DiscoverState as StoredState,
)
from discover.views import (
    ComputedItem,
    ComputedOpenItems,
    ControlPointView,
    DiscoverView,
    FlowView,
    UnitView,
)
from frame.models import CapabilityNode
from frame.store import MapStore
from loaders.reference_manifest import PAGE_IMAGE_SOURCE
from repository.clock import Clock, utc_now
from repository.errors import RecordNotFound, RepositoryError
from repository.interface import Repository
from repository.models import InitiativeRecord, Unit

logger = logging.getLogger(__name__)

PAGES_SUBFOLDER: Final = "pages"
REFERENCE_IMAGE_TYPE: Final = "image/jpeg"
PNG_TYPE: Final = "image/png"
#: The statuses of an analysis run that ended without finishing: the next start is its Retry.
RETRYABLE_STATUSES: Final = frozenset({"failed", "cancelled", "partial"})
NOTHING_TO_RETRY: Final = "There is no analysis to retry. Nothing was started."
NOTHING_TO_RETRY_EXTRACT: Final = "There is no extraction to retry. Nothing was started."

REFERENCE_REFUSES_SOURCES: Final = (
    "The loaded reference data does not take new documents. Nothing was changed."
)
REFERENCE_REFUSES_ACKNOWLEDGE: Final = (
    "The loaded reference data has no pages to acknowledge. Nothing was changed."
)
RUN_ACTIVE_REFUSES_SOURCES: Final = (
    "An analysis is running, so documents cannot be added or changed now. Nothing was changed."
)
MAP_BUILT_REFUSES_SOURCES: Final = (
    "Documents and roles cannot be changed after the analysis has built the map. "
    "Nothing was changed."
)
RUN_ACTIVE_REFUSES_ACKNOWLEDGE: Final = (
    "An analysis is running, so unread pages cannot be acknowledged now. Nothing was changed."
)
NOTHING_UNREAD: Final = "No page needs to be acknowledged. Nothing was changed."
RUN_ACTIVE_REFUSES_EDITS: Final = (
    "An analysis is running, so the map cannot be changed now. Nothing was changed."
)
NO_MAP_YET: Final = "There is no process map to change yet. Nothing was changed."


@dataclass(frozen=True, slots=True)
class _Snapshot:
    """What approval reads, in one go: the findings shown (None when there is no map), whether the
    Frame baseline is there, the source ids and the page count (None: not recorded)."""

    findings: Findings | None
    baseline_ok: bool
    source_ids: list[str]
    pages: int | None
    #: The stages the analysis finished, for a live initiative. None for the reference initiative,
    #: whose loaded data stands in for them.
    completed: tuple[str, ...] | None = None


class DiscoverRefused(DiscoverError):
    """A change was refused, and why. Nothing was changed. `str(error)` is safe to show."""


class ReferenceProtected(DiscoverRefused):
    """The loaded reference data takes no new documents and no acknowledgement (REF-09)."""


class RunInProgress(DiscoverRefused):
    """A run is active, so sources cannot be added or changed."""


class MapAlreadyBuilt(DiscoverRefused):
    """The analysis has built the map, so the documents and their roles can no longer change: a
    Retry would otherwise refuse to run (M5 review, finding 10c)."""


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


# --- the service ----------------------------------------------------------------------------------


class DiscoverService:
    def __init__(
        self,
        repository: Repository,
        runs: RunService,
        *,
        switch_on: bool,
        extract_concurrency: int = 4,
        discover_concurrency: int = 1,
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
        self._analysis = DiscoverAnalysis(
            repository,
            runs,
            live_ai_on_non_synthetic_data=switch_on,
            ingest=self._ingest,
            clock=clock,
            allow_list_path=allow_list_path,
            concurrency=discover_concurrency,
        )
        self._extract = DiscoverExtract(
            repository,
            runs,
            switch_on=switch_on,
            concurrency=extract_concurrency,
            ingest=self._ingest,
            clock=clock,
            allow_list_path=allow_list_path,
        )
        self._clock = clock

    # --- changing things ----------------------------------------------------------------------

    def _live_record(self, initiative_id: str, reference_message: str) -> InitiativeRecord:
        record = self._repository.get_initiative(initiative_id)
        if record.reference:
            raise ReferenceProtected(reference_message)
        return record

    def _refuse_if_map_built(self, initiative_id: str) -> None:
        if "assembled" in self._store.read_state(initiative_id).completed:
            raise MapAlreadyBuilt(MAP_BUILT_REFUSES_SOURCES)

    def add_source(
        self, initiative_id: str, file_name: str, data: bytes | bytearray
    ) -> SourceRecord:
        """Add one PDF with the role As-Is (DIS-02). Raises ReferenceProtected, RunInProgress or
        SourceRefused (a file refused whole); nothing is kept then."""
        with initiative_lock(initiative_id):
            self._live_record(initiative_id, REFERENCE_REFUSES_SOURCES)
            self.ensure_editable(initiative_id)
            if self._runs.has_active_run(initiative_id):
                raise RunInProgress(RUN_ACTIVE_REFUSES_SOURCES)
            self._refuse_if_map_built(initiative_id)
            return self._ingest.add_source(initiative_id, file_name, data)

    def set_role(self, initiative_id: str, source_id: str, role: str) -> SourceRecord:
        """Change a source's role (DIS-03). Raises ReferenceProtected, RunInProgress, NoSuchSource
        or RoleRefused; nothing is changed then."""
        with initiative_lock(initiative_id):
            self._live_record(initiative_id, REFERENCE_REFUSES_SOURCES)
            self.ensure_editable(initiative_id)
            if self._runs.has_active_run(initiative_id):
                raise RunInProgress(RUN_ACTIVE_REFUSES_SOURCES)
            self._ingest.get_source(initiative_id, source_id)  # a source that is not there is a 404
            self._refuse_if_map_built(initiative_id)
            return self._ingest.set_role(initiative_id, source_id, role)

    def acknowledge_unread(self, initiative_id: str) -> None:
        """Record that the pages that cannot be read are acknowledged: who (`local`) and when
        (DIS-06). Raises NothingToAcknowledge when every page can be read."""
        with initiative_lock(initiative_id):
            self._live_record(initiative_id, REFERENCE_REFUSES_ACKNOWLEDGE)
            self.ensure_editable(initiative_id)
            if self._runs.has_active_run(initiative_id):
                raise RunInProgress(RUN_ACTIVE_REFUSES_ACKNOWLEDGE)
            unread = self._unread_pages(initiative_id)
            if not unread:
                raise NothingToAcknowledge(NOTHING_UNREAD)
            self._store.acknowledge_unread(initiative_id, unread)

    def start_analysis(self, initiative_id: str) -> RunRecord:
        """Start the analysis run (DIS-08). Raises StartRefused with the pipeline's own reason (the
        text Start shows when it is disabled), or RunRefused or RunConflict from the run service.
        Nothing is started then. A frozen baseline refuses first (EditConflict)."""
        with initiative_lock(initiative_id):
            self.ensure_editable(initiative_id)
            return self._analysis.start(initiative_id)

    def retry(self, initiative_id: str) -> RunRecord:
        """Retry after an analysis that failed, was cancelled or ended partial: the pipeline runs
        again only the calls that did not finish (DIS-09, AIS-13). Raises StartRefused with
        NOTHING_TO_RETRY when there is no such run, else as `start_analysis`."""
        with initiative_lock(initiative_id):
            self.ensure_editable(initiative_id)
            run = self._latest_run(initiative_id)
            if run is None or run.status not in RETRYABLE_STATUSES:
                raise StartRefused(NOTHING_TO_RETRY)
            return self._analysis.start(initiative_id)

    def _open_if_frozen(self, initiative_id: str) -> None:
        """Extraction adds roles, rules and RACI, which the approved baseline froze, so a frozen
        baseline has its next version opened first (the M6 amendments of 22 Nov 2026)."""
        versions = self._store.read_versions(initiative_id)
        if approve.is_frozen(versions):
            self._store.write_versions(initiative_id, approve.opened_file(versions))

    def start_extract(self, initiative_id: str) -> RunRecord:
        """Start the extraction of roles, rules and RACI (M6b). A frozen baseline has its next
        version opened first, once the start is known to be allowed. Raises StartRefused with the
        pipeline's own reason, or RunRefused or RunConflict from the run service. Nothing is started
        and no version is opened then."""
        with initiative_lock(initiative_id):
            reason = self._extract.refusal(initiative_id)
            if reason is not None:
                raise StartRefused(reason)
            self._open_if_frozen(initiative_id)
            return self._extract.start(initiative_id)

    def retry_extract(self, initiative_id: str) -> RunRecord:
        """Retry after an extraction that failed, was cancelled or ended partial: only the stages
        that did not finish run again. Raises StartRefused with NOTHING_TO_RETRY when there is no
        such run."""
        with initiative_lock(initiative_id):
            run = self._latest_extract_run(initiative_id)
            if run is None or run.status not in RETRYABLE_STATUSES:
                raise StartRefused(NOTHING_TO_RETRY_EXTRACT)
            return self.start_extract(initiative_id)

    def _latest_extract_run(self, initiative_id: str) -> RunRecord | None:
        runs = [
            r for r in self._runs.list_runs(initiative_id).runs if r.pipeline == EXTRACT_PIPELINE_ID
        ]
        return runs[-1] if runs else None

    def extract_state(self, initiative_id: str) -> ExtractState:
        """What the Roles and RACI tab needs to offer Extract, Retry and the run's progress."""
        record = self._repository.get_initiative(initiative_id)
        refusal = self._extract.refusal(initiative_id)
        done = [
            key
            for key in EXTRACT_STAGE_KEYS
            if key in self._store.read_state(initiative_id).completed
        ]
        run = None if record.reference else self._latest_extract_run(initiative_id)
        return ExtractState(
            reference=record.reference,
            can_extract=refusal is None,
            cannot_extract_reason=refusal,
            # A run that has just ended may still be counted as active for a moment; that is not a
            # reason to hide Retry, and the panel stops asking once the run has ended.
            can_retry=refusal in (None, EXTRACT_REFUSED_ACTIVE)
            and run is not None
            and run.status in RETRYABLE_STATUSES,
            extracted=len(done) == len(EXTRACT_STAGE_KEYS),
            completed=done,
            run=run,
        )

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

    # --- editing the Process Map (M5b; spec 05 DIS-13 to DIS-18) ----------------------------------

    def ensure_editable(self, initiative_id: str) -> None:
        """The ONE place a write to the Process Map is allowed or refused. While the baseline is
        approved and no later version is open, it refuses with one sentence (R6): "Process Map
        baseline approved. Version 0.1 is frozen. Open version 0.2 to change it." Every edit goes
        through here: steps, flows, page checks, dispositions, and the sources the baseline froze.
        Raises EditConflict (HTTP 409); nothing was changed."""
        versions = self._store.read_versions(initiative_id)
        if approve.is_frozen(versions):
            raise EditConflict(approve.frozen_sentence(versions))

    def _read_context(self, initiative_id: str, record: InitiativeRecord) -> MapContext:
        if record.reference:
            try:
                return load_reference(self._repository, initiative_id)
            except RecordNotFound as error:
                if error.what == "initiative":
                    raise
                raise EditConflict(NO_MAP_YET) from None  # the reference data was not loaded
        if "assembled" not in self._store.read_state(initiative_id).completed:
            raise EditConflict(NO_MAP_YET)
        return load_live(self._repository, self._store, initiative_id)

    def _edit_context(self, initiative_id: str) -> MapContext:
        """The map as stored, for a change. Raises RecordNotFound, EditConflict (no map yet, an
        analysis is running) or whatever `ensure_editable` refuses with."""
        record = self._repository.get_initiative(initiative_id)
        self.ensure_editable(initiative_id)
        if self._runs.has_active_run(initiative_id):
            raise EditConflict(RUN_ACTIVE_REFUSES_EDITS)
        return self._read_context(initiative_id, record)

    def _commit(self, initiative_id: str, writes: Sequence[tuple[str, Sequence[Unit]]]) -> None:
        """Keep every write or none: when one fails, those already kept are put back as they were
        (the Frame service's pattern) and the error is raised. If putting back fails too, that is
        logged here; the caller sees the first error."""
        before = {kind: self._repository.list_units(initiative_id, kind) for kind, _ in writes}
        done: list[str] = []
        try:
            for kind, units in writes:
                self._repository.replace_units(initiative_id, kind, units)
                done.append(kind)
        except RepositoryError:
            for kind in reversed(done):
                try:
                    self._repository.replace_units(initiative_id, kind, before[kind])
                except RepositoryError as restore_error:
                    logger.error(
                        "A change to the map could not be taken back for %s (%s). The map may "
                        "hold half of a change until the next successful one.",
                        kind,
                        type(restore_error).__name__,
                    )
            raise

    @staticmethod
    def _replaced(units: Sequence[Unit], new: Unit) -> list[Unit]:
        return [new if unit.id == new.id else unit for unit in units]

    def _control_points(self, ctx: MapContext) -> tuple[ControlPointView, ...]:
        answers = person_control_answers(ctx.step_units)
        if not ctx.reference:
            return derive.control_points(ctx.steps, None, answers)
        linked: dict[str, tuple[str, ...]] = {}
        for variant in {path.variant for path in ctx.recorded_control_paths}:
            paths = [p for p in ctx.recorded_control_paths if p.variant == variant]
            linked.update(link_control_path_steps(paths, ctx.step_units))
        names = {path.id: path.name for path in ctx.recorded_control_paths}
        return derive.control_points(
            ctx.steps, {names[pid]: found for pid, found in linked.items()}, answers
        )

    def _source_files(self, initiative_id: str, record: InitiativeRecord) -> dict[str, str | None]:
        if record.reference:
            return {
                source.id: source.recorded_file
                for source in read_reference_view(self._repository, initiative_id).sources
            }
        return {s.id: s.file_name for s in self._ingest.list_sources(initiative_id)}

    def _details(self, initiative_id: str, ctx: MapContext, step_id: str) -> StepDetails:
        unit, view = ctx.step_unit(step_id), ctx.step(step_id)
        if unit is None or view is None:
            raise NoSuchStep(step_id)
        record = self._repository.get_initiative(initiative_id)
        linked = (
            not record.reference and "linked" in self._store.read_state(initiative_id).completed
        )
        open_ids = [
            item.id
            for item in derive.computed_open_items(
                None,
                None,
                ctx.steps if linked else None,
                ctx.units if linked else None,
            ).items
            if item.step_id == step_id
        ]
        capability_map = self._maps.read_map(initiative_id)
        nodes: dict[str, CapabilityNode] = (
            {node.id: node for node in capability_map.nodes} if capability_map else {}
        )
        paths = [
            point.path_names for point in self._control_points(ctx) if point.step_id == step_id
        ]
        return step_details.build_details(
            unit=unit,
            view=view,
            ctx=ctx,
            files=self._source_files(initiative_id, record),
            nodes=nodes,
            open_item_ids=open_ids,
            linked=linked,
            control_path_names=paths[0] if paths else (),
        )

    def step_details(self, initiative_id: str, step_id: str) -> StepDetails:
        """The Details of one step (DIS-15 to DIS-18). Raises NoSuchStep. Reads only."""
        record = self._repository.get_initiative(initiative_id)
        return self._details(initiative_id, self._read_context(initiative_id, record), step_id)

    def _changed_step(
        self, initiative_id: str, step_id: str, change: Callable[[Unit], Unit]
    ) -> StepDetails:
        """Apply a change to one step under the file's lock and return its Details."""
        self._repository.update_unit(initiative_id, KIND_STEP, step_id, change)
        return self._details(initiative_id, self._edit_context(initiative_id), step_id)

    def review_step(
        self, initiative_id: str, step_id: str, action: StepReviewAction, note: str | None
    ) -> StepDetails:
        """Accept, Reject, Restore or Reset a step (DIS-16, FND-11) by the review module's rules.
        Reset also withdraws the page checks of the units the step cites that a person made."""
        with initiative_lock(initiative_id):
            ctx = self._edit_context(initiative_id)
            unit = ctx.step_unit(step_id)
            if unit is None:
                raise NoSuchStep(step_id)
            if action == "reset":
                self._reset_step(initiative_id, ctx, unit)
                return self._details(initiative_id, self._edit_context(initiative_id), step_id)
            return self._changed_step(
                initiative_id,
                step_id,
                lambda current: edit_steps.apply_review(current, action, note, self._clock),
            )

    def _reset_step(self, initiative_id: str, ctx: MapContext, unit: Unit) -> None:
        cited = live_views.strings(live_views.extra_of(unit), "unit_ids") or ()
        by_id = {item.id: item for item in ctx.evidence}
        checked = page_check.checked_cited_ids(by_id, cited)
        if not checked:
            self._repository.update_unit(
                initiative_id,
                KIND_STEP,
                unit.id,
                lambda current: edit_steps.apply_review(current, "reset", None, self._clock),
            )
            return
        # The step's own review is reset only if it has one; the page checks are withdrawn either
        # way, in the same commit, so a failure leaves both as they were.
        step = (
            unit
            if unit.review == "not_reviewed"
            else edit_steps.apply_review(unit, "reset", None, self._clock)
        )
        evidence = page_check.withdraw_for_step(ctx.evidence, checked, unit.id, self._clock)
        self._commit(
            initiative_id,
            [
                (KIND_STEP, self._replaced(ctx.step_units, step)),
                (KIND_EVIDENCE, evidence),
            ],
        )

    def edit_step(self, initiative_id: str, step_id: str, body: StepEditBody) -> StepDetails:
        """Edit a step's description, role, stage or control point (DIS-16, V10). The reason is
        required and the original values stay in the history."""
        with initiative_lock(initiative_id):
            ctx = self._edit_context(initiative_id)
            unit = ctx.step_unit(step_id)
            if unit is None:
                raise NoSuchStep(step_id)
            edit_steps.require_reason(body.reason)
            given = frozenset(body.model_fields_set - {"reason"})
            changes = edit_steps.edit_changes(
                ctx,
                unit,
                label=body.label,
                lane=body.lane,
                stage=body.stage,
                control_point=body.control_point,
                given=given,
            )
            return self._changed_step(
                initiative_id,
                step_id,
                lambda current: edit_steps.apply_edit(current, changes, body.reason, self._clock),
            )

    def comment_step(self, initiative_id: str, step_id: str, text: str) -> StepDetails:
        """Add a comment to a step (DIS-18). It is a history entry; nothing else changes."""
        with initiative_lock(initiative_id):
            ctx = self._edit_context(initiative_id)
            if ctx.step_unit(step_id) is None:
                raise NoSuchStep(step_id)
            return self._changed_step(
                initiative_id,
                step_id,
                lambda current: edit_steps.apply_comment(current, text, self._clock),
            )

    def add_step(self, initiative_id: str, body: AddStepBody) -> StepDetails:
        """Add a step the documents do not show, with its connections or nothing (DIS-13)."""
        with initiative_lock(initiative_id):
            ctx = self._edit_context(initiative_id)
            planned = edit_steps.plan_add_step(
                ctx,
                label=body.label,
                lane=body.lane,
                stage=body.stage,
                comes_after=body.comes_after,
                flows_into=body.flows_into,
                reason=body.reason,
                variant=body.variant,
                at=self._clock(),
            )
            writes: list[tuple[str, Sequence[Unit]]] = [
                (KIND_STEP, [*ctx.step_units, planned.step])
            ]
            if planned.flows:
                writes.append((KIND_FLOW, [*ctx.flow_units, *planned.flows]))
            self._commit(initiative_id, writes)
            return self._details(initiative_id, self._edit_context(initiative_id), planned.step.id)

    def _flows_of(self, initiative_id: str) -> list[FlowOut]:
        return [_flow_out(flow) for flow in self._edit_context(initiative_id).flows]

    def connect_steps(self, initiative_id: str, from_step: str, to_step: str) -> list[FlowOut]:
        """Connect two steps (DIS-14): a flow the person added, left to right."""
        with initiative_lock(initiative_id):
            ctx = self._edit_context(initiative_id)
            flows = edit_flows.add_flow(ctx, from_step, to_step, at=self._clock())
            self._commit(initiative_id, [(KIND_FLOW, flows)])
            return self._flows_of(initiative_id)

    def disconnect_steps(
        self, initiative_id: str, from_step: str, to_step: str, reason: str | None
    ) -> list[FlowOut]:
        """Remove the flow between two steps (DIS-14). A flow the documents show needs a reason."""
        with initiative_lock(initiative_id):
            ctx = self._edit_context(initiative_id)
            try:
                flows = edit_flows.remove_flow(ctx, from_step, to_step, reason, at=self._clock())
            except review.ReviewRuleViolation as error:
                raise EditConflict(str(error)) from None
            self._commit(initiative_id, [(KIND_FLOW, flows)])
            return self._flows_of(initiative_id)

    def check_page(
        self, initiative_id: str, source_id: str, page: int, *, confirm: bool
    ) -> PageCheckResult:
        """Mark This Page as Checked (R2, V8). With `confirm` false it only counts. Raises
        NoSuchSource or NoSuchPage."""
        record = self._repository.get_initiative(initiative_id)
        self._known_page(initiative_id, record, source_id, page)
        with initiative_lock(initiative_id):
            evidence = self._repository.list_units(initiative_id, KIND_EVIDENCE)
            count = page_check.count_page(evidence, source_id, page)
            waiting = len(count.waiting)
            if not confirm:
                return PageCheckResult(
                    units_affected=waiting, units_rejected_on_page=count.rejected, applied=False
                )
            self.ensure_editable(initiative_id)
            if self._runs.has_active_run(initiative_id):
                raise EditConflict(RUN_ACTIVE_REFUSES_EDITS)
            if not waiting:
                return PageCheckResult(
                    units_affected=0, units_rejected_on_page=count.rejected, applied=False
                )
            marked = page_check.apply_page_check(evidence, source_id, page, self._clock)
            self._commit(initiative_id, [(KIND_EVIDENCE, marked)])
            return PageCheckResult(
                units_affected=waiting, units_rejected_on_page=count.rejected, applied=True
            )

    def _known_page(
        self, initiative_id: str, record: InitiativeRecord, source_id: str, page: int
    ) -> None:
        if page < 1:
            raise NoSuchPage
        if record.reference:
            known = {s.id for s in read_reference_view(self._repository, initiative_id).sources}
            if source_id not in known:
                raise NoSuchSource(source_id)
            return
        if page > self._ingest.get_source(initiative_id, source_id).pages:
            raise NoSuchPage

    # --- approving the Process Map baseline (M5b; R6, DIS-37) ---------------------------------

    def approve_baseline(self, initiative_id: str) -> DiscoverState:
        """Freeze the Process Map baseline as the next version and write its version record
        (DIS-37, as FRM-18). Raises ApprovalRefused with the plain reason when the gate says no;
        nothing is changed then. The record and the flip of the state are one atomic write, so a
        failed write leaves the file as it was. Approving does not close Discover."""
        with initiative_lock(initiative_id):
            record = self._repository.get_initiative(initiative_id)
            versions = self._store.read_versions(initiative_id)
            snapshot = self._snapshot(record)
            facts = self._facts(
                snapshot.findings,
                run_active=self._runs.has_active_run(initiative_id),
                baseline_ok=snapshot.baseline_ok,
                completed=snapshot.completed,
            )
            approve.check_gate(versions, facts)
            findings = snapshot.findings
            if findings is None:  # the gate refused already: kept for the type checker
                raise approve.ApprovalRefused(approve.NO_MAP)
            written = approve.build_record(
                versions,
                at=self._clock(),
                mode="reference" if record.reference else "live",
                map_version=findings.map_version,
                sources_used=snapshot.source_ids,
                counts=self._counts(initiative_id, findings, snapshot),
                checks_run=self._checks_run(initiative_id, record),
                completed=snapshot.completed,
            )
            self._store.write_versions(initiative_id, approve.approved_file(versions, written))
            return self.state(initiative_id)

    def open_next_version(self, initiative_id: str) -> DiscoverState:
        """Open the next version (0.2 after 0.1) as a draft: edits are allowed again, the earlier
        version record stays, and the next approval writes the new label (FRM-19). Raises
        ApprovalRefused when no baseline is approved or a draft is already open."""
        with initiative_lock(initiative_id):
            self._repository.get_initiative(initiative_id)
            versions = self._store.read_versions(initiative_id)
            approve.check_can_open(versions)
            self._store.write_versions(initiative_id, approve.opened_file(versions))
            return self.state(initiative_id)

    def edit_item(self, initiative_id: str, item_id: str, body: DispositionBody) -> NotSuppliedItem:
        """Change a Not Supplied item's disposition to Needed or Decide, with a reason that stays in
        the history with the original (DIS-07, FND-11). Raises NoSuchItem, EditRefused (no reason),
        EditConflict (frozen, running, not found yet, already that); nothing is changed then."""
        with initiative_lock(initiative_id):
            record = self._repository.get_initiative(initiative_id)
            self.ensure_editable(initiative_id)
            if self._runs.has_active_run(initiative_id):
                raise EditConflict(RUN_ACTIVE_REFUSES_EDITS)
            if record.reference:
                return self._edit_reference_item(initiative_id, item_id, body)
            if "items" not in self._store.read_state(initiative_id).completed:
                raise EditConflict(dispositions.NOT_FOUND_ITEMS + " Nothing was changed.")
            file = self._store.read_open_items(initiative_id)
            changed = dispositions.edit_live(
                file, item_id, body.disposition, body.reason, at=self._clock(), actor=ACTOR
            )
            self._store.write_open_items(initiative_id, changed)
            item = next(item for item in changed.items if item.id == item_id)
            return dispositions.live_item_out(item)

    def _edit_reference_item(
        self, initiative_id: str, item_id: str, body: DispositionBody
    ) -> NotSuppliedItem:
        found = next(
            (
                unit
                for unit in self._repository.list_units(initiative_id, dispositions.KIND_ITEM)
                if unit.id == item_id and dispositions.is_reference_not_supplied(unit)
            ),
            None,
        )
        if found is None:
            raise dispositions.NoSuchItem(item_id)
        changed = self._repository.update_unit(
            initiative_id,
            dispositions.KIND_ITEM,
            item_id,
            lambda current: dispositions.edit_reference(
                current, body.disposition, body.reason, self._clock
            ),
        )
        return dispositions.reference_item_out(changed)

    def _snapshot(self, record: InitiativeRecord) -> _Snapshot:
        initiative_id = record.id
        if record.reference:
            try:
                view = read_reference_view(self._repository, initiative_id)
            except RecordNotFound as error:
                if error.what == "initiative":
                    raise
                return _Snapshot(None, True, [], None)
            return _Snapshot(
                self._reference_findings(initiative_id, view),
                True,  # the reference's supplied map counts as its baseline [P]
                [source.id for source in view.sources],
                None,
            )
        sources = self._ingest.list_sources(initiative_id)
        stored = self._store.read_state(initiative_id)
        findings = (
            self._live_findings(initiative_id, stored)[0]
            if "assembled" in stored.completed
            else None
        )
        baseline, _ = self._baseline(initiative_id, reference=False)
        return _Snapshot(
            findings,
            baseline.confirmed,
            [s.id for s in sources],
            sum(s.pages for s in sources),
            tuple(stored.completed),
        )

    @staticmethod
    def _facts(
        findings: Findings | None,
        *,
        run_active: bool,
        baseline_ok: bool,
        completed: Collection[str] | None = None,
    ) -> approve.Facts:
        """What the gate reads, from the findings the screen shows. Counts steps that are not
        rejected; the flag of an image-read step that no person checked is spec 05 5.2's.
        `completed` is the stages a live analysis finished; every one is needed (finding 1 of the M5
        review), and the link stage must have recorded the map version it linked against. None for
        the reference initiative, whose loaded data stands in."""
        steps = [] if findings is None else [step for step in findings.steps if not step.rejected]
        missing: tuple[str, ...] = ()
        if completed is not None:
            missing = tuple(stage for stage in approve.STAGE_WORDS if stage not in completed)
            if (
                "assembled" not in missing
                and "linked" in completed
                and (findings is None or findings.map_version is None)
            ):
                missing = (*missing, "linked")
        return approve.Facts(
            analysed=findings is not None,
            steps=len(steps),
            unchecked_image_steps=sum(1 for step in steps if step.flags.image_read_unchecked),
            run_active=run_active,
            baseline_ok=baseline_ok,
            missing_stages=missing,
        )

    def _counts(self, initiative_id: str, findings: Findings, snapshot: _Snapshot) -> VersionCounts:
        rejected = {step.id for step in findings.steps if step.rejected}
        evidence = self._repository.list_units(initiative_id, KIND_EVIDENCE)
        return VersionCounts(
            sources=len(snapshot.source_ids),
            pages=approve.count_value(snapshot.pages),
            units=sum(1 for unit in evidence if review.is_counted(unit)),
            steps=sum(1 for step in findings.steps if not step.rejected),
            flows=sum(
                1
                for flow in findings.flows
                if not flow.removed and flow.from_id not in rejected and flow.to_id not in rejected
            ),
            stages=len(findings.stages),
            lanes=len(findings.lanes),
        )

    def _checks_run(self, initiative_id: str, record: InitiativeRecord) -> list[str]:
        """The verifiers the analysis ran, as the prompts of its finished runs name them (a stage
        that finished ran every one of them). Empty (so "Not recorded") for the reference
        initiative, or when the prompt library or a prompt cannot be read."""
        library = self._runs.library
        if record.reference:
            return []
        ran = set(self._store.read_state(initiative_id).run_ids)
        names: list[str] = []
        for run in self._runs.list_runs(initiative_id).runs:
            if run.run_id not in ran or run.status not in ("completed", "partial"):
                continue
            for ref in run.prompts:
                try:
                    named = library.load(ref.id, ref.version).verifiers
                except PromptError:
                    return []
                names.extend(name for name in named if name not in names)
        return names

    @staticmethod
    def _approval_views(
        versions: VersionsFile, facts: approve.Facts
    ) -> tuple[ApprovalView, ApprovalBlockers, bool]:
        found = approve.blockers(facts)
        frozen = approve.is_frozen(versions)
        label = approve.current_label(versions)
        shown = next((r for r in versions.versions if r.version == label), None)
        view = ApprovalView(
            version=label,
            date=shown.date if shown is not None else None,
            frozen=list(shown.frozen) if shown is not None else list(approve.FROZEN),
            not_built=list(shown.not_built) if shown is not None else list(approve.NOT_BUILT),
            not_built_text=approve.NOT_BUILT_TEXT,
            approved=frozen,
            draft=versions.draft is not None,
            footer=approve.footer_text(versions),
            versions=[
                ApprovalVersionOut(
                    version=r.version,
                    date=r.date,
                    confirmed_by=r.confirmed_by,
                    mode=r.mode,
                    map_version=r.map_version,
                )
                for r in versions.versions
            ],
        )
        blockers = ApprovalBlockers(
            unchecked_image_steps=found.unchecked_image_steps,
            other=found.other,
            footer=found.footer,
        )
        return view, blockers, not frozen and found.none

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

    def computed_open_item_count(self, initiative_id: str) -> int | None:
        """Not Read plus Outside the Map for Home (R12): the computed count of an analysed
        initiative, else None ("Not recorded"). The reference initiative's is None: its steps cite
        no evidence units, so nothing was computed for it. Reads only."""
        record = self._repository.get_initiative(initiative_id)
        if record.reference:
            return None
        stored = self._store.read_state(initiative_id)
        if "assembled" not in stored.completed:
            return None
        return self._live_findings(initiative_id, stored)[0].open_counts.total

    def computed_items(self, initiative_id: str) -> list[ComputedItem]:
        """The computed open items (Not Read, Outside the Map) of an analysed live initiative, for
        the Gaps tab (M6a). Empty for the reference initiative and for one not analysed: nothing was
        computed for it. Reads only."""
        record = self._repository.get_initiative(initiative_id)
        if record.reference:
            return []
        stored = self._store.read_state(initiative_id)
        if "assembled" not in stored.completed:
            return []
        findings = self._live_findings(initiative_id, stored)[0]
        return [
            ComputedItem(
                kind=item.kind,
                id=item.id,
                source_id=item.source_id,
                page=item.page,
                step_id=item.step_id,
                reason=item.reason,
            )
            for item in findings.open_items
        ]

    def stored_open_item_count(self, initiative_id: str) -> int | None:
        """The stored Not Supplied and Difference items of an analysed live initiative, for the
        recorded count on Home (M5 end-to-end check, O3); None for the reference initiative (its
        items are open_item units) and for one the analysis has not stored items for. Reads only."""
        if self._repository.get_initiative(initiative_id).reference:
            return None
        if "items" not in self._store.read_state(initiative_id).completed:
            return None
        return len(self._store.read_open_items(initiative_id).items)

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
        baseline, current_version = self._baseline(initiative_id, reference=False)
        versions = self._store.read_versions(initiative_id)
        live_ai = self._decision(sources)
        active = run is not None and run.status in ACTIVE_STATUSES
        # A run record that still says running (a stopped app left it) is not in the run service's
        # memory, so it is checked here as well; every other rule is the pipeline's own.
        refusal = REFUSED_ACTIVE if active else self._analysis.refusal(initiative_id)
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
        approval, blockers, can_approve = self._approval_views(
            versions,
            self._facts(
                findings,
                run_active=active or self._runs.has_active_run(initiative_id),
                baseline_ok=baseline.confirmed,
                completed=tuple(stored.completed),
            ),
        )
        return DiscoverState(
            initiative_id=initiative_id,
            name=record.name,
            screen=screen,
            phase=_phase(screen, versions),
            badge=None,
            live=has_live_content(self._repository, initiative_id),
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
            can_retry=refusal is None and run is not None and run.status in RETRYABLE_STATUSES,
            run=run,
            findings=findings,
            approval=approval,
            approval_blockers=blockers,
            can_approve=can_approve,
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
        return [dispositions.live_item_out(item) for item in found if item.kind == "Not Supplied"]

    def _live_findings(
        self, initiative_id: str, stored: StoredState
    ) -> tuple[Findings, list[str | None]]:
        """The process map the analysis stored, in the shape the reference initiative also has, and
        the map version of each placement (R9)."""
        ctx = load_live(self._repository, self._store, initiative_id)
        units = dict(ctx.units)
        steps = ctx.steps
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
            too_long_pages=not_read.too_long,
        )
        view = DiscoverView(
            stages=ctx.stages,
            lanes=ctx.lanes,
            steps=steps,
            flows=ctx.flows,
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
            control=derive.control_points(steps, None, person_control_answers(ctx.step_units)),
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
        versions = self._store.read_versions(initiative_id)
        approval, blockers, can_approve = self._approval_views(
            versions, self._facts(findings, run_active=False, baseline_ok=True)
        )
        return DiscoverState(
            initiative_id=initiative_id,
            name=record.name,
            screen=screen,
            phase=_phase(screen, versions),
            badge="reference",
            live=has_live_content(self._repository, initiative_id),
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
            approval=approval,
            approval_blockers=blockers,
            can_approve=can_approve,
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
            control=derive.control_points(
                view.steps, by_name, person_control_answers(tuple(step_units))
            ),
        )

    def _reference_not_supplied(self, initiative_id: str) -> list[NotSuppliedItem]:
        return [
            dispositions.reference_item_out(unit)
            for unit in self._repository.list_units(initiative_id, dispositions.KIND_ITEM)
            if dispositions.is_reference_not_supplied(unit)
        ]


# --- assembling the state -------------------------------------------------------------------------


def _phase(screen: Screen, versions: VersionsFile) -> PhaseHeader:
    """The phase header. Approving the baseline marks the four steps done and changes the chip; it
    does not change the Discover phase the rail and Home show (that is closed by M6)."""
    states: tuple[StepState, StepState, StepState, StepState]
    if approve.is_frozen(versions):
        states = ("done", "done", "done", "done")
    elif screen == "collect":
        states = ("current", "todo", "todo", "todo")
    elif screen in ("assess", "running"):
        states = ("done", "current", "todo", "todo")
    else:
        states = ("done", "done", "current", "todo")
    return PhaseHeader(
        chip=approve.chip_text(versions) or "In Progress",
        version=approve.current_label(versions),
        approved=approve.is_frozen(versions),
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


def _flow_out(f: FlowView) -> FlowOut:
    return FlowOut(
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
    control_ids = {point.step_id for point in control}
    open_of_step: dict[str, list[str]] = {}
    for item in computed.items:
        if item.step_id is not None:
            open_of_step.setdefault(item.step_id, []).append(item.id)
    first_handover: dict[str, str] = {}
    for h in handover.handovers:
        first_handover.setdefault(h.from_step, h.id)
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
                rejected=step.review == "rejected",
                edited=step.review == "edited",
                handover=first_handover.get(step.id),
                open_item_ids=list(mine),
                flag_words=step_details.flag_words(flags, mine),
                page=page_check.page_number(step.location),
                source_line=step_details.source_line(
                    step, control=step.id in control_ids and step.review != "rejected"
                ),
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
        flows=[_flow_out(f) for f in view.flows],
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
