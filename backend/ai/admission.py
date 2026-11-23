"""Admission control for model calls (performance work, 23 Nov 2026).

One `Admission` belongs to one gateway, and the app has one gateway, so it covers every stage that
calls the model at the same time: Discover, roles and rules, and the Design fit-gap. Before each
request the gateway asks `wait`; when the API pushes back (a rate limit, an overload) or the
rate-limit headers show the budget is nearly used up, `pause` stops NEW requests from every worker
until the time the server named, with a little random spread so the workers do not all go at once.

It does not cancel a request that is already on its way: nothing can recall one. It only decides
whether a new request may start. Cancel is heard while waiting.
"""

import random
import threading
import time
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from typing import Final

SLICE_SECONDS: Final = 0.25  # a wait is made in slices this long, so Cancel is heard
LOW_SHARE: Final = 0.05  # at or below this share of a budget left, slow down until it resets
MAX_HEADER_PAUSE_SECONDS: Final = 60.0  # never pause longer than this because of a header
SPREAD_SHARE: Final = 0.25  # a worker that had to wait starts up to this share of the pause later
_BUDGETS: Final = ("requests", "input-tokens", "output-tokens")


class Admission:
    def __init__(
        self,
        *,
        now: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
        spread: Callable[[], float] = random.random,
        utc_now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._now = now
        self._sleep = sleep
        self._spread = spread
        self._utc_now = utc_now
        self._lock = threading.Lock()
        self._until = 0.0
        self._longest = 0.0

    @property
    def paused_until(self) -> float:
        with self._lock:
            return self._until

    def pause(self, seconds: float) -> float:
        """Stop new requests for `seconds` from now (or longer, if a pause is already running).
        Returns the moment the pause ends, on this object's clock."""
        if seconds <= 0:
            return self.paused_until
        with self._lock:
            self._until = max(self._until, self._now() + seconds)
            self._longest = max(self._longest, seconds)
            return self._until

    def note_headers(self, rate_limit: Mapping[str, str]) -> None:
        """Slow down when the headers say a budget is nearly used up: pause until its reset."""
        for budget in _BUDGETS:
            limit = _number(rate_limit.get(f"{budget}-limit"))
            remaining = _number(rate_limit.get(f"{budget}-remaining"))
            if limit is None or remaining is None or limit <= 0 or remaining > limit * LOW_SHARE:
                continue
            reset = _moment(rate_limit.get(f"{budget}-reset"))
            if reset is None:
                continue
            seconds = (reset - self._utc_now()).total_seconds()
            self.pause(min(max(seconds, 0.0), MAX_HEADER_PAUSE_SECONDS))

    def wait(
        self, should_stop: Callable[[], bool] | None = None, *, ignore_until: float = 0.0
    ) -> bool:
        """Block until a new request may start. False if `should_stop` said yes while waiting.

        `ignore_until` is a pause end this caller has already waited out itself (its own retry
        wait), so it does not wait for it twice; a longer pause set by another worker still
        holds."""
        waited = False
        while True:
            with self._lock:
                until = self._until
                longest = self._longest
            remaining = until - self._now()
            if until <= ignore_until or remaining <= 0:
                break  # nothing to wait for: a stop that is already set is not asked here
            if should_stop is not None and should_stop():
                return False
            waited = True
            self._sleep(min(remaining, SLICE_SECONDS))
        if waited:
            # Workers that waited for the same pause leave it one after another, not together.
            self._sleep(self._spread() * SPREAD_SHARE * min(longest, 4.0))
        return True


def _number(text: str | None) -> float | None:
    try:
        return float(text) if text is not None else None
    except ValueError:
        return None


def _moment(text: str | None) -> datetime | None:
    if text is None:
        return None
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=UTC)
