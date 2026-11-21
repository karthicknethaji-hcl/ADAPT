"""Tests for reading an upload back (M5 slice 4; story D1: page images and source files are read
from the initiative's uploads folder). Same path-safety rules as write_upload and list_uploads.
Test data is synthetic."""

from pathlib import Path

import pytest

from repository.errors import RecordNotFound, RecordUnreadable, UnsafeIdentifier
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


def test_D1_an_upload_is_read_back_byte_for_byte_from_the_folder_and_a_subfolder(
    repository: JsonFileRepository, initiative: InitiativeRecord
) -> None:
    payload = bytes(range(256)) * 4
    repository.write_upload(initiative.id, "S1_guide.pdf", payload)
    repository.write_upload(initiative.id, "S1_p007.jpg", b"\xff\xd8jpeg", subfolder="pages")
    assert repository.read_upload(initiative.id, "S1_guide.pdf") == payload
    assert (
        repository.read_upload(initiative.id, "S1_p007.jpg", subfolder="pages") == b"\xff\xd8jpeg"
    )


def test_D1_a_file_in_the_wrong_folder_is_not_found(
    repository: JsonFileRepository, initiative: InitiativeRecord
) -> None:
    repository.write_upload(initiative.id, "S1_p007.jpg", b"x", subfolder="pages")
    with pytest.raises(RecordNotFound):
        repository.read_upload(initiative.id, "S1_p007.jpg")
    with pytest.raises(RecordNotFound):
        repository.read_upload(initiative.id, "S1_p008.jpg", subfolder="pages")


def test_D1_a_missing_file_or_initiative_raises_the_repositorys_own_error(
    repository: JsonFileRepository, initiative: InitiativeRecord
) -> None:
    with pytest.raises(RecordNotFound):
        repository.read_upload(initiative.id, "nothing.pdf")
    with pytest.raises(RecordNotFound):
        repository.read_upload("ini-0000ffff", "a.pdf")


@pytest.mark.parametrize(
    "filename",
    ["a b.pdf", "../x.pdf", "a/b.pdf", "a\\b.pdf", ".hidden", "nul.pdf", "name.", "x" * 129, ""],
)
def test_D1_an_unsafe_upload_name_is_refused_before_any_path_is_built(
    repository: JsonFileRepository, initiative: InitiativeRecord, filename: str
) -> None:
    with pytest.raises(UnsafeIdentifier):
        repository.read_upload(initiative.id, filename)


@pytest.mark.parametrize("subfolder", ["../out", "..", "a/b", "Pages", "con", ""])
def test_D1_an_unsafe_subfolder_is_refused_and_no_traversal_reaches_another_initiative(
    repository: JsonFileRepository, initiative: InitiativeRecord, subfolder: str
) -> None:
    with pytest.raises(UnsafeIdentifier):
        repository.read_upload(initiative.id, "a.pdf", subfolder=subfolder)


def test_D1_one_initiative_cannot_read_another_initiatives_upload(
    repository: JsonFileRepository, initiative: InitiativeRecord
) -> None:
    other = repository.create_initiative("Another")
    repository.write_upload(other.id, "secret.pdf", b"other")
    with pytest.raises(RecordNotFound):
        repository.read_upload(initiative.id, "secret.pdf")


def test_D1_a_folder_where_a_file_is_expected_is_unreadable_not_a_crash(
    repository: JsonFileRepository, data_dir: Path, initiative: InitiativeRecord
) -> None:
    (data_dir / "initiatives" / initiative.id / "uploads" / "pages").mkdir(parents=True)
    with pytest.raises(RecordUnreadable):
        repository.read_upload(initiative.id, "pages")
