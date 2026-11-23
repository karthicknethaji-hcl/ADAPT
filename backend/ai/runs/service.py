"""Starting, watching and cancelling runs (spec 02 AIS-11 to AIS-14, AIS-21).

A run is one thread, started here and ended by the runner. The service keeps the runs that are
active in memory, so progress is always the latest state, and reads everything else from the run
files (the repository). Rules it enforces:
- A live run needs LIVE_AI_ENABLED. A live run on the reference initiative also needs
  LIVE_AI_ON_REFERENCE_DATA (spec 00: "kept as a switch, not a gate"); it creates run files and
  never overwrites the loaded data (spec 10 REF-09).
- A reference run needs a recording, and never calls the gateway (AIS-14).
- One active run per initiative and pipeline; a second is refused, not queued.
- An initiative with an active run is reported busy, so it is not deleted under a run.
- At start-up, a run still marked running or cancelling is one the app stopped in the middle of.
  It is marked failed ("interrupted") and offered Retry; it is never shown as running for ever.

There is no HTTP route that starts a run. Each module adds its own, with its own pipeline and
inputs (M4 onward). The routes here only read and cancel.
"""

import logging
import threading
from dataclasses import dataclass
from typing import Final

from pydantic import BaseModel, ConfigDict, ValidationError

from ai.prompt_loader import Profile, PromptLibrary
from ai.runs.context import ModelGateway, Recording, RunContext
from ai.runs.models import (
    ACTIVE_STATUSES,
    Counts,
    RunError,
    RunFailed,
    RunMode,
    RunRecord,
    Stage,
)
from ai.runs.pipeline import PipelineDef
from ai.runs.runner import execute
from ai.runs.store import RunStore, file_ref
from repository.clock import Clock, utc_now
from repository.errors import RecordUnreadable, RepositoryError
from repository.interface import LoadedInitiative, Repository

logger = logging.getLogger(__name__)

NOT_RECORDED_COUNTS: Final = Counts()


class RunRefused(Exception):
    """A run was not started, and why. Nothing was created."""


class RunConflict(Exception):
    """A run of this pipeline is already active on this initiative."""


class RunNotActive(Exception):
    """The run has already ended, so it cannot be cancelled."""


class UnreadableRun(BaseModel):
    model_config = ConfigDict(frozen=True)

    run_id: str
    reason: str


class RunListing(BaseModel):
    model_config = ConfigDict(frozen=True)

    runs: list[RunRecord]
    #: A run folder whose record cannot be read. It never hides the others.
    unreadable: list[UnreadableRun]


@dataclass
class _Active:
    context: RunContext
    pipeline_id: str
    thread: threading.Thread | None = None


