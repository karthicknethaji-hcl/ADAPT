"""Run storage in the repository (spec 02 section 4.4, AIS-11, AIS-21; M3 plan, delta 6).

Stories: S-F6 (FND-14, FND-15) and A3 (AIS-11). Test data is synthetic."""

import json
import threading
from pathlib import Path

import pytest
from pydantic import JsonValue

from repository.errors import InvalidRecord, RecordNotFound, UnsafeIdentifier
from repository.json_store import JsonFileRepository
from repository.models import InitiativeRecord
from repository.paths import RUN_FILE_NAMES
from tests.backend.helpers import make_unit, sequential_ids, ticking_clock


@pytest.fixture
def data_dir(tmp_path: Path) -> Path:
    return tmp_path / "data"


@pytest.fixture
def repository(data_dir: Path) -> JsonFileRepository:
    return JsonFileRepository(data_dir, clock=ticking_clock(), new_id=sequential_ids())


@pytest.fixture
def initiative(repository: JsonFileRepository) -> InitiativeRecord:
    return repository.create_initiative("Synthetic initiative")


def test_S_F6_run_ids_are_numbered_from_one_in_order_per_initiative(
    repository: JsonFileRepository, initiative: InitiativeRecord
) -> None:
    other = repository.create_initiative("Another")
    assert repository.list_runs(initiative.id) == []
    assert repository.create_run(initiative.id) == "run-0001"
    assert repository.create_run(initiative.id) == "run-0002"
    assert repository.create_run(other.id) == "run-0001"
    assert repository.list_runs(initiative.id) == ["run-0001", "run-0002"]


def test_S_F6_run_ids_sort_by_number_beyond_four_digits(
    repository: JsonFileRepository, initiative: InitiativeRecord, data_dir: Path
) -> None:
    runs = data_dir / "initiatives" / initiative.id / "runs"
    for name in ("run-0009", "run-10000", "run-0010", "notes", "run-1", "run-abcd"):
        (runs / name).mkdir(parents=True)
    assert repository.list_runs(initiative.id) == ["run-0009", "run-0010", "run-10000"]
    assert repository.create_run(initiative.id) == "run-10001"


