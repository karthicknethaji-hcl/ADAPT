"""Admission control (performance work, 23 Nov 2026; spec 02 AIS-03, AIS-12): a pushback from the
API stops NEW requests from every worker until the time the server named, a nearly empty budget
in the rate-limit headers does the same, Cancel is heard while waiting, and a worker does not wait
twice for a pause it has already waited out itself. A fake clock: no test waits for real."""

import threading
import time
from datetime import UTC, datetime, timedelta
from typing import Any

from ai.admission import Admission


class Clock:
    def __init__(self) -> None:
        self.t = 100.0
        self.slept: list[float] = []

    def now(self) -> float:
        return self.t

    def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.t += seconds


def make(clock: Clock, **kwargs: Any) -> Admission:
    return Admission(now=clock.now, sleep=clock.sleep, spread=lambda: 0.0, **kwargs)


def test_P2_with_no_pause_a_request_starts_at_once() -> None:
    clock = Clock()
    assert make(clock).wait() is True
    assert clock.slept == []


def test_P2_a_pause_holds_every_new_request_until_it_ends() -> None:
    clock = Clock()
    gate = make(clock)
    gate.pause(2.0)
    assert gate.wait() is True
    assert round(sum(clock.slept), 2) == 2.0 and clock.t >= 102.0


def test_P2_a_longer_pause_wins_and_a_shorter_one_never_shortens_it() -> None:
    clock = Clock()
    gate = make(clock)
    end = gate.pause(5.0)
    assert gate.pause(1.0) == end
    assert gate.pause(0.0) == end


def test_P2_the_worker_that_waited_out_its_own_pause_does_not_wait_again() -> None:
    clock = Clock()
    gate = make(clock)
    own = gate.pause(3.0)
    clock.sleep(3.0)  # its own retry wait
    clock.slept.clear()
    assert gate.wait(ignore_until=own) is True
    assert clock.slept == []
    gate.pause(10.0)  # another worker was pushed back for longer: that still holds
    assert gate.wait(ignore_until=own) is True
    assert sum(clock.slept) > 0


def test_P2_cancel_is_heard_while_waiting() -> None:
    clock = Clock()
    gate = make(clock)
    gate.pause(60.0)
    calls = {"n": 0}

    def stop() -> bool:
        calls["n"] += 1
        return calls["n"] > 3

    assert gate.wait(stop) is False
    assert sum(clock.slept) < 5  # it did not sit out the whole minute


def test_P2_a_nearly_empty_budget_in_the_headers_pauses_until_its_reset() -> None:
    clock = Clock()
    now = datetime(2026, 11, 23, 12, 0, 0, tzinfo=UTC)
    gate = make(clock, utc_now=lambda: now)
    reset = (now + timedelta(seconds=8)).strftime("%Y-%m-%dT%H:%M:%SZ")
    gate.note_headers(
        {
            "output-tokens-limit": "1000",
            "output-tokens-remaining": "10",
            "output-tokens-reset": reset,
            "requests-limit": "50",
            "requests-remaining": "50",
        }
    )
    assert gate.paused_until == clock.t + 8.0


def test_P2_headers_with_plenty_left_or_nonsense_values_do_not_pause() -> None:
    clock = Clock()
    gate = make(clock)
    gate.note_headers({"output-tokens-limit": "1000", "output-tokens-remaining": "900"})
    gate.note_headers({"output-tokens-limit": "x", "output-tokens-remaining": "1"})
    gate.note_headers({"output-tokens-limit": "1000", "output-tokens-remaining": "1"})  # no reset
    assert gate.paused_until == 0.0


def test_P2_a_header_pause_is_capped() -> None:
    clock = Clock()
    now = datetime(2026, 11, 23, 12, 0, 0, tzinfo=UTC)
    gate = make(clock, utc_now=lambda: now)
    far = (now + timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
    gate.note_headers({"requests-limit": "50", "requests-remaining": "1", "requests-reset": far})
    assert gate.paused_until == clock.t + 60.0


def test_P2_two_threads_share_one_pause() -> None:
    gate = Admission(spread=lambda: 0.0)
    gate.pause(0.3)
    started: list[float] = []
    lock = threading.Lock()

    def worker() -> None:
        gate.wait()
        with lock:
            started.append(time.monotonic())

    begin = time.monotonic()
    threads = [threading.Thread(target=worker) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(started) == 4 and min(started) - begin >= 0.25
