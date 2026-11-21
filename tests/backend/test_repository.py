"""The JSON repository. Stories: S-F6 (FND-14, FND-15), U2 (USR-04) and FND-09 (shape only).

Everything here is synthetic. The repository checks the SHAPE of a record, never whether it is
valid: that is the verifiers' job (spec 02), and a test below proves the repository does not try.
"""

import json
import os
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest
from pydantic import JsonValue, ValidationError

from repository.atomic import write_json_atomically
from repository.errors import (
    DataFolderUnreadable,
    DuplicateUnit,
    InvalidRecord,
    KindMismatch,
    ProtectedFieldChanged,
    RecordNotFound,
    RecordUnreadable,
    UnsafeIdentifier,
    WriteFailed,
)
from repository.interface import LoadedInitiative, Repository, UnreadableInitiative
from repository.json_store import JsonFileRepository
from repository.models import InitiativeRecord, Unit
from tests.backend.helpers import link_directory, make_unit, sequential_ids, ticking_clock

SECRET = "SECRET-VALUE-THAT-MUST-NOT-LEAK"


@pytest.fixture
def data_dir(tmp_path: Path) -> Path:
    return tmp_path / "data"


@pytest.fixture
def repository(data_dir: Path) -> JsonFileRepository:
    return JsonFileRepository(data_dir, clock=ticking_clock(), new_id=sequential_ids())


@pytest.fixture
def initiative(repository: JsonFileRepository) -> InitiativeRecord:
    return repository.create_initiative("Synthetic initiative")


def _units_file(data_dir: Path, initiative: InitiativeRecord, kind: str = "process_step") -> Path:
    return data_dir / "initiatives" / initiative.id / "units" / f"{kind}.json"


def _canonical(value: Any) -> str:
    """JSON text, so 1, 1.0 and true are different, which Python's == would not say."""
    return json.dumps(value, sort_keys=True)


