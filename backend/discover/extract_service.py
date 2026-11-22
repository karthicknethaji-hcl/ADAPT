"""Starting the extraction of roles, rules and RACI (M6b; spec 05 DIS-20 to DIS-30). This is what
the routes call; it adds no route itself.

- `refusal(initiative_id)` is `check_can_extract`: why an extraction must not start now, or None.
- `start(initiative_id)` checks, builds the pipeline from a snapshot of the sources and the
  confirmed baseline, and starts the run on its own thread through the RunService. It raises
  StartRefused (the reason is the text to show), or RunRefused / RunConflict from the RunService
  (live AI switched off, a run already active). A start after a failed or cancelled run IS the
  Retry: the pipeline runs again only the stages that did not finish.
"""

from pathlib import Path

from ai.runs import RunRecord, RunService
from discover.extract_pipeline import (
    build_extract_environment,
    build_extract_pipeline,
    check_can_extract,
)
from discover.guard import DEFAULT_ALLOW_LIST_PATH
from discover.ingest import DiscoverIngest
from discover.locks import initiative_lock
from discover.pipeline import StartRefused
from discover.stores import DiscoverStore
from frame.store import MapStore
from repository.clock import Clock, utc_now
from repository.interface import Repository


class DiscoverExtract:
    def __init__(
        self,
        repository: Repository,
        runs: RunService,
        *,
        switch_on: bool,
        concurrency: int = 4,
        ingest: DiscoverIngest | None = None,
        clock: Clock = utc_now,
        allow_list_path: Path = DEFAULT_ALLOW_LIST_PATH,
    ) -> None:
        self._repository = repository
        self._runs = runs
        self._switch_on = switch_on
        self._concurrency = concurrency
        self._allow_list_path = allow_list_path
        self._ingest = ingest or DiscoverIngest(
            repository, clock=clock, allow_list_path=allow_list_path
        )
        self._store = DiscoverStore(repository, clock=clock)
        self._maps = MapStore(repository)

    def refusal(self, initiative_id: str) -> str | None:
        return check_can_extract(
            repository=self._repository,
            store=self._store,
            ingest=self._ingest,
            runs=self._runs,
            initiative_id=initiative_id,
            switch_on=self._switch_on,
            allow_list_path=self._allow_list_path,
        )

    def start(self, initiative_id: str) -> RunRecord:
        """Start (or Retry) the extraction. Raises StartRefused, RunRefused or RunConflict."""
        with initiative_lock(initiative_id):
            reason = self.refusal(initiative_id)
            if reason is not None:
                raise StartRefused(reason)
            env = build_extract_environment(
                store=self._store,
                ingest=self._ingest,
                maps=self._maps,
                repository=self._repository,
                initiative_id=initiative_id,
                switch_on=self._switch_on,
                concurrency=self._concurrency,
                allow_list_path=self._allow_list_path,
            )
            return self._runs.start(initiative_id, build_extract_pipeline(env))


__all__ = ["DiscoverExtract"]
