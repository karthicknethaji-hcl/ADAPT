"""Stories D4 and A4 (spec 02 AIS-12, AIS-13; the batch engine of the extraction): batches run
at the same time first; a reply that is cut off is split and never asked again as it was; an API
that pushes back slows the engine toward one call at a time; what cannot be done is given up on,
listed, and does not end the run; and the engine always ends. Pure: a fake context and fake tasks,
no model, no network."""

import threading
import time
from collections.abc import Callable, Sequence

import pytest

from ai.runs import RunCancelled, RunFailed
from discover.batching import MAX_ATTEMPTS, BatchEngine, Task


class FakeContext:
    def __init__(self, cancel_after: int | None = None) -> None:
        self.checks = 0
        self._cancel_after = cancel_after

    def checkpoint(self) -> None:
        self.checks += 1
        if self._cancel_after is not None and self.checks > self._cancel_after:
            raise RunCancelled


class Recorder:
    """What the fake tasks did: which items were committed or given up on, and from which thread."""

    def __init__(self) -> None:
        self.committed: list[int] = []
        self.given_up: list[int] = []
        self.commit_threads: set[int] = set()
        self.running = 0
        self.peak = 0
        self.sizes: list[int] = []
        self._lock = threading.Lock()


def make_task(
    items: Sequence[int],
    rec: Recorder,
    *,
    capacity: int = 10_000,
    floor: int = 1,
    fail: Callable[[Sequence[int], int], RunFailed | None] | None = None,
    delay: float = 0.0,
) -> Task:
    calls = {"n": 0}

    def run() -> object:
        with rec._lock:
            rec.running += 1
            rec.peak = max(rec.peak, rec.running)
            rec.sizes.append(len(items))
            calls["n"] += 1
            attempt = calls["n"]
        try:
            time.sleep(delay)
            if len(items) > capacity:
                raise RunFailed("truncated", "cut off")
            if fail is not None:
                error = fail(items, attempt)
                if error is not None:
                    raise error
            return list(items)
        finally:
            with rec._lock:
                rec.running -= 1

    def commit(result: object) -> None:
        assert isinstance(result, list)
        rec.commit_threads.add(threading.get_ident())
        rec.committed.extend(result)

    def split() -> tuple[Task, Task] | None:
        if len(items) <= floor:
            return None
        middle = len(items) // 2
        return (
            make_task(items[:middle], rec, capacity=capacity, floor=floor, fail=fail, delay=delay),
            make_task(items[middle:], rec, capacity=capacity, floor=floor, fail=fail, delay=delay),
        )

    def give_up(reason: str) -> None:
        assert reason
        rec.commit_threads.add(threading.get_ident())
        rec.given_up.extend(items)

    return Task(f"batch of {len(items)}", len(items), run, commit, split, give_up)


def chunks(total: int, size: int, rec: Recorder, **kwargs: object) -> list[Task]:
    numbers = list(range(total))
    return [
        make_task(numbers[i : i + size], rec, **kwargs)  # type: ignore[arg-type]
        for i in range(0, total, size)
    ]


def engine(concurrency: int = 4, ctx: FakeContext | None = None) -> BatchEngine:
    return BatchEngine(ctx or FakeContext(), concurrency=concurrency, backoff_seconds=0.0)  # type: ignore[arg-type]


def test_D4_batches_run_at_the_same_time_and_only_the_coordinator_commits() -> None:
    rec = Recorder()
    report = engine(4).run(chunks(40, 5, rec, delay=0.05))
    assert sorted(rec.committed) == list(range(40)) and rec.given_up == []
    assert report.calls == 8 and report.committed == 8 and report.splits == 0
    assert rec.peak > 1
    assert rec.commit_threads == {threading.get_ident()}


def test_D4_a_setting_of_one_runs_the_batches_one_at_a_time() -> None:
    rec = Recorder()
    engine(1).run(chunks(20, 5, rec, delay=0.02))
    assert rec.peak == 1 and sorted(rec.committed) == list(range(20))


def test_A4_a_reply_that_is_cut_off_is_split_never_asked_again_as_it_was() -> None:
    rec = Recorder()
    report = engine(2).run(chunks(60, 60, rec, capacity=8))
    assert sorted(rec.committed) == list(range(60)) and rec.given_up == []
    assert report.splits > 0 and max(rec.sizes[1:]) < 60
    assert rec.sizes.count(60) == 1  # the whole batch was asked once


@pytest.mark.parametrize("total", [1, 2, 7, 33, 60])
@pytest.mark.parametrize("capacity", [1, 2, 3, 5, 13, 100])
def test_A4_every_item_is_committed_or_given_up_exactly_once_and_the_engine_ends(
    total: int, capacity: int
) -> None:
    rec = Recorder()
    floor = 2
    report = engine(3).run(chunks(total, 30, rec, capacity=capacity, floor=floor))
    everything = sorted([*rec.committed, *rec.given_up])
    assert everything == list(range(total))
    assert len(set(rec.committed) & set(rec.given_up)) == 0
    if capacity >= floor:
        assert rec.given_up == []  # a batch at the floor always fits
    assert report.calls <= 3 * len(chunks(total, 30, Recorder())) + 10 + total


def test_A4_the_floor_is_given_up_on_and_listed_and_the_rest_still_goes_on() -> None:
    rec = Recorder()

    def poison(items: Sequence[int], _attempt: int) -> RunFailed | None:
        return RunFailed("reply_rejected", "bad") if 13 in items else None

    report = engine(3).run(chunks(30, 10, rec, fail=poison, floor=1))
    assert rec.given_up == [13]
    assert sorted(rec.committed) == [i for i in range(30) if i != 13]
    assert report.gave_up == 1 and report.reasons


