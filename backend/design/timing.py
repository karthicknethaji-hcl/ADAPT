"""Per-stage timing and timeout of a Design run (M7 amendment G).

Every stage of a run is measured: when it started, when it ended, how many seconds it took and how
it ended (done, failed, cancelled or skipped). The measure is of the clock, never an estimate, and
is
kept in the design state under the run id, so the screen shows it and the final report can name it.

A stage also has its own timeout. A timeout is a limit on the whole stage, checked before each model
call and each batch: a call that is already on its way cannot be recalled (the gateway has its own
timeouts for that), so a stage can overrun by the length of one call at most. A stage that is over
its limit ends with a plain reason and Retry from that stage (`stage_timeout`, retryable).

Small decisions taken here, each [P]:
- [P] The limits are operational values, not measured: reading the target documents 1,800 s,
  writing the requirement text 1,200 s, classifying 1,800 s, suggesting 300 s. They are constants
  here (`STAGE_TIMEOUT_SECONDS`) and are tested; a change is one line. Raised on 23 Nov 2026: a
  measured run of the reference size spent 551 s of the old 600 s on the requirement text and
  needed about 1,560 s to classify, because its batches ran one after another. Faster runs finish
  well inside these limits; the limit only stops a stuck stage.
- [P] The timing is written when a stage ends, and a stage that raises is still written (failed or
  cancelled), so a crash never leaves a stage without a line.
"""

import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Final, Literal

from ai.runs.models import RunCancelled, RunFailed
from design.models import DesignState, StageKey, StageTiming
from design.store import DesignStore
from repository.clock import Clock

STAGE_TIMEOUT_SECONDS: Final[dict[str, float]] = {
    "reading": 1800.0,
    "drafting": 1200.0,
    "classifying": 1800.0,
    "suggesting": 300.0,
}
STAGES: Final[tuple[StageKey, ...]] = ("reading", "drafting", "classifying")


class StageTimeout(RunFailed):
    """The stage ran past its own limit. Retry from this stage is offered."""

    def __init__(self, stage: str, seconds: float) -> None:
        super().__init__(
            "stage_timeout",
            f"The stage “{stage}” ran for more than {seconds:g} seconds, its limit, so it was "
            "stopped. What it had stored is kept. Retry from this stage runs it again.",
            retryable=True,
        )


@dataclass
class StageClock:
    """The time a stage has been running, and its limit. `check()` raises StageTimeout when over."""

    stage: str
    limit: float
    now: Callable[[], float] = time.monotonic
    started: float = field(default=0.0)

    def __post_init__(self) -> None:
        self.started = self.now()

    @property
    def elapsed(self) -> float:
        return self.now() - self.started

    def check(self) -> None:
        if self.elapsed > self.limit:
            raise StageTimeout(self.stage, self.limit)


@contextmanager
def timed_stage(
    store: DesignStore,
    initiative_id: str,
    run_id: str,
    name: str,
    clock: Clock,
    *,
    limit: float | None = None,
    now: Callable[[], float] = time.monotonic,
) -> Iterator[StageClockHandle]:
    """Measure a stage and write its timing when it ends, however it ends."""
    handle = StageClockHandle(
        StageClock(name, limit or STAGE_TIMEOUT_SECONDS.get(name, 600.0), now)
    )
    started_at = clock()
    try:
        yield handle
    except RunCancelled:
        _write(store, initiative_id, run_id, name, "cancelled", started_at, clock(), handle, None)
        raise
    except RunFailed as error:
        _write(
            store, initiative_id, run_id, name, "failed", started_at, clock(), handle, error.message
        )
        raise
    except BaseException:
        _write(
            store, initiative_id, run_id, name, "failed", started_at, clock(), handle, "unexpected"
        )
        raise
    status: Literal["done", "skipped"] = "skipped" if handle.skipped is not None else "done"
    _write(store, initiative_id, run_id, name, status, started_at, clock(), handle, handle.skipped)


@dataclass
class StageClockHandle:
    clock: StageClock
    skipped: str | None = None

    def check(self) -> None:
        self.clock.check()

    def skip(self, reason: str) -> None:
        """The stage had nothing to do, and says why. It is recorded as skipped, not done."""
        self.skipped = reason


def _write(
    store: DesignStore,
    initiative_id: str,
    run_id: str,
    name: str,
    status: Literal["done", "failed", "cancelled", "skipped"],
    started_at: str,
    ended_at: str,
    handle: StageClockHandle,
    reason: str | None,
) -> None:
    timing = StageTiming(
        stage=name,
        status=status,
        started_at=started_at,
        ended_at=ended_at,
        seconds=round(handle.clock.elapsed, 3),
        reason=(reason or None) and reason[:300],
    )

    def change(state: DesignState) -> DesignState:
        listed = [t for t in state.timings.get(run_id, []) if t.stage != name]
        return state.model_copy(update={"timings": {**state.timings, run_id: [*listed, timing]}})

    store.update_state(initiative_id, change)


__all__ = [
    "STAGES",
    "STAGE_TIMEOUT_SECONDS",
    "StageClock",
    "StageClockHandle",
    "StageTimeout",
    "timed_stage",
]
