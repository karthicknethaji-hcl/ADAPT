"""Starting the analysis of an initiative (spec 05 DIS-06, DIS-08; M5 plan R1, R9). This is what the
HTTP routes of the next slice call; it adds no route itself.

- `refusal(initiative_id)` is `check_can_start`: why an analysis must not start now, or None.
- `start(initiative_id)` checks, builds the pipeline from a snapshot of the sources and the
  confirmed baseline, and starts the run on its own thread through the RunService. It raises
  StartRefused (the reason is the text to show), or RunRefused / RunConflict from the RunService
  (live AI switched off, a run already active). A start after a failed or cancelled run IS the
  Retry: the pipeline runs again only the calls that failed or were cancelled, and keeps every id.
- `acknowledge_unread(initiative_id)` records that the person acknowledged the pages that cannot be
  read (DIS-06): who ("local"), when, and which pages.
- `not_read_pages(initiative_id)` gives the two maps the derived Not Read items need.
"""

from dataclasses import replace
from pathlib import Path

from ai.runs import RunRecord, RunService
from discover.guard import DEFAULT_ALLOW_LIST_PATH
from discover.ingest import DiscoverIngest
from discover.locks import initiative_lock
from discover.pipeline import (
    StartRefused,
    build_environment,
    build_pipeline,
    check_can_start,
    unreadable_pages,
)
from discover.stores import DiscoverStore, NotReadPages
from frame.store import MapStore
from repository.clock import Clock, utc_now
from repository.interface import Repository


class DiscoverAnalysis:
    def __init__(
        self,
        repository: Repository,
        runs: RunService,
        *,
        live_ai_on_non_synthetic_data: bool,
        ingest: DiscoverIngest | None = None,
        clock: Clock = utc_now,
        allow_list_path: Path = DEFAULT_ALLOW_LIST_PATH,
        concurrency: int = 1,
    ) -> None:
        self._repository = repository
        self._runs = runs
        self._concurrency = max(1, concurrency)
        self._switch_on = live_ai_on_non_synthetic_data
        self._allow_list_path = allow_list_path
        self._ingest = ingest or DiscoverIngest(
            repository, clock=clock, allow_list_path=allow_list_path
        )
        self._store = DiscoverStore(repository, clock=clock)
        self._maps = MapStore(repository)

    def refusal(self, initiative_id: str) -> str | None:
        return check_can_start(
            repository=self._repository,
            store=self._store,
            ingest=self._ingest,
            maps=self._maps,
            runs=self._runs,
            initiative_id=initiative_id,
            switch_on=self._switch_on,
            allow_list_path=self._allow_list_path,
        )

    def start(self, initiative_id: str) -> RunRecord:
        """Start (or Retry) the analysis. Raises StartRefused, RunRefused or RunConflict."""
        with initiative_lock(initiative_id):
            reason = self.refusal(initiative_id)
            if reason is not None:
                raise StartRefused(reason)
            env = replace(
                build_environment(
                    store=self._store,
                    ingest=self._ingest,
                    maps=self._maps,
                    repository=self._repository,
                    initiative_id=initiative_id,
                    switch_on=self._switch_on,
                    allow_list_path=self._allow_list_path,
                ),
                concurrency=self._concurrency,
            )
            return self._runs.start(initiative_id, build_pipeline(env))

    def unread_pages(self, initiative_id: str) -> dict[str, list[int]]:
        """The pages that cannot be read now, by source."""
        return unreadable_pages(self._ingest, initiative_id)

    def acknowledge_unread(self, initiative_id: str) -> dict[str, list[int]]:
        """Record the acknowledgement of the pages that cannot be read, and return them."""
        pages = self.unread_pages(initiative_id)
        self._store.acknowledge_unread(initiative_id, pages)
        return pages

    def not_read_pages(self, initiative_id: str) -> NotReadPages:
        sources = self._ingest.list_sources(initiative_id)
        inventory = {s.id: tuple(self._ingest.list_pages(initiative_id, s.id)) for s in sources}
        return self._store.not_read_pages(initiative_id, inventory)


__all__ = ["DiscoverAnalysis"]
