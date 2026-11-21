"""The staging area under <data>/staging (M2 change request, gap 9; spec 10 REF-01 and REF-06).

A load of the reference data is built in a staging folder and renamed into initiatives/ in one step,
so a crash, a kill or a failed check leaves no half-made initiative that Home could list. A folder
being deleted is moved here first for the same reason (JsonFileRepository.delete_initiative).

Three rules:
- One loader at a time. `exclusive()` takes an in-process lock and an operating-system file lock on
  staging/.loader.lock. The file lock is released when the process ends, however it ends, so there
  is no stale lock to clear (Windows frees a killed process's lock a moment later, so a caller may
  ask to wait for it). A second start (a reload, a second launch) gets LoaderBusy and does nothing.
  The lock is deliberately not a process id check: on Windows `os.kill(pid, 0)` terminates the
  process.
- Orphans go. A staging folder left by a crash is removed by `clear_orphans()`, which is called at
  startup while the lock is held, so it can never remove a load that is still running.
- Installing refuses to overwrite. If the target initiative exists the rename is refused and the
  existing initiative is untouched.
"""

import contextlib
import logging
import os
import secrets
import sys
import threading
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Final

from repository.atomic import remove_tree_with_retries, rename_with_retries
from repository.errors import LoaderBusy, WriteFailed
from repository.paths import DataLayout

logger = logging.getLogger(__name__)

LOCK_NAME: Final = ".loader.lock"
LOCK_RETRY_SECONDS: Final = 0.1
# One in-process lock per lock file, so two StagingArea objects on one folder exclude each other.
_IN_PROCESS: Final[dict[str, threading.Lock]] = {}
_IN_PROCESS_GUARD: Final = threading.Lock()


def _in_process_lock(path: Path) -> threading.Lock:
    key = os.path.normcase(str(path))
    with _IN_PROCESS_GUARD:
        return _IN_PROCESS.setdefault(key, threading.Lock())


def _try_lock(descriptor: int) -> bool:
    """Take an exclusive, non-blocking lock on the first byte. False if another process holds it."""
    os.lseek(descriptor, 0, os.SEEK_SET)
    if sys.platform == "win32":
        import msvcrt

        try:
            msvcrt.locking(descriptor, msvcrt.LK_NBLCK, 1)
        except OSError:
            return False
        return True
    import fcntl

    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return False
    return True


def _unlock(descriptor: int) -> None:
    os.lseek(descriptor, 0, os.SEEK_SET)
    if sys.platform == "win32":
        import msvcrt

        msvcrt.locking(descriptor, msvcrt.LK_UNLCK, 1)
    else:
        import fcntl

        fcntl.flock(descriptor, fcntl.LOCK_UN)


class StagingArea:
    def __init__(
        self, data_dir: Path, *, token: Callable[[], str] = lambda: secrets.token_hex(4)
    ) -> None:
        self._layout = DataLayout(data_dir)
        self._token = token

    @contextlib.contextmanager
    def exclusive(self, *, wait_seconds: float = 0.0) -> Iterator[None]:
        """Hold the loader lock. Raises LoaderBusy, doing nothing, if another loader holds it.

        `wait_seconds` is how long to keep trying for the FILE lock. Windows releases the lock of a
        process that was killed a short time after it ends, so a start right after a crash waits a
        moment before it decides another start is loading. A loader in this same process is never
        waited for: that is a real second load."""
        root = self._layout.staging_root()
        root.mkdir(parents=True, exist_ok=True)
        lock_path = root / LOCK_NAME
        in_process = _in_process_lock(lock_path)
        if not in_process.acquire(blocking=False):
            raise LoaderBusy
        try:
            flags = os.O_RDWR | os.O_CREAT | getattr(os, "O_BINARY", 0)
            descriptor = os.open(lock_path, flags, 0o600)
            try:
                try:
                    if os.fstat(descriptor).st_size == 0:
                        os.write(descriptor, b"L")  # a region to lock; the content means nothing
                except OSError:
                    # Two starts made the file at the same instant and the other already holds the
                    # lock on its only byte, so this write is refused (busy, not a failure).
                    raise LoaderBusy from None
                deadline = time.monotonic() + wait_seconds
                while not _try_lock(descriptor):
                    if time.monotonic() >= deadline:
                        raise LoaderBusy
                    time.sleep(LOCK_RETRY_SECONDS)
                try:
                    yield
                finally:
                    _unlock(descriptor)
            finally:
                os.close(descriptor)
        finally:
            in_process.release()

    def clear_orphans(self) -> list[str]:
        """Remove every staging folder and return their names. Call it only while holding
        `exclusive()`: then no load is running, so whatever is here is left over from a crash or
        from a deletion that could not finish. A folder that cannot be removed is logged and stays;
        it is tried again at the next start."""
        root = self._layout.staging_root()
        removed: list[str] = []
        if not root.is_dir():
            return removed
        for entry in sorted(root.iterdir(), key=lambda item: item.name):
            if entry.name == LOCK_NAME or not entry.is_dir():
                continue
            if remove_tree_with_retries(entry):
                removed.append(self._layout.display(entry))
            else:
                logger.warning(
                    "Staging folder %s could not be removed; it is tried again at the next start.",
                    self._layout.display(entry),
                )
        return removed

    def new_area(self) -> Path:
        """A new empty staging folder, to use as the data root of a JsonFileRepository."""
        root = self._layout.staging_root()
        root.mkdir(parents=True, exist_ok=True)
        for _ in range(20):
            area = root / f"load-{self._token()}"
            try:
                area.mkdir()
            except FileExistsError:
                continue
            return area
        raise WriteFailed(
            self._layout.display(root),
            "no unused staging folder name was found after several tries",
            retryable=True,
            kept="No initiative was created.",
        )

    def install(self, area: Path, initiative_id: str) -> None:
        """Rename the initiative built in `area` into initiatives/ in one step. Refuses to
        overwrite. Raises WriteFailed, and then no initiative was created."""
        source = DataLayout(area).initiative_dir(initiative_id)
        target = self._layout.initiative_dir(initiative_id)
        display = self._layout.display(target)
        if not source.is_dir():
            raise WriteFailed(
                display, "nothing was built to install", retryable=False, kept="Nothing changed."
            )
        if target.exists():
            raise WriteFailed(
                display,
                "an initiative with this id already exists",
                retryable=False,
                kept="The existing initiative was not touched.",
            )
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            rename_with_retries(source, target)
        except PermissionError:
            raise WriteFailed(
                display,
                "another program is holding a file in it open",
                retryable=True,
                kept="No initiative was created.",
            ) from None
        except OSError as error:
            raise WriteFailed(
                display,
                error.strerror or type(error).__name__,
                retryable=False,
                kept="No initiative was created.",
            ) from None
        remove_tree_with_retries(area)  # what is left is empty folders

    def discard(self, area: Path) -> None:
        """Remove a staging folder after a failed load. Best effort: clear_orphans finishes it."""
        remove_tree_with_retries(area)