def _raw(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


# --- Initiatives ---------------------------------------------------------------------------------


def test_U2_a_new_initiative_is_owned_by_the_local_actor(
    repository: JsonFileRepository, data_dir: Path
) -> None:
    record = repository.create_initiative("Synthetic initiative")
    assert record.owner == "local"
    assert record.id == "ini-00000001"
    assert record.schema_version == 1
    assert record.created_at == record.updated_at == "2026-11-21T12:00:00.001Z"
    assert _raw(data_dir / "initiatives" / record.id / "initiative.json")["owner"] == "local"


def test_S_F6_an_initiative_is_still_there_after_the_app_is_closed_and_reopened(
    data_dir: Path,
) -> None:
    first = JsonFileRepository(data_dir, clock=ticking_clock(), new_id=sequential_ids())
    created = first.create_initiative("Synthetic initiative")
    reopened = JsonFileRepository(data_dir)  # a fresh instance reads only what is on disk
    assert reopened.get_initiative(created.id) == created
    assert reopened.list_initiatives() == [LoadedInitiative(created)]


def test_FND14_a_taken_id_is_skipped_and_the_existing_initiative_is_left_alone(
    data_dir: Path,
) -> None:
    ids = iter(["ini-00000001", "ini-00000001", "ini-00000002"])
    repository = JsonFileRepository(data_dir, clock=ticking_clock(), new_id=lambda: next(ids))
    first = repository.create_initiative("First")
    second = repository.create_initiative("Second")
    assert (first.id, second.id) == ("ini-00000001", "ini-00000002")
    assert repository.get_initiative("ini-00000001").name == "First"


def test_FND14_an_invalid_generated_id_is_refused_and_nothing_is_created(data_dir: Path) -> None:
    repository = JsonFileRepository(data_dir, new_id=lambda: "../escape")
    with pytest.raises(UnsafeIdentifier):
        repository.create_initiative("x")
    assert not data_dir.exists()


def test_FND14_a_failed_first_write_leaves_no_half_made_initiative_folder(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(*args: object, **kwargs: object) -> None:
        raise OSError(28, "No space left on device")

    repository = JsonFileRepository(data_dir, new_id=sequential_ids())
    monkeypatch.setattr(os, "replace", fail)
    with pytest.raises(WriteFailed):
        repository.create_initiative("x")
    monkeypatch.undo()
    assert repository.list_initiatives() == []


def test_FND14_listing_an_empty_or_missing_data_folder_gives_an_empty_list(
    repository: JsonFileRepository,
) -> None:
    assert repository.list_initiatives() == []


def test_FND14_initiatives_list_in_id_order(repository: JsonFileRepository) -> None:
    for name in ("B", "A", "C"):
        repository.create_initiative(name)
    loads = repository.list_initiatives()
    assert [load.record.id for load in loads if isinstance(load, LoadedInitiative)] == [
        "ini-00000001",
        "ini-00000002",
        "ini-00000003",
    ]


def _write_initiative_file(data_dir: Path, folder: str, content: bytes) -> None:
    path = data_dir / "initiatives" / folder / "initiative.json"
    path.parent.mkdir(parents=True)
    path.write_bytes(content)


def _valid_initiative_json(initiative_id: str, **overrides: Any) -> bytes:
    data = {
        "schema_version": 1,
        "id": initiative_id,
        "name": "Synthetic",
        "owner": "local",
        "created_at": "2026-11-21T12:00:00.001Z",
        "updated_at": "2026-11-21T12:00:00.001Z",
    }
    data.update(overrides)
    return json.dumps(data).encode("utf-8")


@pytest.mark.parametrize(
    ("folder", "content", "reason_part"),
    [
        ("ini-0000000a", b"{broken", "not valid JSON"),
        ("ini-0000000a", b"[]", "record"),
        (
            "ini-0000000a",
            _valid_initiative_json("ini-0000000a", schema_version=2),
            "schema_version",
        ),
        ("ini-0000000a", _valid_initiative_json("ini-0000000a", name=5), "name"),
        ("ini-0000000a", _valid_initiative_json("ini-0000000a", updated_at=SECRET), "updated_at"),
        ("ini-0000000a", _valid_initiative_json("ini-0000000b"), "does not match the folder"),
    ],
)
def test_FND14_an_initiative_that_cannot_be_read_is_listed_as_such_and_never_hides_the_others(
    repository: JsonFileRepository,
    data_dir: Path,
    folder: str,
    content: bytes,
    reason_part: str,
) -> None:
    good = repository.create_initiative("Good")
    _write_initiative_file(data_dir, folder, content)
    loads = repository.list_initiatives()
    assert LoadedInitiative(good) in loads
    bad = [load for load in loads if isinstance(load, UnreadableInitiative)]
    assert len(bad) == 1
    assert bad[0].folder == folder
    assert bad[0].path == f"initiatives/{folder}/initiative.json"
    assert reason_part in bad[0].reason
    assert SECRET not in bad[0].reason


def test_FND14_a_folder_with_no_initiative_file_is_listed_as_unreadable_not_hidden(
    repository: JsonFileRepository, data_dir: Path
) -> None:
    (data_dir / "initiatives" / "ini-0000000a").mkdir(parents=True)
    [load] = repository.list_initiatives()
    assert isinstance(load, UnreadableInitiative)
    assert load.reason == "initiative.json is missing"


def test_FND14_a_folder_with_an_invalid_name_is_listed_as_unreadable_and_a_stray_file_is_ignored(
    repository: JsonFileRepository, data_dir: Path
) -> None:
    (data_dir / "initiatives" / "Not An Id").mkdir(parents=True)
    (data_dir / "initiatives" / "notes.txt").write_text("x", encoding="utf-8")
    [load] = repository.list_initiatives()
    assert isinstance(load, UnreadableInitiative)
    assert "not a valid initiative id" in load.reason


def test_FND14_a_data_folder_that_cannot_be_listed_is_reported_with_its_path(
    repository: JsonFileRepository, data_dir: Path
) -> None:
    data_dir.mkdir()
    (data_dir / "initiatives").write_text("a file where a folder should be", encoding="utf-8")
    with pytest.raises(DataFolderUnreadable) as caught:
        repository.list_initiatives()
    assert caught.value.path == "initiatives"
    assert "Retry" in str(caught.value)


def test_FND14_getting_an_initiative_that_does_not_exist_says_so(
    repository: JsonFileRepository,
) -> None:
    with pytest.raises(RecordNotFound) as caught:
        repository.get_initiative("ini-0000ffff")
    assert "ini-0000ffff" in str(caught.value)


def test_FND14_saving_updates_the_name_and_the_time(
    repository: JsonFileRepository, initiative: InitiativeRecord
) -> None:
    saved = repository.save_initiative(initiative.model_copy(update={"name": "Renamed"}))
    assert saved.name == "Renamed"
    assert saved.updated_at > initiative.updated_at
    assert (saved.created_at, saved.owner) == (initiative.created_at, "local")
    assert repository.get_initiative(initiative.id) == saved


def test_FND14_saving_never_creates_an_initiative_or_overwrites_an_unreadable_one(
    repository: JsonFileRepository, data_dir: Path, initiative: InitiativeRecord
) -> None:
    ghost = initiative.model_copy(update={"id": "ini-0000ffff"})
    with pytest.raises(RecordNotFound):
        repository.save_initiative(ghost)
    assert not (data_dir / "initiatives" / "ini-0000ffff").exists()
    path = data_dir / "initiatives" / initiative.id / "initiative.json"
    path.write_bytes(b"{broken")
    with pytest.raises(RecordUnreadable):
        repository.save_initiative(initiative)
    assert path.read_bytes() == b"{broken"


def test_FND14_a_leftover_temporary_file_is_never_read(
    repository: JsonFileRepository, data_dir: Path, initiative: InitiativeRecord
) -> None:
    leftover = data_dir / "initiatives" / initiative.id / ".initiative.json.abc123.tmp"
    leftover.write_bytes(b"half a wr")
    assert repository.get_initiative(initiative.id) == initiative
    assert repository.list_initiatives() == [LoadedInitiative(initiative)]


# --- Shape: the repository checks structure, not validity --------------------------------------


@pytest.mark.parametrize(
    "change",
    [
        {"version": "1"},
        {"version": True},
        {"basis": "Guessed"},
        {"confidence": "high"},
        {"provenance": "Machine"},
        {"origin": "robot"},
        {"verification": "ok"},
        {"review": "done"},
        {"links": "none"},
        {"history": [{"at": "yesterday"}]},
        {"reviewed_at": "2026-11-21"},
        {"id": "a/b"},
        {"kind": "con"},
        {"label": 5},
    ],
)
def test_FND09_a_unit_with_the_wrong_shape_is_refused(change: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        make_unit(**change)


@pytest.mark.parametrize(
    "missing",
    [
        "id",
        "kind",
        "label",
        "source_id",
        "location",
        "excerpt",
        "basis",
        "confidence",
        "provenance",
        "verification",
        "review",
        "phase",
        "version",
        "links",
        "flags",
        "created_by",
        "origin",
        "reviewed_by",
        "reviewed_at",
        "history",
    ],
)
def test_FND09_a_unit_missing_a_section_6_key_is_refused(missing: str) -> None:
    data = make_unit().to_json()
    del data[missing]
    with pytest.raises(ValidationError):
        Unit.from_json(data)


def test_FND09_the_repository_stores_a_unit_without_judging_it(
    repository: JsonFileRepository, initiative: InitiativeRecord
) -> None:
    # No location, no quote, no label, a link to nothing: the shape is right, so it is stored as
    # given. Whether it is acceptable is for a verifier, not for storage. (A source is not optional:
    # non-negotiable 2, tested in test_unit_origin.py.)
    odd = make_unit(label="", location="", excerpt="", links=[{"kind": "step", "id": "NOPE-9"}])
    repository.put_unit(initiative.id, odd)
    assert repository.get_unit(initiative.id, "process_step", "STEP-0001") == odd


# --- Units --------------------------------------------------------------------------------------


def test_FND14_units_are_stored_one_file_per_kind_and_read_back(
    repository: JsonFileRepository, data_dir: Path, initiative: InitiativeRecord
) -> None:
    step = make_unit()
    repository.put_unit(initiative.id, step)
    assert repository.list_units(initiative.id, "process_step") == [step]
    assert repository.get_unit(initiative.id, "process_step", "STEP-0001") == step
    assert _units_file(data_dir, initiative).is_file()
    assert repository.list_units(initiative.id, "raci_cell") == []


def test_FND14_putting_a_unit_replaces_it_in_place_or_appends_and_keeps_stored_order(
    repository: JsonFileRepository, initiative: InitiativeRecord
) -> None:
    for number in (3, 1, 2):
        repository.put_unit(initiative.id, make_unit(id=f"STEP-000{number}"))
    repository.put_unit(initiative.id, make_unit(id="STEP-0001", label="Changed"))
    units = repository.list_units(initiative.id, "process_step")
    assert [unit.id for unit in units] == ["STEP-0003", "STEP-0001", "STEP-0002"]
    assert units[1].label == "Changed"


def test_FND14_replacing_units_keeps_the_order_given(
    repository: JsonFileRepository, initiative: InitiativeRecord
) -> None:
    units = [make_unit(id=f"STEP-000{number}") for number in (2, 9, 1)]
    repository.replace_units(initiative.id, "process_step", units)
    assert repository.list_units(initiative.id, "process_step") == units
    repository.replace_units(initiative.id, "process_step", [])
    assert repository.list_units(initiative.id, "process_step") == []


def test_FND14_getting_a_unit_that_is_not_there_says_so(
    repository: JsonFileRepository, initiative: InitiativeRecord
) -> None:
    with pytest.raises(RecordNotFound):
        repository.get_unit(initiative.id, "process_step", "STEP-9999")


def test_FND14_any_write_under_an_initiative_updates_its_updated_at(
    repository: JsonFileRepository, initiative: InitiativeRecord
) -> None:
    repository.put_unit(initiative.id, make_unit())
    after_put = repository.get_initiative(initiative.id).updated_at
    assert after_put > initiative.updated_at
    repository.replace_units(initiative.id, "process_step", [])
    assert repository.get_initiative(initiative.id).updated_at > after_put


def test_FND14_a_unit_for_a_missing_initiative_is_refused_and_nothing_is_written(
    repository: JsonFileRepository, data_dir: Path
) -> None:
    with pytest.raises(RecordNotFound):
        repository.put_unit("ini-0000ffff", make_unit())
    with pytest.raises(RecordNotFound):
        repository.replace_units("ini-0000ffff", "process_step", [])
    assert not data_dir.exists()


def test_FND14_a_duplicate_id_or_a_wrong_kind_is_refused_and_the_stored_units_stay(
    repository: JsonFileRepository, data_dir: Path, initiative: InitiativeRecord
) -> None:
    original = [make_unit(id="STEP-0001"), make_unit(id="STEP-0002")]
    repository.replace_units(initiative.id, "process_step", original)
    with pytest.raises(DuplicateUnit):
        repository.replace_units(
            initiative.id, "process_step", [make_unit(id="STEP-0005"), make_unit(id="STEP-0005")]
        )
    with pytest.raises(KindMismatch):
        repository.replace_units(initiative.id, "process_step", [make_unit(kind="raci_cell")])
    assert repository.list_units(initiative.id, "process_step") == original
    assert not _units_file(data_dir, initiative, "raci_cell").exists()


def test_FND14_a_units_file_that_cannot_be_read_is_reported_and_left_untouched(
    repository: JsonFileRepository, data_dir: Path, initiative: InitiativeRecord
) -> None:
    path = _units_file(data_dir, initiative)
    path.parent.mkdir(parents=True)
    bad = make_unit().to_json() | {"confidence": SECRET}
    cases: list[tuple[JsonValue, str]] = [
        ({"not": "a list"}, "must hold a list"),
        ([bad], "unit 1"),
        ([make_unit(kind="raci_cell").to_json()], "kind does not match"),
    ]
    for content, reason_part in cases:
        write_json_atomically(path, content, display="x")
        before = path.read_bytes()
        with pytest.raises(RecordUnreadable) as caught:
            repository.list_units(initiative.id, "process_step")
        assert reason_part in str(caught.value)
        assert SECRET not in str(caught.value)
        assert caught.value.path == f"initiatives/{initiative.id}/units/process_step.json"
        assert path.read_bytes() == before
        with pytest.raises(RecordUnreadable):  # and a write refuses to build on it
            repository.put_unit(initiative.id, make_unit(id="STEP-0042"))
        assert path.read_bytes() == before


# --- Pass-through fields (change request item 1) -----------------------------------------------

UNKNOWN_FIELDS: dict[str, JsonValue] = {
    "disposition": None,
    "gap_type": "Process",
    "tags": ["a", {"b": 1.5, "c": [True, None]}],
    "nested": {"deep": {"x": [1, 2, 3], "ünïcode": "Grüße"}},
    "count": 0,
}


def _unit_with_unknown_fields() -> dict[str, JsonValue]:
    data = make_unit().to_json() | UNKNOWN_FIELDS
    data["history"] = [
        {
            "at": "2026-11-21T12:00:00.001Z",
            "actor": "local",
            "action": "comment",
            "note": "kept",
            "review_before": "not_reviewed",
            "review_after": "not_reviewed",
            "before": None,
            "after": None,
            "client_extra": {"kept": ["too"]},
        }
    ]
    return data


def test_FND09_unknown_fields_survive_a_read_and_a_write_with_identical_values(
    repository: JsonFileRepository, data_dir: Path, initiative: InitiativeRecord
) -> None:
    planted = _unit_with_unknown_fields()
    path = _units_file(data_dir, initiative)
    path.parent.mkdir(parents=True)
    write_json_atomically(path, [planted], display="x")
    unit = repository.get_unit(initiative.id, "process_step", "STEP-0001")
    repository.put_unit(initiative.id, unit)  # read, then write back
    stored = _raw(path)[0]
    for name, value in UNKNOWN_FIELDS.items():
        assert _canonical(stored[name]) == _canonical(value)
    assert _canonical(stored["history"][0]["client_extra"]) == _canonical({"kept": ["too"]})
    assert _canonical(stored) == _canonical(planted)


def test_FND09_unknown_fields_on_an_initiative_survive_a_read_and_a_write(
    repository: JsonFileRepository, data_dir: Path, initiative: InitiativeRecord
) -> None:
    path = data_dir / "initiatives" / initiative.id / "initiative.json"
    planted = _raw(path) | {"industry": "Synthetic", "phases": ["done", "current", "todo"]}
    write_json_atomically(path, planted, display="x")
    repository.save_initiative(repository.get_initiative(initiative.id))
    stored = _raw(path)
    assert stored["industry"] == "Synthetic"
    assert stored["phases"] == ["done", "current", "todo"]


# --- Concurrency --------------------------------------------------------------------------------


def test_FND14_simultaneous_writes_to_one_file_do_not_lose_an_update(
    repository: JsonFileRepository, initiative: InitiativeRecord
) -> None:
    ids = [f"STEP-{number:04d}" for number in range(1, 26)]
    barrier = threading.Barrier(len(ids))

    def put(unit_id: str) -> None:
        barrier.wait()
        repository.put_unit(initiative.id, make_unit(id=unit_id))

    with ThreadPoolExecutor(max_workers=len(ids)) as pool:
        list(pool.map(put, ids, timeout=60))  # a deadlock fails here instead of hanging the gate
    stored = [unit.id for unit in repository.list_units(initiative.id, "process_step")]
    assert sorted(stored) == ids


# --- Write-path checks, a missing initiative, stored-unit updates (conformance review) --------


def test_FND14_the_json_repository_satisfies_the_repository_interface(tmp_path: Path) -> None:
    conforming: Repository = JsonFileRepository(tmp_path / "data")  # mypy fails if they drift
    assert conforming.list_initiatives() == []


@pytest.mark.parametrize(
    "change", [{"review": "bogus"}, {"id": "a/b"}, {"label": 5}, {"version": "1"}]
)
def test_FND14_a_bad_copy_of_a_unit_is_refused_and_the_stored_file_is_unchanged(
    repository: JsonFileRepository,
    data_dir: Path,
    initiative: InitiativeRecord,
    change: dict[str, Any],
) -> None:
    repository.put_unit(initiative.id, make_unit())
    path = _units_file(data_dir, initiative)
    before = path.read_bytes()
    bad = make_unit().model_copy(update=change)  # model_copy does not validate
    with pytest.raises(InvalidRecord):
        repository.put_unit(initiative.id, bad)
    with pytest.raises(InvalidRecord):
        repository.replace_units(initiative.id, "process_step", [bad])
    assert path.read_bytes() == before
    assert len(repository.list_units(initiative.id, "process_step")) == 1


def test_FND14_a_bad_copy_of_an_initiative_is_refused_and_the_file_is_unchanged(
    repository: JsonFileRepository, data_dir: Path, initiative: InitiativeRecord
) -> None:
    path = data_dir / "initiatives" / initiative.id / "initiative.json"
    before = path.read_bytes()
    for change in ({"name": 5}, {"schema_version": 2}):
        with pytest.raises(InvalidRecord):
            repository.save_initiative(initiative.model_copy(update=change))
    assert path.read_bytes() == before
    assert repository.get_initiative(initiative.id) == initiative


@pytest.mark.parametrize(
    "change", [{"owner": "someone"}, {"created_at": "2020-01-01T00:00:00.000Z"}]
)
def test_USR04_a_save_cannot_change_the_owner_or_the_creation_time(
    repository: JsonFileRepository,
    data_dir: Path,
    initiative: InitiativeRecord,
    change: dict[str, Any],
) -> None:
    path = data_dir / "initiatives" / initiative.id / "initiative.json"
    before = path.read_bytes()
    with pytest.raises(ProtectedFieldChanged):
        repository.save_initiative(initiative.model_copy(update=change))
    assert path.read_bytes() == before


def test_FND14_units_of_a_missing_initiative_are_an_error_not_an_empty_list(
    repository: JsonFileRepository,
) -> None:
    with pytest.raises(RecordNotFound) as caught:
        repository.list_units("ini-0000ffff", "process_step")
    assert "initiative" in str(caught.value)
    with pytest.raises(RecordNotFound):
        repository.get_unit("ini-0000ffff", "process_step", "STEP-0001")


def test_FND14_updating_a_stored_unit_touches_the_initiative_and_refuses_a_missing_unit(
    repository: JsonFileRepository, initiative: InitiativeRecord
) -> None:
    repository.put_unit(initiative.id, make_unit())
    before = repository.get_initiative(initiative.id).updated_at
    updated = repository.update_unit(
        initiative.id,
        "process_step",
        "STEP-0001",
        lambda unit: unit.model_copy(update={"label": "New"}),
    )
    assert updated.label == "New"
    assert repository.get_initiative(initiative.id).updated_at > before
    with pytest.raises(RecordNotFound):
        repository.update_unit(initiative.id, "process_step", "STEP-9999", lambda unit: unit)


def test_FND14_a_change_may_not_alter_the_id_or_kind_of_the_unit_it_updates(
    repository: JsonFileRepository, data_dir: Path, initiative: InitiativeRecord
) -> None:
    repository.put_unit(initiative.id, make_unit())
    path = _units_file(data_dir, initiative)
    before = path.read_bytes()
    with pytest.raises(InvalidRecord):
        repository.update_unit(
            initiative.id, "process_step", "STEP-0001", lambda unit: make_unit(id="STEP-0002")
        )
    with pytest.raises(InvalidRecord):
        repository.update_unit(
            initiative.id, "process_step", "STEP-0001", lambda unit: make_unit(kind="raci_cell")
        )
    assert path.read_bytes() == before


# --- Code review findings (M1a) ------------------------------------------------------------------


def test_FND14_first_writes_of_two_kinds_to_a_new_initiative_never_fail_with_an_unsafe_path(
    repository: JsonFileRepository,
) -> None:
    # Review Major 3. On Windows, resolve() could return an extended-length path for a moment while
    # another thread was creating the units folder, and a valid path read as "outside the data
    # folder". Two kinds written at once to a brand-new initiative, over and over, hit it.
    failures: list[Exception] = []
    for round_number in range(40):
        fresh = repository.create_initiative(f"Round {round_number}")
        barrier = threading.Barrier(2)

        def put(kind: str, fresh_id: str = fresh.id, gate: threading.Barrier = barrier) -> None:
            gate.wait()
            try:
                repository.put_unit(fresh_id, make_unit(id="STEP-0001", kind=kind))
            except Exception as error:  # noqa: BLE001 - the test collects whatever goes wrong
                failures.append(error)

        threads = [threading.Thread(target=put, args=(kind,)) for kind in ("kind_a", "kind_b")]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=60)
            assert not thread.is_alive()
    assert failures == []


def test_FND14_a_junction_that_leads_out_of_the_data_folder_is_listed_as_unreadable_not_fatal(
    repository: JsonFileRepository, data_dir: Path, tmp_path: Path
) -> None:
    # Review Major 4: one bad folder must never hide the others.
    good = repository.create_initiative("Good")
    outside = tmp_path / "outside"
    outside.mkdir()
    if not link_directory(data_dir / "initiatives" / "ini-0000000a", outside):
        pytest.skip("this machine would not create a directory junction or symbolic link")
    loads = repository.list_initiatives()
    assert LoadedInitiative(good) in loads
    [bad] = [load for load in loads if isinstance(load, UnreadableInitiative)]
    assert bad.folder == "ini-0000000a"
    assert "outside the data folder" in bad.reason
    assert list(outside.iterdir()) == []


@pytest.mark.skipif(sys.platform != "win32", reason="a dangling junction is shown on Windows")
def test_FND14_a_link_that_points_nowhere_is_listed_as_unreadable_not_skipped(
    repository: JsonFileRepository, data_dir: Path, tmp_path: Path
) -> None:
    target = tmp_path / "gone"
    target.mkdir()
    link = data_dir / "initiatives" / "ini-0000000b"
    (data_dir / "initiatives").mkdir(parents=True)
    if not link_directory(link, target):
        pytest.skip("this machine would not create a directory junction")
    target.rmdir()  # the junction now dangles
    loads = repository.list_initiatives()
    assert [type(load) for load in loads] == [UnreadableInitiative]


def test_FND14_a_failed_updated_time_write_says_the_units_were_saved(
    repository: JsonFileRepository, initiative: InitiativeRecord, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Review Minor 8: when the units are written and only the second write fails, "the previous
    # file is intact" would be false.
    real = os.replace
    calls: list[int] = []

    def flaky(source: Any, destination: Any) -> None:
        calls.append(1)
        if len(calls) == 2:
            raise OSError(28, "No space left on device")
        real(source, destination)

    monkeypatch.setattr(os, "replace", flaky)
    with pytest.raises(WriteFailed) as caught:
        repository.put_unit(initiative.id, make_unit())
    monkeypatch.undo()
    assert "units were saved" in str(caught.value)
    assert "previous file is intact" not in str(caught.value)
    assert [unit.id for unit in repository.list_units(initiative.id, "process_step")] == [
        "STEP-0001"
    ]


def test_FND14_creating_an_initiative_when_a_file_blocks_the_folder_fails_at_once_and_not_retryable(
    data_dir: Path,
) -> None:
    # Review Minor 8: this used to be tried 20 times and reported as retryable.
    data_dir.mkdir()
    (data_dir / "initiatives").write_text("a file where a folder should be", encoding="utf-8")
    asked: list[int] = []

    def new_id() -> str:
        asked.append(1)
        return f"ini-{len(asked):08x}"

    repository = JsonFileRepository(data_dir, new_id=new_id)
    with pytest.raises(WriteFailed) as caught:
        repository.create_initiative("x")
    assert caught.value.retryable is False
    assert len(asked) == 1


def test_FND14_a_listing_never_sees_a_new_folder_without_its_initiative_file(
    data_dir: Path,
) -> None:
    # Review Minor 8: the folder and its first file are made under one lock, and a listing reads
    # under the same lock. Many creations and listings at once must never show a half-made one.
    repository = JsonFileRepository(data_dir, new_id=sequential_ids())
    seen_unreadable: list[object] = []
    watcher_errors: list[BaseException] = []
    listings: list[int] = []
    stop = threading.Event()

    def watch() -> None:
        try:
            while not stop.is_set():
                seen_unreadable.extend(
                    load
                    for load in repository.list_initiatives()
                    if isinstance(load, UnreadableInitiative)
                )
                listings.append(1)
        except BaseException as error:  # noqa: BLE001 - reported below, not swallowed
            watcher_errors.append(error)

    watcher = threading.Thread(target=watch)
    watcher.start()
    try:
        for number in range(60):
            repository.create_initiative(f"Initiative {number}")
    finally:
        stop.set()
        watcher.join(timeout=60)
    assert not watcher.is_alive()
    assert watcher_errors == []  # a dead watcher would otherwise pass this test for nothing
    assert len(listings) >= 5
    assert seen_unreadable == []


def test_FND09_a_non_finite_number_in_a_stored_unit_makes_the_file_unreadable_not_changed(
    repository: JsonFileRepository, data_dir: Path, initiative: InitiativeRecord
) -> None:
    path = _units_file(data_dir, initiative)
    path.parent.mkdir(parents=True)
    text = json.dumps([make_unit().to_json()])[:-2] + ', "weird": NaN}]'
    path.write_text(text, encoding="utf-8")
    with pytest.raises(RecordUnreadable) as caught:
        repository.list_units(initiative.id, "process_step")
    assert "NaN or Infinity" in str(caught.value)
    assert path.read_text(encoding="utf-8") == text


def test_FND09_a_unit_holding_a_non_finite_number_is_refused_on_write_and_the_file_is_unchanged(
    repository: JsonFileRepository, data_dir: Path, initiative: InitiativeRecord
) -> None:
    repository.put_unit(initiative.id, make_unit())
    path = _units_file(data_dir, initiative)
    before = path.read_bytes()
    weird = Unit.from_json(make_unit(id="STEP-0002").to_json() | {"weird": float("nan")})
    with pytest.raises(WriteFailed) as caught:
        repository.put_unit(initiative.id, weird)
    assert "not finite" in str(caught.value)
    assert path.read_bytes() == before


def test_FND09_an_extremely_nested_initiative_file_is_unreadable_and_hides_no_other(
    repository: JsonFileRepository, data_dir: Path
) -> None:
    good = repository.create_initiative("Good")
    _write_initiative_file(data_dir, "ini-0000000c", ("[" * 100_000 + "]" * 100_000).encode())
    loads = repository.list_initiatives()
    assert LoadedInitiative(good) in loads
    [bad] = [load for load in loads if isinstance(load, UnreadableInitiative)]
    assert "nested too deeply" in bad.reason


@pytest.mark.parametrize(
    "timestamp",
    [
        "2026-13-45T99:99:99.000Z",
        "2026-02-30T12:00:00.000Z",
        "2026-11-21T24:00:00.000Z",
        "٢٠٢٦-11-21T12:00:00.000Z",  # Arabic-Indic digits
        "2026-11-21T12:00:00Z",
        "yesterday",
    ],
)
def test_FND09_a_timestamp_that_is_not_a_real_utc_time_is_refused(timestamp: str) -> None:
    with pytest.raises(ValidationError):
        InitiativeRecord(
            schema_version=1,
            id="ini-00000001",
            name="x",
            owner="local",
            created_at=timestamp,
            updated_at="2026-11-21T12:00:00.000Z",
        )
