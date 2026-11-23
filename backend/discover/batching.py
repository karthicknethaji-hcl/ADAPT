"""The batch engine of the extraction (M6b; AIS-12, AIS-13; the plan Nethaji approved on 22 Nov
2026 after the first live extraction was cut off at 32,000 tokens on 841 units).

Why it exists. How much a model writes for a batch of units cannot be known beforehand: the same 60
units took 17,800 output tokens once and more than 32,000 the next time. Any fixed batch size is a
guess, and a call that is cut off fails the same way when it is asked again. So the engine does not
guess; it reacts:

- **Concurrent first.** Up to `concurrency` calls run at once (the work is independent).
- **A reply cut off is split.** The batch is halved and each half is asked on its own, down to a
  floor; a batch small enough always fits. A reply that fails its own checks three times is treated
  the same way, because a smaller batch is easier to get right.
- **The API pushing back slows the engine down, toward one call at a time.** On a rate limit, an
  overload, a timeout or a lost connection the concurrency is halved, ALL new starts pause (not only
  the batch that failed), and the batch is asked again after its wait, up to `MAX_ATTEMPTS`. The
  waits get a little random jitter so workers do not retry in a burst. The concurrency climbs back
  by one only after a run of successes AND a quiet time since the last pushback (23 Nov 2026: four
  successes alone is too little evidence of spare capacity when replies are long). An `unexpected`
  failure is NOT pushback: it may be a code defect, so it ends the run instead of being retried.
- **A batch that cannot be done is given up on, not fatal.** It is handed to `give_up` with a
  reason, the rest of the work goes on, and the caller lists what was not processed and offers
  Retry for those units only.
- **It always ends.** Every task is committed, split into smaller tasks, retried a bounded number of
  times, or given up on, and the total number of calls is capped.

Only the coordinator thread (the caller of `run`) commits results, gives up on tasks and numbers
anything, so what is stored is written one batch at a time. Workers only call the model and check
the reply. Cancel is looked at every second. A failure that is not about the batch (a missing
setting, a prompt that cannot be built, a verifier that is not built) is not swallowed: it ends the
run.

Small decisions taken here, each [P] (a proposal, not agreed):
- [P] The call cap is three times the number of tasks the engine starts with, plus ten, plus one
  per item: halving a batch down to single items takes fewer calls than that, so the cap only ever
  stops a loop.
- [P] A batch is retried at most 3 times after the API pushed back, waiting 2, 4 and 8 seconds.
- [P] The concurrency climbs by one after 4 successes in a row, never above the setting.
"""

import random
import time
from collections import deque
from collections.abc import Callable, Sequence
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from dataclasses import dataclass, field
from typing import Final

from ai.runs import RunContext, RunFailed

#: A reply that was cut off, refused, or that failed its own checks: a smaller batch may work.
SPLIT_KINDS: Final = frozenset({"truncated", "reply_rejected", "refusal"})
#: The API could not take the calls now: slow down and ask again.
PRESSURE_KINDS: Final = frozenset({"rate_limited", "server", "connection", "timeout"})
MAX_ATTEMPTS: Final = 3
RECOVER_AFTER: Final = 4
RECOVER_QUIET_SECONDS: Final = 20.0
JITTER_SHARE: Final = 0.25
BACKOFF_SECONDS: Final = 2.0
BACKOFF_CAP_SECONDS: Final = 30.0
CALL_CAP_FACTOR: Final = 3
CALL_CAP_EXTRA: Final = 10
POLL_SECONDS: Final = 1.0


@dataclass(frozen=True)
class Task:
    """One unit of work: a batch of items and what to do with it."""

    label: str
    size: int
    #: Calls the model and checks the reply; runs on a worker thread. Raises RunFailed.
    run: Callable[[], object]
    #: Keeps what `run` returned; runs on the coordinator thread only.
    commit: Callable[[object], None]
    #: Two smaller tasks that together do this one, or None when this is the smallest.
    split: Callable[[], tuple[Task, Task] | None]
    #: Called, on the coordinator thread, when the task cannot be done, with the reason in words.
    give_up: Callable[[str], None]


@dataclass
class EngineReport:
    calls: int = 0
    committed: int = 0
    splits: int = 0
    retries: int = 0
    gave_up: int = 0
    lowest_concurrency: int = 0
    reasons: list[str] = field(default_factory=list)


@dataclass
class _Entry:
    task: Task
    attempts: int = 0
    not_before: float = 0.0


