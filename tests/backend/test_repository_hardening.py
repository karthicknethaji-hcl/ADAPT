"""Regression review of M1a: the repository findings left after the first fixes.

Stories: S-F6 (FND-14, FND-15), FND-09 (shape only), U2 (USR-04). Everything here is synthetic.
"""

import json
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest
from pydantic import JsonValue, ValidationError

from app.services.review import ReviewRuleViolation, accept
from repository.atomic import write_json_atomically
from repository.errors import (
    InvalidRecord,
    ProtectedFieldChanged,
    RecordNotFound,
    RecordUnreadable,
    WriteFailed,
)
from repository.interface import LoadedInitiative, UnreadableInitiative
from repository.json_store import JsonFileRepository
from repository.models import InitiativeRecord, Unit
from tests.backend.helpers import make_unit, sequential_ids, ticking_clock

TIMEOUT_SECONDS = 60


@pytest.fixture
def data_dir(tmp_path: Path) -> Path:
    return tmp_path / "data"


@pytest.fixture
def repository(data_dir: Path) -> JsonFileRepository:
    return JsonFileRepository(data_dir, clock=ticking_clock(), new_id=sequential_ids())


@pytest.fixture
def initiative(repository: JsonFileRepository) -> InitiativeRecord:
    return repository.create_initiative("Synthetic initiative")


def _initiative_file(data_dir: Path, initiative: InitiativeRecord) -> Path:
    return data_dir / "initiatives" / initiative.id / "initiative.json"


def _units_file(data_dir: Path, initiative: InitiativeRecord) -> Path:
    return data_dir / "initiatives" / initiative.id / "units" / "process_step.json"


def _nested(depth: int) -> JsonValue:
    value: JsonValue = "leaf"
    for _ in range(depth):
        value = [value]
    return value


def _count(data: dict[str, JsonValue]) -> int:
    value = data.get("count", 0)
    assert isinstance(value, int) and not isinstance(value, bool)
    return value


# --- Every write path revalidates -----------------------------------------------------------------


def test_FND09_a_clock_that_returns_a_bad_time_cannot_corrupt_the_initiative_file(
    data_dir: Path,
) -> None:
    # The updated-time touch after a unit write used to skip validation.
    times = iter(["2026-11-21T12:00:00.001Z"])
    repository = JsonFileRepository(
        data_dir, clock=lambda: next(times, "yesterday"), new_id=sequential_ids()
    )
    created = repository.create_initiative("x")
    path = _initiative_file(data_dir, created)
    before = path.read_bytes()
    with pytest.raises(WriteFailed) as caught:
        repository.put_unit(created.id, make_unit())
    # The units were written first, so the message must not claim the previous file is intact.
    assert "units were saved" in str(caught.value)
    assert path.read_bytes() == before
    assert repository.get_initiative(created.id) == created


@pytest.mark.parametrize("bad_name", [5, None, ["a"]])
def test_FND14_a_bad_name_is_refused_before_any_folder_is_made(
    data_dir: Path, bad_name: Any
) -> None:
    repository = JsonFileRepository(data_dir, new_id=sequential_ids())
    with pytest.raises(InvalidRecord):
        repository.create_initiative(bad_name)
    assert repository.list_initiatives() == []
    assert not (data_dir / "initiatives").exists()


def test_FND14_a_bad_clock_is_refused_before_any_folder_is_made(data_dir: Path) -> None:
    repository = JsonFileRepository(data_dir, clock=lambda: "yesterday", new_id=sequential_ids())
    with pytest.raises(InvalidRecord):
        repository.create_initiative("x")
    assert not (data_dir / "initiatives").exists()


@pytest.mark.parametrize("version", [True, 1.0, "1", 0, 2, None])
def test_FND09_the_schema_version_must_be_the_integer_one(version: Any) -> None:
    data: dict[str, Any] = {
        "schema_version": version,
        "id": "ini-00000001",
        "name": "x",
        "owner": "local",
        "created_at": "2026-11-21T12:00:00.000Z",
        "updated_at": "2026-11-21T12:00:00.000Z",
    }
    with pytest.raises(ValidationError):
        InitiativeRecord.model_validate(data)


def test_FND09_a_stored_initiative_with_a_true_schema_version_is_unreadable_and_hides_no_other(
    repository: JsonFileRepository, data_dir: Path
) -> None:
    good = repository.create_initiative("Good")
    path = data_dir / "initiatives" / "ini-0000000c" / "initiative.json"
    stored = good.to_json() | {"id": "ini-0000000c", "schema_version": True}
    write_json_atomically(path, stored, display="x")
    loads = repository.list_initiatives()
    assert LoadedInitiative(good) in loads
    [bad] = [load for load in loads if isinstance(load, UnreadableInitiative)]
    assert "schema_version" in bad.reason


