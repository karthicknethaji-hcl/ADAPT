"""One lock per initiative, shared by everything that writes Discover data (M5 review, finding 3).

Before this, the Discover service, the analysis starter, the Refine service, the ingest, the stores
and the run's own thread each held a lock of their own, so two of them could read the same file,
change it and write it, and one write was lost; and an approval could freeze the baseline while a
run was about to write into it. Every one of them now takes `initiative_lock(initiative_id)`.

Rules worth knowing (each is tested):
- The lock is re-entrant: a service that holds it may call a store that takes it again.
- It is held only while data is read, checked and written, never while a model is being asked, so
  an analysis does not stop a person from reading or editing for the length of a call.
- The registry is process-wide and keyed by the initiative id alone. Two repositories that happen
  to hold the same id share a lock, which only makes them wait for each other.

Small decisions taken here, each [P] (a proposal, not agreed):
- [P] The registry only grows (one small lock per initiative id ever seen). A single-user local app
  has a handful of initiatives; nothing is evicted, so a lock can never be replaced while held.
"""

import threading
from typing import Final

_REGISTRY_LOCK: Final = threading.Lock()
_LOCKS: Final[dict[str, threading.RLock]] = {}


def initiative_lock(initiative_id: str) -> threading.RLock:
    """The one re-entrant lock of this initiative."""
    with _REGISTRY_LOCK:
        lock = _LOCKS.get(initiative_id)
        if lock is None:
            lock = _LOCKS[initiative_id] = threading.RLock()
        return lock


__all__ = ["initiative_lock"]