def test_S_F6_two_runs_started_at_once_never_share_an_id(
    repository: JsonFileRepository, initiative: InitiativeRecord
) -> None:
    ids: list[str] = []
    guard = threading.Lock()

    def start() -> None:
        run_id = repository.create_run(initiative.id)
        with guard:
            ids.append(run_id)

    threads = [threading.Thread(target=start) for _ in range(12)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(ids) == [f"run-{n:04d}" for n in range(1, 13)]


def test_S_F6_a_run_file_is_written_atomically_and_read_back_whole(
    repository: JsonFileRepository, initiative: InitiativeRecord, data_dir: Path
) -> None:
    run_id = repository.create_run(initiative.id)
    data: JsonValue = {"run_id": run_id, "stages": [{"name": "Read", "status": "done"}]}
    repository.write_run_file(initiative.id, run_id, "run", data)
    assert repository.read_run_file(initiative.id, run_id, "run") == data
    path = data_dir / "initiatives" / initiative.id / "runs" / run_id / "run.json"
    assert json.loads(path.read_text(encoding="utf-8")) == data
    assert not list(path.parent.glob("*.tmp"))


def test_S_F6_only_the_four_run_files_exist_and_a_bad_id_or_name_is_refused(
    repository: JsonFileRepository, initiative: InitiativeRecord
) -> None:
    run_id = repository.create_run(initiative.id)
    assert RUN_FILE_NAMES == ("run", "request", "response", "result")
    for name in ("../run", "run.json", "notes", "units/a"):
        with pytest.raises(UnsafeIdentifier):
            repository.write_run_file(initiative.id, run_id, name, {})
    for bad in ("run-1", "../run-0001", "run-0001/..", "RUN-0001", ""):
        with pytest.raises(UnsafeIdentifier):
            repository.read_run_file(initiative.id, bad, "run")
    with pytest.raises(UnsafeIdentifier):
        repository.list_runs("../outside")


def test_S_F6_a_missing_run_file_or_run_is_not_found_and_a_write_never_makes_the_run(
    repository: JsonFileRepository, initiative: InitiativeRecord, data_dir: Path
) -> None:
    run_id = repository.create_run(initiative.id)
    with pytest.raises(RecordNotFound):
        repository.read_run_file(initiative.id, run_id, "result")
    with pytest.raises(RecordNotFound):
        repository.write_run_file(initiative.id, "run-0099", "run", {})
    assert not (data_dir / "initiatives" / initiative.id / "runs" / "run-0099").exists()


def test_A3_a_progress_write_does_not_touch_the_initiative_and_the_final_one_does(
    repository: JsonFileRepository, initiative: InitiativeRecord
) -> None:
    run_id = repository.create_run(initiative.id)
    before = repository.get_initiative(initiative.id).updated_at
    repository.write_run_file(initiative.id, run_id, "run", {"status": "running"})
    repository.write_run_file(initiative.id, run_id, "run", {"status": "running", "n": 2})
    assert repository.get_initiative(initiative.id).updated_at == before
    repository.write_run_file(initiative.id, run_id, "run", {"status": "completed"}, touch=True)
    assert repository.get_initiative(initiative.id).updated_at > before


def test_A3_every_run_write_moves_the_change_marker_so_the_home_index_stays_honest(
    repository: JsonFileRepository, initiative: InitiativeRecord
) -> None:
    run_id = repository.create_run(initiative.id)
    first = repository.change_marker(initiative.id)
    repository.write_run_file(initiative.id, run_id, "run", {"status": "running"})
    second = repository.change_marker(initiative.id)
    repository.write_run_file(initiative.id, run_id, "run", {"status": "running", "n": 2})
    assert len({first, second, repository.change_marker(initiative.id)}) == 3


def test_S_F6_a_run_write_after_the_initiative_was_deleted_finds_it_gone_and_makes_nothing(
    repository: JsonFileRepository, initiative: InitiativeRecord, data_dir: Path
) -> None:
    run_id = repository.create_run(initiative.id)
    repository.delete_initiative(initiative.id)
    with pytest.raises(RecordNotFound):
        repository.write_run_file(initiative.id, run_id, "run", {"status": "running"})
    with pytest.raises(RecordNotFound):
        repository.create_run(initiative.id)
    assert not (data_dir / "initiatives" / initiative.id).exists()


def test_S_F6_deleting_an_initiative_removes_its_runs_with_it(
    repository: JsonFileRepository, initiative: InitiativeRecord, data_dir: Path
) -> None:
    run_id = repository.create_run(initiative.id)
    repository.write_run_file(initiative.id, run_id, "response", [{"text": "kept"}])
    assert repository.delete_initiative(initiative.id) is None
    assert not list(data_dir.rglob("response.json"))


def test_S_F6_runs_are_not_units_and_do_not_disturb_the_unit_files(
    repository: JsonFileRepository, initiative: InitiativeRecord
) -> None:
    repository.put_unit(initiative.id, make_unit(id="U-1", kind="evidence_unit"))
    run_id = repository.create_run(initiative.id)
    repository.write_run_file(initiative.id, run_id, "result", {"units": ["U-1"]})
    assert [unit.id for unit in repository.list_units(initiative.id, "evidence_unit")] == ["U-1"]
    assert repository.list_units(initiative.id, "runs") == []


def test_S_F6_a_change_function_cannot_write_a_run_file_or_start_a_run(
    repository: JsonFileRepository, initiative: InitiativeRecord
) -> None:
    run_id = repository.create_run(initiative.id)

    def writes(record: InitiativeRecord) -> InitiativeRecord:
        repository.write_run_file(initiative.id, run_id, "run", {})
        return record

    def starts(record: InitiativeRecord) -> InitiativeRecord:
        repository.create_run(initiative.id)
        return record

    for change in (writes, starts):
        with pytest.raises(InvalidRecord):
            repository.update_initiative(initiative.id, change)
    assert repository.list_runs(initiative.id) == [run_id]


def test_S_F6_run_ids_sort_by_number_so_run_10000_comes_after_run_9999(
    repository: JsonFileRepository, initiative: InitiativeRecord, data_dir: Path
) -> None:
    runs = data_dir / "initiatives" / initiative.id / "runs"
    for name in ("run-10000", "run-9999", "run-0002"):
        (runs / name).mkdir(parents=True)
    assert repository.list_runs(initiative.id) == ["run-0002", "run-9999", "run-10000"]