# --- Numbers and nesting that Python cannot write or read cleanly ------------------------------


def test_FND15_a_huge_integer_in_a_file_is_unreadable_and_hides_no_other_initiative(
    repository: JsonFileRepository, data_dir: Path
) -> None:
    good = repository.create_initiative("Good")
    path = data_dir / "initiatives" / "ini-0000000c"
    path.mkdir(parents=True)
    (path / "initiative.json").write_text('{"n": ' + "9" * 5000 + "}", encoding="utf-8")
    loads = repository.list_initiatives()
    assert LoadedInitiative(good) in loads
    [bad] = [load for load in loads if isinstance(load, UnreadableInitiative)]
    assert "too large" in bad.reason


def test_FND15_a_number_too_big_for_a_float_is_refused_on_read_not_stored_as_infinity(
    repository: JsonFileRepository, data_dir: Path, initiative: InitiativeRecord
) -> None:
    path = _units_file(data_dir, initiative)
    path.parent.mkdir(parents=True)
    text = '[{"id": "STEP-0001", "weird": 1e999}]'
    path.write_text(text, encoding="utf-8")
    with pytest.raises(RecordUnreadable) as caught:
        repository.list_units(initiative.id, "process_step")
    assert "NaN or Infinity" in str(caught.value)
    assert path.read_text(encoding="utf-8") == text


def test_FND09_a_unit_with_a_huge_integer_is_refused_on_write_and_the_file_is_unchanged(
    repository: JsonFileRepository, data_dir: Path, initiative: InitiativeRecord
) -> None:
    repository.put_unit(initiative.id, make_unit())
    before = _units_file(data_dir, initiative).read_bytes()
    huge = Unit.from_json(make_unit(id="STEP-0002").to_json() | {"weird": 10**5000})
    with pytest.raises(WriteFailed) as caught:
        repository.put_unit(initiative.id, huge)
    assert "too many digits" in str(caught.value)
    assert _units_file(data_dir, initiative).read_bytes() == before


def test_FND09_pass_through_data_nested_too_deeply_to_store_is_a_typed_refusal(
    repository: JsonFileRepository, data_dir: Path, initiative: InitiativeRecord
) -> None:
    # Such a unit reads fine, and every later write used to die with a raw ValueError.
    deep = make_unit().to_json() | {"payload": _nested(150)}
    path = _units_file(data_dir, initiative)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps([deep]), encoding="utf-8")
    before = path.read_bytes()
    assert [unit.id for unit in repository.list_units(initiative.id, "process_step")] == [
        "STEP-0001"
    ]
    with pytest.raises(InvalidRecord) as caught:
        repository.put_unit(initiative.id, make_unit(id="STEP-0002"))
    assert "nested too deeply" in str(caught.value)
    with pytest.raises(ReviewRuleViolation) as violation:
        accept(repository.get_unit(initiative.id, "process_step", "STEP-0001"))
    assert "nested too deeply" in str(violation.value)
    assert path.read_bytes() == before


def test_FND15_a_units_file_that_is_a_folder_says_so_and_is_not_retried(
    repository: JsonFileRepository, data_dir: Path, initiative: InitiativeRecord
) -> None:
    _units_file(data_dir, initiative).mkdir(parents=True)
    with pytest.raises(RecordUnreadable) as caught:
        repository.list_units(initiative.id, "process_step")
    assert "folder" in str(caught.value)
    assert "another program" not in str(caught.value)


def test_FND15_a_units_file_with_the_same_id_twice_is_unreadable_not_a_write_fault(
    repository: JsonFileRepository, data_dir: Path, initiative: InitiativeRecord
) -> None:
    path = _units_file(data_dir, initiative)
    write_json_atomically(path, [make_unit().to_json(), make_unit().to_json()], display="x")
    with pytest.raises(RecordUnreadable) as caught:
        repository.list_units(initiative.id, "process_step")
    assert "appears earlier" in str(caught.value)


# --- A read-modify-write is safe, from any repository object, and a change cannot write ---------


def test_FND14_update_initiative_changes_fields_and_touches_the_updated_time(
    repository: JsonFileRepository, initiative: InitiativeRecord
) -> None:
    updated = repository.update_initiative(
        initiative.id, lambda record: record.model_copy(update={"name": "Renamed"})
    )
    assert updated.name == "Renamed"
    assert updated.updated_at > initiative.updated_at
    assert repository.get_initiative(initiative.id) == updated