class RunService:
    def __init__(
        self,
        repository: Repository,
        library: PromptLibrary,
        gateway: ModelGateway | None,
        *,
        live_ai_enabled: bool,
        live_ai_on_reference_data: bool,
        clock: Clock = utc_now,
    ) -> None:
        self._repository = repository
        self._library = library
        self._gateway = gateway
        self._live_enabled = live_ai_enabled
        self._live_on_reference = live_ai_on_reference_data
        self._clock = clock
        self._lock = threading.Lock()
        self._active: dict[tuple[str, str], _Active] = {}
        # A run whose last record could not be written still ended; this is what it ended as.
        self._unsaved: dict[tuple[str, str], RunRecord] = {}

    @property
    def library(self) -> PromptLibrary:
        """The prompt library the runs render from. Read only: a service that reports what a run's
        prompts named (the Discover approval) asks for it here instead of reaching into a private
        attribute."""
        return self._library

    # --- starting -----------------------------------------------------------------------------

    def start(
        self,
        initiative_id: str,
        pipeline: PipelineDef,
        *,
        mode: RunMode = "live",
        recording: Recording | None = None,
        profile: Profile | None = None,
    ) -> RunRecord:
        """Start a run on its own thread and return its first record. Raises RunRefused,
        RunConflict, or a RepositoryError (no such initiative, or the run cannot be stored)."""
        initiative = self._repository.get_initiative(initiative_id)
        self._check_allowed(mode, recording, reference=initiative.reference)
        earlier = self._run_to_carry_on_from(initiative_id, pipeline, mode)
        with self._lock:
            if any(
                key[0] == initiative_id and active.pipeline_id == pipeline.pipeline_id
                for key, active in self._active.items()
            ):
                raise RunConflict(
                    f"A run of {pipeline.pipeline_id} is already in progress on this initiative. "
                    "Wait for it to end, or cancel it."
                )
            run_id = self._repository.create_run(initiative_id)
            store = RunStore(self._repository, initiative_id, run_id)
            key = (initiative_id, run_id)
            context = RunContext(
                record=self._carried_on(
                    self._first_record(initiative_id, run_id, pipeline, mode), earlier
                ),
                store=store,
                library=self._library,
                gateway=self._gateway if mode == "live" else None,
                recording=recording if mode == "reference" else None,
                cancel=threading.Event(),
                profile=profile,
                clock=self._clock,
            )
            store.save_record(context.snapshot())
            active = _Active(context, pipeline.pipeline_id)
            self._active[key] = active
        thread = threading.Thread(
            target=self._run, args=(key, context, pipeline), name=run_id, daemon=True
        )
        active.thread = thread
        try:
            thread.start()
        except RuntimeError:
            with self._lock:
                self._active.pop(key, None)
            context.finalize(
                cancelled=False,
                failure=RunFailed("start", "The run could not be started.", retryable=True),
            )
            raise RunRefused("The run could not be started. Nothing was changed.") from None
        return context.snapshot()

    def _run_to_carry_on_from(
        self, initiative_id: str, pipeline: PipelineDef, mode: RunMode
    ) -> RunRecord | None:
        """The last run of this pipeline on this initiative, if it ended without completing and the
        pipeline carries on (a Retry). None for a first run, or after a run that completed."""
        if not pipeline.carries_on or mode != "live":
            return None
        same = [
            record
            for record in self.list_runs(initiative_id).runs
            if record.pipeline == pipeline.pipeline_id and record.mode == "live"
        ]
        if not same or same[-1].status not in ("failed", "partial", "cancelled"):
            return None
        return same[-1]

    @staticmethod
    def _carried_on(record: RunRecord, earlier: RunRecord | None) -> RunRecord:
        """The first record of a run that carries on: the earlier run's counts and kept total, and
        a line saying so, so the screen shows where the analysis stands and not a fresh zero."""
        if earlier is None:
            return record
        counts = earlier.counts
        known = counts.proposed is not None or counts.verified is not None
        note = (
            f"This run carries on from {earlier.run_id}. Its counts include that run's: "
            f"{counts.proposed or 0} proposed, {counts.verified or 0} verified, "
            f"{counts.rejected or 0} rejected; {earlier.kept or 0} unit(s) kept so far."
        )
        return record.model_copy(
            update={
                "counts": counts if known else record.counts,
                "kept": earlier.kept,
                "warnings": [note],
            }
        )

    def _check_allowed(
        self, mode: RunMode, recording: Recording | None, *, reference: bool
    ) -> None:
        if mode == "reference":
            if recording is None:
                raise RunRefused("A reference run needs a recording to replay. No run was started.")
            return
        if not self._live_enabled:
            raise RunRefused(
                "Live AI is switched off. Set LIVE_AI_ENABLED=true in the environment file to "
                "allow model calls. No run was started."
            )
        if reference and not self._live_on_reference:
            raise RunRefused(
                "Live AI on the reference data is switched off. Set LIVE_AI_ON_REFERENCE_DATA=true "
                "in the environment file to allow it. No run was started."
            )
        if self._gateway is None:
            raise RunRefused("No model gateway is available. No run was started.")

    def _first_record(
        self, initiative_id: str, run_id: str, pipeline: PipelineDef, mode: RunMode
    ) -> RunRecord:
        return RunRecord(
            run_id=run_id,
            initiative=initiative_id,
            pipeline=pipeline.pipeline_id,
            mode=mode,
            prompts=[],
            models=[],
            status="running",
            stages=[Stage(name=stage.name, status="waiting") for stage in pipeline.stages],
            counts=NOT_RECORDED_COUNTS,
            rejections=[],
            reviews=[],
            parse_failures=[],
            flags=[],
            warnings=[],
            error=None,
            attempts=0,
            started_at=self._clock(),
            ended_at=None,
            cancel_requested_at=None,
            request_ref=file_ref(run_id, "request"),
            response_ref=file_ref(run_id, "response"),
            result_ref=None,
        )

    def _run(self, key: tuple[str, str], context: RunContext, pipeline: PipelineDef) -> None:
        saved = True
        try:
            execute(context, pipeline)
        except RepositoryError:
            saved = False
            logger.error("The final record of run %s could not be written.", key[1])
        except Exception as error:  # execute handles a stage's errors; this is a runner bug
            saved = False
            logger.error("Run %s ended unexpectedly (%s).", key[1], type(error).__name__)
            logger.debug("Trace of the failure in run %s.", key[1], exc_info=True)
        finally:
            with self._lock:
                self._active.pop(key, None)
                if not saved:
                    self._unsaved[key] = context.snapshot()

    # --- reading ------------------------------------------------------------------------------

    def get(self, initiative_id: str, run_id: str) -> RunRecord:
        """The run as it is now. Raises RecordNotFound, UnsafeIdentifier or RecordUnreadable."""
        key = (initiative_id, run_id)
        with self._lock:
            active = self._active.get(key)
            unsaved = self._unsaved.get(key)
        if active is not None:
            return active.context.snapshot()
        if unsaved is not None:
            return unsaved
        return self._read(initiative_id, run_id)

    def _read(self, initiative_id: str, run_id: str) -> RunRecord:
        data = self._repository.read_run_file(initiative_id, run_id, "run")
        try:
            return RunRecord.model_validate(data)
        except ValidationError:
            raise RecordUnreadable(
                f"runs/{run_id}/run.json", "the run record does not have the expected fields"
            ) from None

    def list_runs(self, initiative_id: str) -> RunListing:
        """Every run of the initiative, oldest first. A run that cannot be read is listed apart."""
        records: list[RunRecord] = []
        unreadable: list[UnreadableRun] = []
        for run_id in self._repository.list_runs(initiative_id):
            try:
                records.append(self.get(initiative_id, run_id))
            except RecordUnreadable as error:
                unreadable.append(UnreadableRun(run_id=run_id, reason=error.reason))
            except RepositoryError as error:
                unreadable.append(UnreadableRun(run_id=run_id, reason=str(error)))
        return RunListing(runs=records, unreadable=unreadable)

    def has_active_run(self, initiative_id: str) -> bool:
        with self._lock:
            return any(key[0] == initiative_id for key in self._active)

    # --- cancelling ---------------------------------------------------------------------------

    def cancel(self, initiative_id: str, run_id: str) -> RunRecord:
        """Ask a run to stop at its next safe point (AIS-11, AIS-12). Raises RunNotActive if it
        has ended, or a RepositoryError if there is no such run."""
        with self._lock:
            active = self._active.get((initiative_id, run_id))
        if active is None:
            record = self.get(initiative_id, run_id)
            raise RunNotActive(f"The run has already ended ({record.status}). Nothing was changed.")
        asked = active.context.request_cancel()
        if asked.status not in ACTIVE_STATUSES:
            # The run ended between the lookup and the request: say so, as for any ended run.
            raise RunNotActive(f"The run has already ended ({asked.status}). Nothing was changed.")
        return asked

    def wait(self, initiative_id: str, run_id: str, timeout: float = 10.0) -> bool:
        """Wait for a run's thread to end. For tests and shutdown; returns False on timeout."""
        with self._lock:
            active = self._active.get((initiative_id, run_id))
        if active is None or active.thread is None:
            return True
        active.thread.join(timeout)
        return not active.thread.is_alive()

    # --- start-up -----------------------------------------------------------------------------

    def recover(self) -> int:
        """Mark every run left running or cancelling by a stopped app as failed (interrupted), so
        none is shown as running for ever. Returns how many it marked. Never raises: a start-up
        that cannot sweep is logged, and the app still starts."""
        marked = 0
        try:
            loads = self._repository.list_initiatives()
        except RepositoryError:
            logger.error(
                "The runs could not be checked at start-up: the data folder is unreadable."
            )
            return 0
        for load in loads:
            if not isinstance(load, LoadedInitiative):
                continue
            initiative_id = load.record.id
            try:
                run_ids = self._repository.list_runs(initiative_id)
            except RepositoryError:
                continue
            for run_id in run_ids:
                try:
                    record = self._read(initiative_id, run_id)
                    if record.status in ACTIVE_STATUSES:
                        self._mark_interrupted(record)
                        marked += 1
                except RepositoryError:
                    logger.error("Run %s could not be checked at start-up.", run_id)
        return marked

    def _mark_interrupted(self, record: RunRecord) -> None:
        stages = [
            stage.model_copy(
                update={
                    "status": "failed"
                    if stage.status == "in_progress"
                    else "not_run"
                    if stage.status == "waiting"
                    else stage.status
                }
            )
            for stage in record.stages
        ]
        error = RunError(
            kind="interrupted",
            message="The app stopped while this run was in progress, so the run did not finish.",
            retryable=True,
            kept=(
                f"{record.kept} verified unit(s) were kept." if record.kept else "No unit was kept."
            ),
        )
        ended = record.model_copy(
            update={"status": "failed", "stages": stages, "error": error, "ended_at": self._clock()}
        )
        self._repository.write_run_file(
            record.initiative, record.run_id, "run", ended.model_dump(mode="json"), touch=True
        )
