"""Tests for records, uploads and deletion in the repository (M2 change request, decision D2 and
gap 9; spec 01 FND-14 and FND-15; spec 03 HOM-11; stories S-F6 and H5). Test data is synthetic."""

from pathlib import Path

import pytest
from pydantic import JsonValue

from repository import atomic, json_store
from repository.errors import DeleteFailed, InvalidRecord, RecordNotFound, UnsafeIdentifier
from repository.interface import LoadedInitiative
from repository.json_store import JsonFileRepository
from repository.models import InitiativeRecord
from tests.backend.helpers import sequential_ids, ticking_clock


@pytest.fixture
def data_dir(tmp_path: Path) -> Path:
    return tmp_path / "data"


@pytest.fixture
def repository(data_dir: Path) -> JsonFileRepository:
    return JsonFileRepository(data_dir, clock=ticking_clock(), new_id=sequential_ids())


@pytest.fixture
def initiative(repository: JsonFileRepository) -> InitiativeRecord:
    return repository.create_initiative("Synthetic initiative")


# --- Records ------------------------------------------------------------------------------------


def test_S_F6_a_records_file_is_stored_as_given_and_read_back(
    repository: JsonFileRepository, data_dir: Path, initiative: InitiativeRecord
) -> None:
    data: JsonValue = [{"id": "C1", "lv": 1, "p": None, "extra": {"nested": [1, 2]}}]
    before = repository.get_initiative(initiative.id).updated_at
    repository.write_records(initiative.id, "capability_nodes", data)
    assert repository.read_records(initiative.id, "capability_nodes") == data
    assert (
        data_dir / "initiatives" / initiative.id / "records" / "capability_nodes.json"
    ).is_file()
    assert repository.get_initiative(initiative.id).updated_at > before  # a change was saved


def test_S_F6_a_records_file_is_written_with_sorted_keys_for_a_stable_diff(
    repository: JsonFileRepository, data_dir: Path, initiative: InitiativeRecord
) -> None:
    repository.write_records(initiative.id, "sources", [{"b": 1, "a": 2}])
    text = (data_dir / "initiatives" / initiative.id / "records" / "sources.json").read_text(
        encoding="utf-8"
    )
    assert text.index('"a"') < text.index('"b"')


def test_S_F6_a_missing_records_file_or_initiative_is_not_found(
    repository: JsonFileRepository, initiative: InitiativeRecord
) -> None:
    with pytest.raises(RecordNotFound):
        repository.read_records(initiative.id, "nothing_here")
    with pytest.raises(RecordNotFound):
        repository.read_records("ini-0000ffff", "sources")
    with pytest.raises(RecordNotFound):
        repository.write_records("ini-0000ffff", "sources", [])


@pytest.mark.parametrize("name", ["../x", "Sources", "con", "a b", "", "a/b", "x" * 65])
def test_S_F6_an_unsafe_records_name_is_refused_before_any_path_is_built(
    repository: JsonFileRepository, initiative: InitiativeRecord, name: str
) -> None:
    with pytest.raises(UnsafeIdentifier):
        repository.write_records(initiative.id, name, [])
    with pytest.raises(UnsafeIdentifier):
        repository.read_records(initiative.id, name)


# --- Uploads ------------------------------------------------------------------------------------


def test_S_F6_an_upload_is_stored_byte_for_byte_in_uploads_and_in_a_subfolder(
    repository: JsonFileRepository, data_dir: Path, initiative: InitiativeRecord
) -> None:
    payload = bytes(range(256)) * 4
    repository.write_upload(initiative.id, "1A_guide.pdf", payload)
    repository.write_upload(initiative.id, "1A_p007.jpg", b"\xff\xd8jpeg", subfolder="pages")
    base = data_dir / "initiatives" / initiative.id / "uploads"
    assert (base / "1A_guide.pdf").read_bytes() == payload
    assert (base / "pages" / "1A_p007.jpg").read_bytes() == b"\xff\xd8jpeg"


@pytest.mark.parametrize(
    "filename",
    ["a b.pdf", "../x.pdf", "a/b.pdf", "a\\b.pdf", ".hidden", "nul.pdf", "name.", "x" * 129, ""],
)
def test_S_F6_an_unsafe_upload_name_is_refused(
    repository: JsonFileRepository, initiative: InitiativeRecord, filename: str
) -> None:
    with pytest.raises(UnsafeIdentifier):
        repository.write_upload(initiative.id, filename, b"x")