def test_A4_an_api_that_pushes_back_slows_the_engine_and_the_batch_is_asked_again() -> None:
    rec = Recorder()
    seen = {"n": 0}

    def pressure(_items: Sequence[int], _attempt: int) -> RunFailed | None:
        seen["n"] += 1
        if seen["n"] <= 3:
            return RunFailed("rate_limited", "429", retryable=True)
        return None

    report = engine(4).run(chunks(20, 5, rec, fail=pressure, delay=0.02))
    assert sorted(rec.committed) == list(range(20)) and rec.given_up == []
    assert report.retries == 3 and report.lowest_concurrency < 4


def test_A4_a_batch_that_keeps_failing_with_pressure_is_given_up_after_a_few_tries() -> None:
    rec = Recorder()

    def always(_items: Sequence[int], _attempt: int) -> RunFailed | None:
        return RunFailed("server", "529", retryable=True)

    report = engine(2).run(chunks(10, 5, rec, fail=always))
    assert sorted(rec.given_up) == list(range(10)) and rec.committed == []
    assert report.retries == 2 * MAX_ATTEMPTS and report.calls == 2 * (MAX_ATTEMPTS + 1)


def test_A4_a_failure_that_is_not_about_the_batch_ends_the_run_and_is_not_swallowed() -> None:
    rec = Recorder()

    def fatal(_items: Sequence[int], _attempt: int) -> RunFailed | None:
        return RunFailed("verifier_missing", "not built")

    with pytest.raises(RunFailed, match="not built"):
        engine(2).run(chunks(10, 5, rec, fail=fatal))


def test_A4_cancel_ends_the_run_at_the_next_look() -> None:
    rec = Recorder()
    with pytest.raises(RunCancelled):
        engine(2, FakeContext(cancel_after=2)).run(chunks(40, 2, rec, delay=0.05))


def test_A4_the_number_of_calls_is_capped_so_a_pathological_run_cannot_run_away() -> None:
    rec = Recorder()

    def never_fits(_items: Sequence[int], _attempt: int) -> RunFailed | None:
        return RunFailed("truncated", "cut off")

    report = engine(2).run(chunks(8, 8, rec, fail=never_fits, floor=1))
    assert report.calls <= 3 * 1 + 10 + 8
    assert sorted(rec.given_up) == list(range(8)) and rec.committed == []


# --- performance work (23 Nov 2026): shared pause, quiet-time recovery, no retry of a defect ---


def test_P1_an_unexpected_failure_is_not_pushback_it_ends_the_run() -> None:
    rec = Recorder()

    def defect(_items: Sequence[int], _attempt: int) -> RunFailed | None:
        return RunFailed("unexpected", "TypeError while calling the API.", retryable=True)

    with pytest.raises(RunFailed, match="TypeError"):
        engine(2).run(chunks(10, 5, rec, fail=defect))


class Timeline:
    """Starts of fake tasks with the time and how many tasks were running when each started."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.running = 0
        self.starts: list[tuple[float, int, int]] = []  # (time, running at start, task number)
        self.failed_at: float | None = None


def timeline_tasks(count: int, line: Timeline, *, delay: float, pressure_once: bool) -> list[Task]:
    tasks: list[Task] = []
    state = {"pushed": False}

    def build(number: int) -> Task:
        def run() -> object:
            with line.lock:
                line.running += 1
                line.starts.append((time.monotonic(), line.running, number))
                first_fail = pressure_once and number == 0 and not state["pushed"]
                if first_fail:
                    state["pushed"] = True
                    line.failed_at = time.monotonic()
            try:
                if first_fail:
                    raise RunFailed("rate_limited", "429", retryable=True)
                time.sleep(delay)
                return number
            finally:
                with line.lock:
                    line.running -= 1

        return Task(f"t{number}", 1, run, lambda _r: None, lambda: None, lambda _reason: None)

    for number in range(count):
        tasks.append(build(number))
    return tasks


def test_P1_a_pushback_pauses_every_new_start_not_only_the_batch_that_failed() -> None:
    line = Timeline()
    tasks = timeline_tasks(12, line, delay=0.03, pressure_once=True)
    BatchEngine(
        FakeContext(),  # type: ignore[arg-type]
        concurrency=4,
        backoff_seconds=0.3,
        jitter=lambda: 0.0,
    ).run(tasks)
    assert line.failed_at is not None
    after = [start for start, _running, _n in line.starts if start > line.failed_at + 0.01]
    assert after, "tasks should have started after the pushback"
    assert min(after) >= line.failed_at + 0.25  # nothing started during the pause


def test_P1_concurrency_climbs_back_only_after_a_quiet_time() -> None:
    def peak_after_pushback(quiet: float) -> int:
        line = Timeline()
        tasks = timeline_tasks(60, line, delay=0.01, pressure_once=True)
        BatchEngine(
            FakeContext(),  # type: ignore[arg-type]
            concurrency=4,
            backoff_seconds=0.0,
            recover_quiet_seconds=quiet,
        ).run(tasks)
        assert line.failed_at is not None
        return max(running for start, running, _n in line.starts if start > line.failed_at + 0.005)

    assert peak_after_pushback(1000.0) <= 2  # halved from 4 and never allowed back
    assert peak_after_pushback(0.0) >= 3  # with no quiet time asked, it climbs back