class BatchEngine:
    def __init__(
        self,
        ctx: RunContext,
        *,
        concurrency: int,
        now: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
        backoff_seconds: float | None = None,
        recover_quiet_seconds: float = RECOVER_QUIET_SECONDS,
        jitter: Callable[[], float] = random.random,
    ) -> None:
        self._ctx = ctx
        self._max = max(1, concurrency)
        self._now = now
        self._sleep = sleep
        self._backoff = BACKOFF_SECONDS if backoff_seconds is None else backoff_seconds
        self._quiet = recover_quiet_seconds
        self._jitter = jitter
        #: No task starts before this moment: set when the API pushes back, for every worker.
        self._pause_until = 0.0
        self._last_pressure = float("-inf")

    def run(self, tasks: Sequence[Task]) -> EngineReport:
        report = EngineReport(lowest_concurrency=self._max)
        pending: deque[_Entry] = deque(_Entry(task) for task in tasks)
        # Every item may cost one extra call at worst (halving down to one item), so the cap is a
        # bound that always lets splitting finish, not a budget: it stops a loop, nothing else.
        cap = CALL_CAP_FACTOR * len(tasks) + CALL_CAP_EXTRA + sum(task.size for task in tasks)
        limit = self._max
        streak = 0
        running: dict[Future[object], _Entry] = {}
        pool = ThreadPoolExecutor(max_workers=self._max)
        try:
            while pending or running:
                self._ctx.checkpoint()
                if report.calls >= cap and not running:
                    for entry in pending:
                        self._give_up(entry, "the limit on calls for this run was reached", report)
                    pending.clear()
                    break
                moment = self._now()
                while (
                    pending
                    and len(running) < limit
                    and report.calls < cap
                    and pending[0].not_before <= moment
                    and self._pause_until <= moment
                ):
                    entry = pending.popleft()
                    report.calls += 1
                    running[pool.submit(entry.task.run)] = entry
                if not running:
                    if pending:  # everything left is waiting out a pause
                        until = max(min(e.not_before for e in pending), self._pause_until)
                        self._sleep(max(0.0, until - moment))
                    continue
                done, _ = wait(running, timeout=POLL_SECONDS, return_when=FIRST_COMPLETED)
                for future in done:
                    entry = running.pop(future)
                    error = future.exception()
                    if error is None:
                        entry.task.commit(future.result())
                        report.committed += 1
                        streak += 1
                        quiet = self._now() - self._last_pressure >= self._quiet
                        if streak >= RECOVER_AFTER and limit < self._max and quiet:
                            limit += 1
                            streak = 0
                        continue
                    streak = 0
                    if not isinstance(error, RunFailed):
                        raise error  # cancelled, or a fault in the code: not the batch's doing
                    if error.kind in SPLIT_KINDS:
                        self._split(entry, error, pending, report)
                    elif error.retryable and error.kind in PRESSURE_KINDS:
                        limit = max(1, limit // 2)
                        report.lowest_concurrency = min(report.lowest_concurrency, limit)
                        self._retry(entry, error, pending, report)
                    else:
                        raise error
        finally:
            pool.shutdown(wait=False, cancel_futures=True)
        return report

    def _split(
        self, entry: _Entry, error: RunFailed, pending: deque[_Entry], report: EngineReport
    ) -> None:
        halves = entry.task.split()
        if halves is None:
            self._give_up(entry, f"{entry.task.label}: {error.kind}", report)
            return
        report.splits += 1
        pending.appendleft(_Entry(halves[1]))
        pending.appendleft(_Entry(halves[0]))

    def _retry(
        self, entry: _Entry, error: RunFailed, pending: deque[_Entry], report: EngineReport
    ) -> None:
        if entry.attempts >= MAX_ATTEMPTS:
            self._give_up(entry, f"{entry.task.label}: {error.kind}", report)
            return
        report.retries += 1
        wait_for = min(BACKOFF_CAP_SECONDS, self._backoff * 2**entry.attempts)
        wait_for *= 1.0 + JITTER_SHARE * self._jitter()
        moment = self._now()
        self._last_pressure = moment
        # One pause for every worker: tasks that were not yet started wait too, so they do not all
        # hit the API again at once.
        self._pause_until = max(self._pause_until, moment + wait_for)
        pending.append(_Entry(entry.task, entry.attempts + 1, moment + wait_for))

    @staticmethod
    def _give_up(entry: _Entry, reason: str, report: EngineReport) -> None:
        report.gave_up += 1
        report.reasons.append(reason)
        entry.task.give_up(reason)


__all__ = [
    "MAX_ATTEMPTS",
    "PRESSURE_KINDS",
    "SPLIT_KINDS",
    "BatchEngine",
    "EngineReport",
    "Task",
]
