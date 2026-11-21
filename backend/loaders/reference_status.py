"""The state of the reference load, for the screen (spec 10 section 5.5: Loading shows named steps;
Error names the problem and says where to place the file; Partial says "Could not be fully loaded").

The load runs once at start-up in one background thread so the app answers while the 9.6 MB file is
read. This holder is what the thread writes and the API reads. It holds no data of the initiative:
whether the initiative is there is a fact of the repository, not of this holder.
"""

import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass
from typing import Final, Literal

from loaders.errors import ReferenceFileMissing, ReferenceLoadError
from loaders.reference_loader import ProgressCallback, ReferenceLoader
from repository.errors import LoaderBusy, RepositoryError

logger = logging.getLogger(__name__)

ReferenceState = Literal[
    "idle", "loading", "loaded", "incomplete", "failed", "file_missing", "busy"
]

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
    make_loader: Callable[[ProgressCallback], ReferenceLoader], holder: StatusHolder
) -> None:
    """Load the reference initiative if it is missing and record how it went. Never raises: this is
    the boundary of a background thread, so every outcome becomes a status the screen can show."""

    def progress(step: str, index: int, total: int) -> None:
        holder.set(ReferenceStatus("loading", step, index, total))

    holder.set(ReferenceStatus("loading"))
    try:
        outcome = make_loader(progress).ensure()
    except LoaderBusy as error:
        # Another start holds the lock and is loading; the initiative appears when it finishes.
        holder.set(ReferenceStatus("busy", message=str(error)))
    except ReferenceFileMissing as error:
        holder.set(ReferenceStatus("file_missing", message=error.message))
    except ReferenceLoadError as error:
        holder.set(ReferenceStatus("failed", message=error.message))
    except RepositoryError as error:
        holder.set(ReferenceStatus("failed", message=str(error)))
    except Exception:  # the edge of a thread: log the cause, show a plain message
        logger.exception("The reference load stopped unexpectedly.")
        holder.set(ReferenceStatus("failed", message=UNEXPECTED_MESSAGE))
    else:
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
