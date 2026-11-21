"""The state of the reference load, for the screen (spec 10 section 5.5: Loading shows named steps;
Error names the problem and says where to place the file; Partial says "Could not be fully loaded").

The load runs once at start-up in one background thread so the app answers while the 9.6 MB file is
read. This holder is what the thread writes and the API reads. It holds no data of the initiative:
whether the initiative is there is a fact of the repository, not of this holder.
"""

import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Final, Literal

from loaders.errors import ReferenceFileMissing, ReferenceLoadError
from loaders.reference_loader import LoadOutcome, ProgressCallback, ReferenceLoader
from repository.errors import LoaderBusy, RepositoryError

logger = logging.getLogger(__name__)

ReferenceState = Literal[
    "idle", "loading", "loaded", "incomplete", "failed", "file_missing", "busy"
]

# While another start holds the loader lock, this start waits for it in turns of BUSY_WAIT_SECONDS
# (plus the wait inside ensure) and looks again, so a load that finishes elsewhere is picked up and
# the status never stays "busy" for good. About two minutes in all, then it gives up and says so.
BUSY_ATTEMPTS: Final = 40
BUSY_WAIT_SECONDS: Final = 2.0

BUSY_GAVE_UP_MESSAGE: Final = (
    "Another start of the app has held the reference data load for too long. Nothing was created "
    "by this start. Close any other copy of the app, then restart it."
)

UNEXPECTED_MESSAGE: Final = (
    "The reference data stopped loading for a reason the app did not expect. Nothing was created. "
    "Restart the app; if it happens again, the log names the cause."
)


@dataclass(frozen=True)
class ReferenceStatus:
    state: ReferenceState = "idle"
    step: str | None = None
    steps_done: int = 0
    steps_total: int = 0
    message: str | None = None
    problems: tuple[str, ...] = ()


class StatusHolder:
    """A status that one thread writes and others read. Replacing the whole value is atomic."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._status = ReferenceStatus()

    def get(self) -> ReferenceStatus:
        with self._lock:
            return self._status

    def set(self, status: ReferenceStatus) -> None:
        with self._lock:
            self._status = status


def run_reference_load(
    make_loader: Callable[[ProgressCallback], ReferenceLoader],
    holder: StatusHolder,
    *,
    busy_attempts: int = BUSY_ATTEMPTS,
    busy_wait_seconds: float = BUSY_WAIT_SECONDS,
    sleep: Callable[[float], None] = time.sleep,
) -> None:
    """Load the reference initiative if it is missing and record how it went. Never raises: this is
    the boundary of a background thread, so every outcome becomes a status the screen can show.

    If another start holds the loader lock the status reads "busy" and this start tries again, up to
    `busy_attempts` times, so it ends loaded (the other start made it) or failed, never busy for
    good."""

    def progress(step: str, index: int, total: int) -> None:
        holder.set(ReferenceStatus("loading", step, index, total))

    holder.set(ReferenceStatus("loading"))
    for attempt in range(1, busy_attempts + 1):
        try:
            outcome = make_loader(progress).ensure()
        except LoaderBusy as error:
            # Another start holds the lock and is loading: say so, wait, and look again.
            holder.set(ReferenceStatus("busy", message=str(error)))
            if attempt < busy_attempts:
                sleep(busy_wait_seconds)
            continue
        except Exception as error:  # the edge of a thread: every outcome becomes a status
            _record_failure(holder, error)
        else:
            _record_outcome(holder, outcome)
        return
    holder.set(ReferenceStatus("failed", message=BUSY_GAVE_UP_MESSAGE))


def _record_failure(holder: StatusHolder, error: Exception) -> None:
    if isinstance(error, ReferenceFileMissing):
        holder.set(ReferenceStatus("file_missing", message=error.message))
    elif isinstance(error, ReferenceLoadError):
        holder.set(ReferenceStatus("failed", message=error.message))
    elif isinstance(error, RepositoryError):
        holder.set(ReferenceStatus("failed", message=str(error)))
    else:  # the edge of a thread: log the cause, show a plain message
        logger.error("The reference load stopped unexpectedly.", exc_info=error)
        holder.set(ReferenceStatus("failed", message=UNEXPECTED_MESSAGE))


def _record_outcome(holder: StatusHolder, outcome: LoadOutcome) -> None:
    holder.set(
        ReferenceStatus(
            outcome.state,
            problems=outcome.problems,
            message=None
            if outcome.state == "loaded"
            else "The reference initiative could not be fully loaded. "
            "The differences are listed on its card.",
        )
    )


def start_reference_load(
    make_loader: Callable[[ProgressCallback], ReferenceLoader], holder: StatusHolder
) -> threading.Thread:
    """Start the load in a daemon thread and return it. The status reads "loading" at once."""
    holder.set(ReferenceStatus("loading"))
    thread = threading.Thread(
        target=run_reference_load, args=(make_loader, holder), name="reference-load", daemon=True
    )
    thread.start()
    return thread
