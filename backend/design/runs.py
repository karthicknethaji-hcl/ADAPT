"""Starting the two Design runs and saying why one cannot start (M7b; spec 06 DSV-03, DSV-09).

`DesignRuns` is what `DesignService` calls to start the fit-gap (P-10) and the suggestions (P-09)
and
to read the stored suggestions. A start checks the same switches the RunService does, so the screen
can say why before it asks (`model_refusal`), and records the run id and the stages to redo in the
design state so a Retry runs only what did not finish.
"""

from typing import Final

from ai.runs import RunRecord, RunService
from design import confirm
from design.fitgap_run import build_env, build_fitgap_pipeline
from design.models import DesignState, StageKey
from design.schemas import SuggestionsOut
from design.store import DesignStore
from design.suggest_run import build_suggest_pipeline, read_suggestions
from design.timing import STAGES
from discover import approve
from discover.edit_errors import EditConflict
from discover.stores import DiscoverStore
from repository.clock import Clock, utc_now
from repository.interface import Repository

SWITCH_OFF: Final = (
    "Live AI is switched off. Set LIVE_AI_ENABLED=true in the environment file to allow model "
    "calls. Nothing was started."
)
SWITCH_OFF_REFERENCE: Final = (
    "Live AI on the reference data is switched off. Set LIVE_AI_ON_REFERENCE_DATA=true in the "
    "environment file to allow it. Nothing was started."
)


class DesignRuns:
    def __init__(
        self,
        repository: Repository,
        runs: RunService,
        *,
        live_ai_enabled: bool,
        live_ai_on_reference_data: bool,
        clock: Clock = utc_now,
        concurrency: int = 1,
    ) -> None:
        self._repository = repository
        self._concurrency = max(1, concurrency)
        self._runs = runs
        self._live = live_ai_enabled
        self._live_on_reference = live_ai_on_reference_data
        self._clock = clock
        self._store = DesignStore(repository)

    def model_refusal(self, initiative_id: str) -> str | None:
        """Why a run that calls the model cannot start, or None."""
        if not self._live:
            return SWITCH_OFF
        if self._repository.get_initiative(initiative_id).reference and not self._live_on_reference:
            return SWITCH_OFF_REFERENCE
        return None

    def suggestions(self, initiative_id: str) -> SuggestionsOut | None:
        return read_suggestions(self._repository, initiative_id)

    def _discover_version(self, initiative_id: str) -> str | None:
        versions = DiscoverStore(self._repository).read_versions(initiative_id)
        return versions.draft or approve.latest_approved(versions)

    def _remember_run(self, initiative_id: str, run_id: str, completed: list[StageKey]) -> None:
        def change(state: DesignState) -> DesignState:
            ids = state.run_ids if run_id in state.run_ids else [*state.run_ids, run_id]
            return state.model_copy(update={"run_ids": ids, "completed": completed})

        self._store.update_state(initiative_id, change)

    def start_fitgap(self, initiative_id: str, from_stage: str | None) -> RunRecord:
        """Start (or Retry) the fit-gap. A start after a run that did not finish carries on from the
        stages that are not done; a start after one that did is a fresh run of the text and the
        classification; `from_stage` runs again from that stage."""
        versions = self._store.read_versions(initiative_id)
        if confirm.is_frozen(versions):
            raise EditConflict(confirm.frozen_sentence(versions))
        state = self._store.read_state(initiative_id)
        completed: list[StageKey] = list(state.completed)
        redo: set[str] = set(state.redo)
        if from_stage is not None and from_stage in STAGES:
            position = STAGES.index(from_stage)
            completed = [key for key in completed if STAGES.index(key) < position]
            redo = set(STAGES[position:])
        elif all(key in completed for key in STAGES):
            completed = []
            redo = {"classifying"}
        env = build_env(
            self._repository,
            initiative_id,
            self._clock,
            redo=frozenset(redo),
            discover_version=self._discover_version(initiative_id),
            concurrency=self._concurrency,
        )
        wanted = [key for key in STAGES if key in redo]
        self._store.update_state(
            initiative_id,
            lambda s: s.model_copy(update={"completed": completed, "redo": wanted}),
        )
        record = self._runs.start(initiative_id, build_fitgap_pipeline(env))
        self._remember_run(initiative_id, record.run_id, completed)
        return record

    def start_recheck(self, initiative_id: str, req_id: str, hint: str) -> RunRecord:
        """Classify one requirement again (M7c, request_recheck): a one-line run of the same stages,
        the reading and the text skipped, the generation record left as it was."""
        versions = self._store.read_versions(initiative_id)
        if confirm.is_frozen(versions):
            raise EditConflict(confirm.frozen_sentence(versions))
        env = build_env(
            self._repository,
            initiative_id,
            self._clock,
            redo=frozenset({"classifying"}),
            discover_version=self._discover_version(initiative_id),
            only=frozenset({req_id}),
            hint=hint,
        )
        record = self._runs.start(initiative_id, build_fitgap_pipeline(env))
        self._remember_run(
            initiative_id, record.run_id, list(self._store.read_state(initiative_id).completed)
        )
        return record

    def start_suggest(self, initiative_id: str) -> RunRecord:
        versions = self._store.read_versions(initiative_id)
        if confirm.is_frozen(versions):
            raise EditConflict(confirm.frozen_sentence(versions))
        record = self._runs.start(
            initiative_id,
            build_suggest_pipeline(self._repository, self._store, self._clock, initiative_id),
        )
        self._remember_run(
            initiative_id, record.run_id, list(self._store.read_state(initiative_id).completed)
        )
        return record


__all__ = ["DesignRuns", "SWITCH_OFF", "SWITCH_OFF_REFERENCE"]
