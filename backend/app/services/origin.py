"""Whether an initiative holds content that model calls generated (FND-07, spec 01 S-F3; M9).

The Live badge says this about the whole initiative, in the same slots as the Reference run badge:
the phase bar and the Home card. It is true when at least one run of the initiative in live mode
ended completed or partial, because a live run stores what the model proposed and the verifiers
passed. A reference initiative that also has live runs carries both badges: the badge is at the
initiative level, not per unit (M9 ruling; a unit's own `origin` is stored but no screen shows it).
"""

from repository.errors import RecordNotFound, RecordUnreadable, RepositoryError
from repository.interface import Repository

LIVE_ENDED: frozenset[str] = frozenset({"completed", "partial"})


def has_live_content(repository: Repository, initiative_id: str) -> bool:
    try:
        run_ids = repository.list_runs(initiative_id)
    except RecordNotFound, RecordUnreadable:
        return False
    for run_id in run_ids:
        try:
            data = repository.read_run_file(initiative_id, run_id, "run")
        except RepositoryError:
            continue
        if (
            isinstance(data, dict)
            and data.get("mode") == "live"
            and data.get("status") in LIVE_ENDED
        ):
            return True
    return False
