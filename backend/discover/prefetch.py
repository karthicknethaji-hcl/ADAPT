"""Model calls that can start early (performance work, 23 Nov 2026).

Stage 4 (linking units to the capability map) and stage 5 (open items) read only the evidence units,
which are final when stage 2a ends. They do not read the stages, lanes or steps that stage 2 goes on
to make. So their model calls are started as soon as the units are final and run beside the stages
and steps calls; stages 4 and 5 then take the replies, and check and store them exactly as before.
What the screen shows for a stage is unchanged: its checks and its storing still happen in it.

Nothing is stored here. A call that failed raises its failure when its stage takes the reply, so the
stage that owns it is the one that fails. Cancel is heard while a stage waits for a reply.
"""

from collections.abc import Callable, Mapping
from concurrent.futures import Future, ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout

from ai.runs import RunContext

POLL_SECONDS = 1.0


class Prefetch:
    def __init__(self, jobs: Mapping[str, Callable[[], object]]) -> None:
        self._pool = ThreadPoolExecutor(max_workers=max(1, len(jobs)), thread_name_prefix="early")
        self._futures: dict[str, Future[object]] = {
            name: self._pool.submit(job) for name, job in jobs.items()
        }

    def has(self, name: str) -> bool:
        return name in self._futures

    def take(self, ctx: RunContext, name: str) -> object | None:
        """The reply of an early call, waiting for it if it is still on its way. None when no call
        was started for `name`. Raises what the call raised."""
        future = self._futures.pop(name, None)
        if future is None:
            return None
        while True:
            ctx.checkpoint()
            try:
                return future.result(timeout=POLL_SECONDS)
            except FutureTimeout:
                continue

    def close(self) -> None:
        """Stop waiting for calls that were not taken. A call already on its way cannot be
        recalled; it finishes and its reply is dropped."""
        self._pool.shutdown(wait=False, cancel_futures=True)
        self._futures.clear()


__all__ = ["Prefetch"]
