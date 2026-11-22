"""Home reads the Discover approval (story H, M8). An approved Process Map baseline is a version
record in Discover's own store; Home must show Discover as done and move the next action on. Test
data is synthetic."""

from pathlib import Path

from app.services.initiatives import InitiativeService
from discover.stores import DiscoverStore, DiscoverVersionRecord, VersionCounts, VersionsFile
from repository.json_store import JsonFileRepository
from tests.backend.helpers import make_unit, sequential_ids, ticking_clock


def _approved() -> VersionsFile:
    zero = VersionCounts(sources=0, pages=0, units=0, steps=0, flows=0, stages=0, lanes=0)
    record = DiscoverVersionRecord(
        version="0.1",
        date="2026-11-22",
        confirmed_by="local",
        confirmed_at="2026-11-22T12:00:00.000Z",
        mode="live",
        map_version="0.1",
        sources_used=[],
        counts=zero,
        frozen=[],
        not_built=[],
        checks_run=[],
    )
    return VersionsFile(versions=[record])


def test_H_home_shows_discover_done_once_the_baseline_is_approved(tmp_path: Path) -> None:
    repository = JsonFileRepository(
        tmp_path / "data", clock=ticking_clock(), new_id=sequential_ids()
    )
    record = repository.create_initiative("Synthetic approved")
    repository.put_unit(record.id, make_unit(id="EU-1", kind="evidence_unit"))
    DiscoverStore(repository).write_versions(record.id, _approved())
    entry = InitiativeService(repository).listing().entries[0]
    assert entry.phases[1] == "done"


def test_H_a_draft_opened_after_approval_keeps_discover_approved_for_home(
    tmp_path: Path,
) -> None:
    """A later draft open means the baseline is not frozen: Discover is current again."""
    repository = JsonFileRepository(
        tmp_path / "data", clock=ticking_clock(), new_id=sequential_ids()
    )
    record = repository.create_initiative("Synthetic reopened")
    repository.put_unit(record.id, make_unit(id="EU-1", kind="evidence_unit"))
    reopened = _approved().model_copy(update={"draft": "0.2"})
    DiscoverStore(repository).write_versions(record.id, reopened)
    entry = InitiativeService(repository).listing().entries[0]
    assert entry.phases[1] == "current"