def test_S_F6_an_unsafe_upload_subfolder_is_refused(
    repository: JsonFileRepository, initiative: InitiativeRecord
) -> None:
    with pytest.raises(UnsafeIdentifier):
        repository.write_upload(initiative.id, "a.pdf", b"x", subfolder="../out")


def test_S_F6_an_upload_for_a_missing_initiative_writes_nothing(
    repository: JsonFileRepository, data_dir: Path
) -> None:
    with pytest.raises(RecordNotFound):
        repository.write_upload("ini-0000ffff", "a.pdf", b"x")
    assert not (data_dir / "initiatives" / "ini-0000ffff").exists()


# --- Deleting an initiative (HOM-11) ------------------------------------------------------------


def test_H5_delete_removes_the_initiative_its_units_records_and_uploads_and_no_other(
    repository: JsonFileRepository, data_dir: Path, initiative: InitiativeRecord
) -> None:
    other = repository.create_initiative("Synthetic other")
    repository.write_records(initiative.id, "sources", [{"id": "1A"}])
    repository.write_upload(initiative.id, "1A_guide.pdf", b"pdf bytes")
    repository.write_upload(other.id, "keep.pdf", b"keep")
    assert repository.delete_initiative(initiative.id) is None
    assert not (data_dir / "initiatives" / initiative.id).exists()
    assert [
        load.record.id
        for load in repository.list_initiatives()
        if isinstance(load, LoadedInitiative)
    ] == [other.id]
    assert (data_dir / "initiatives" / other.id / "uploads" / "keep.pdf").read_bytes() == b"keep"
    # nothing is left behind in staging either
    staging = data_dir / "staging"
    assert not staging.exists() or list(staging.iterdir()) == []


def test_H5_delete_of_an_unknown_or_unsafe_id_changes_nothing(
    repository: JsonFileRepository, initiative: InitiativeRecord
) -> None:
    with pytest.raises(RecordNotFound):
        repository.delete_initiative("ini-0000ffff")
    with pytest.raises(UnsafeIdentifier):
        repository.delete_initiative("..")
    assert repository.get_initiative(initiative.id) == initiative


def test_H5_a_delete_that_cannot_move_the_folder_removes_nothing_and_says_it_may_be_retried(
    repository: JsonFileRepository,
    data_dir: Path,
    initiative: InitiativeRecord,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository.write_upload(initiative.id, "1A_guide.pdf", b"pdf bytes")
    stored = repository.get_initiative(initiative.id)  # after the upload touched updated_at

    def held(source: Path, target: Path) -> None:
        raise PermissionError("another program has it open")

    monkeypatch.setattr(json_store, "rename_with_retries", held)
    with pytest.raises(DeleteFailed) as caught:
        repository.delete_initiative(initiative.id)
    assert caught.value.retryable is True
    assert "Nothing was removed" in str(caught.value)
    # still listed, still readable, upload intact
    assert repository.get_initiative(initiative.id) == stored
    assert (data_dir / "initiatives" / initiative.id / "uploads" / "1A_guide.pdf").is_file()


def test_H5_a_delete_whose_cleanup_is_blocked_still_removes_the_initiative_and_names_the_leftover(
    repository: JsonFileRepository,
    data_dir: Path,
    initiative: InitiativeRecord,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository.write_upload(initiative.id, "1A_guide.pdf", b"pdf bytes")
    monkeypatch.setattr(json_store, "remove_tree_with_retries", lambda path: False)
    leftover = repository.delete_initiative(initiative.id)
    # gone from every listing at once, and the caller is told what remains and where
    assert repository.list_initiatives() == []
    assert leftover is not None
    assert leftover.startswith("staging/removed-")
    assert (data_dir / leftover).is_dir()


def test_H5_removing_a_folder_makes_a_read_only_file_writable_and_succeeds(tmp_path: Path) -> None:
    folder = tmp_path / "gone"
    (folder / "inner").mkdir(parents=True)
    locked = folder / "inner" / "readonly.txt"
    locked.write_text("x", encoding="utf-8")
    locked.chmod(0o400)
    assert atomic.remove_tree_with_retries(folder) is True
    assert not folder.exists()


def test_H5_delete_inside_a_change_function_is_refused(
    repository: JsonFileRepository, initiative: InitiativeRecord
) -> None:
    def sneaky(record: InitiativeRecord) -> InitiativeRecord:
        repository.delete_initiative(record.id)
        return record

    with pytest.raises(InvalidRecord):
        repository.update_initiative(initiative.id, sneaky)
    assert repository.get_initiative(initiative.id).id == initiative.id