def test_FND14_update_initiative_refuses_a_missing_initiative_and_a_protected_change(
    repository: JsonFileRepository, data_dir: Path, initiative: InitiativeRecord
) -> None:
    path = _initiative_file(data_dir, initiative)
    before = path.read_bytes()
    with pytest.raises(RecordNotFound):
        repository.update_initiative("ini-0000ffff", lambda record: record)
    with pytest.raises(ProtectedFieldChanged):
        repository.update_initiative(
            initiative.id, lambda record: record.model_copy(update={"owner": "someone"})
        )
    with pytest.raises(InvalidRecord):
        repository.update_initiative(
            initiative.id, lambda record: record.model_copy(update={"id": "ini-00000099"})
        )
    with pytest.raises(InvalidRecord):
        repository.update_initiative(
            initiative.id, lambda record: record.model_copy(update={"name": 5})
        )
    assert path.read_bytes() == before


def test_FND14_simultaneous_initiative_updates_do_not_lose_one(
    repository: JsonFileRepository, initiative: InitiativeRecord
) -> None:
    workers = 20
    barrier = threading.Barrier(workers)

    def bump(record: InitiativeRecord) -> InitiativeRecord:
        data = record.to_json()
        return InitiativeRecord.model_validate(data | {"count": _count(data) + 1})

    def run(_: int) -> None:
        barrier.wait()
        repository.update_initiative(initiative.id, bump)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(run, range(workers), timeout=TIMEOUT_SECONDS))
    assert _count(repository.get_initiative(initiative.id).to_json()) == workers


def test_FND14_two_repository_objects_on_one_folder_share_their_locks(
    data_dir: Path, initiative: InitiativeRecord
) -> None:
    # One repository object per request would otherwise bypass the locks.
    workers = 20
    barrier = threading.Barrier(workers)
    repository = JsonFileRepository(data_dir)
    repository.put_unit(initiative.id, Unit.from_json(make_unit().to_json() | {"count": 0}))

    def bump(unit: Unit) -> Unit:
        data = unit.to_json()
        return Unit.from_json(data | {"count": _count(data) + 1})

    def run(_: int) -> None:
        own = JsonFileRepository(data_dir)  # a separate object every time
        barrier.wait()
        own.update_unit(initiative.id, "process_step", "STEP-0001", bump)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(run, range(workers), timeout=TIMEOUT_SECONDS))
    stored = repository.get_unit(initiative.id, "process_step", "STEP-0001")
    assert _count(stored.to_json()) == workers


def test_FND14_a_change_function_cannot_write_to_the_repository(
    repository: JsonFileRepository, data_dir: Path, initiative: InitiativeRecord
) -> None:
    # The outer write would silently overwrite whatever the change function wrote.
    repository.put_unit(initiative.id, make_unit())
    before = _units_file(data_dir, initiative).read_bytes()

    def writes_a_unit(unit: Unit) -> Unit:
        repository.put_unit(initiative.id, make_unit(id="STEP-0002"))
        return unit

    with pytest.raises(InvalidRecord) as caught:
        repository.update_unit(initiative.id, "process_step", "STEP-0001", writes_a_unit)
    assert "must not write" in str(caught.value)
    assert _units_file(data_dir, initiative).read_bytes() == before

    def writes_an_initiative(record: InitiativeRecord) -> InitiativeRecord:
        repository.create_initiative("Another")
        return record

    with pytest.raises(InvalidRecord):
        repository.update_initiative(initiative.id, writes_an_initiative)
    assert [
        load.record.id
        for load in repository.list_initiatives()
        if isinstance(load, LoadedInitiative)
    ] == [initiative.id]


def test_FND14_writes_work_again_after_a_change_function_returns_or_raises(
    repository: JsonFileRepository, initiative: InitiativeRecord
) -> None:
    repository.put_unit(initiative.id, make_unit())

    def fails(unit: Unit) -> Unit:
        raise RuntimeError("a change that fails")

    with pytest.raises(RuntimeError):
        repository.update_unit(initiative.id, "process_step", "STEP-0001", fails)
    repository.put_unit(initiative.id, make_unit(id="STEP-0002"))  # not refused
    repository.update_unit(initiative.id, "process_step", "STEP-0001", lambda unit: unit)
    repository.put_unit(initiative.id, make_unit(id="STEP-0003"))  # not refused
    assert len(repository.list_units(initiative.id, "process_step")) == 3
