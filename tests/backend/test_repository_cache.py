"""Stories: S-F6 (FND-14, FND-15), H2 and S-F2 (counts on screen equal stored data). M9 scale: the
repository gives back what an earlier read made, but never a stale answer. A read is reused only
while the file is the same (modified time, size, file index) and was written more than two seconds
ago; a write through the repository drops it; a file edited by hand is read afresh. The path check
is remembered for a few seconds and still refuses a path that leads out of the data folder.
Everything is synthetic."""

import json
import os
import time
from pathlib import Path

import pytest

from repository.errors import RecordUnreadable, UnsafeIdentifier
from repository.json_store import JsonFileRepository
from repository.models import InitiativeRecord
from repository.paths import DataLayout
from tests.backend.helpers import make_unit, sequential_ids, ticking_clock


@pytest.fixture
def repository(tmp_path: Path) -> JsonFileRepository:
    return JsonFileRepository(tmp_path / "data", clock=ticking_clock(), new_id=sequential_ids())


@pytest.fixture
def initiative(repository: JsonFileRepository) -> InitiativeRecord:
    return repository.create_initiative("Synthetic initiative")


def _age(path: Path, seconds: float = 10.0) -> None:
    """Make a file look as if it was written some time ago, so it may be reused."""
    old = time.time() - seconds
    os.utime(path, (old, old))


def _units_path(repository: JsonFileRepository, initiative_id: str, kind: str) -> Path:
    return repository._layout.units_file(initiative_id, kind)  # noqa: SLF001 (the path under test)


def test_S_F6_an_unchanged_file_is_read_once_and_the_units_come_back_the_same(
    repository: JsonFileRepository, initiative: InitiativeRecord
) -> None:
    repository.put_unit(initiative.id, make_unit(id="U-1", kind="process_step", label="One"))
    _age(_units_path(repository, initiative.id, "process_step"))
    first = repository.list_units(initiative.id, "process_step")
    second = repository.list_units(initiative.id, "process_step")
    assert [u.id for u in first] == ["U-1"] and first[0] is second[0]  # the same frozen unit
    assert first is not second  # but a new list each time: a caller may sort or filter it


def test_S_F6_a_write_through_the_repository_is_seen_at_once(
    repository: JsonFileRepository, initiative: InitiativeRecord
) -> None:
    repository.put_unit(initiative.id, make_unit(id="U-1", kind="process_step", label="One"))
    _age(_units_path(repository, initiative.id, "process_step"))
    assert [u.label for u in repository.list_units(initiative.id, "process_step")] == ["One"]
    repository.put_unit(initiative.id, make_unit(id="U-1", kind="process_step", label="Two"))
    assert [u.label for u in repository.list_units(initiative.id, "process_step")] == ["Two"]


def test_S_F2_a_file_edited_by_hand_is_read_afresh(
    repository: JsonFileRepository, initiative: InitiativeRecord
) -> None:
    repository.put_unit(initiative.id, make_unit(id="U-1", kind="process_step", label="One"))
    path = _units_path(repository, initiative.id, "process_step")
    _age(path)
    assert len(repository.list_units(initiative.id, "process_step")) == 1
    data = json.loads(path.read_text(encoding="utf-8"))
    data.append({**data[0], "id": "U-2", "label": "Two"})
    path.write_text(json.dumps(data), encoding="utf-8")  # an edit outside the repository
    _age(path, 5.0)  # a different modified time, and old enough to be kept
    assert [u.id for u in repository.list_units(initiative.id, "process_step")] == ["U-1", "U-2"]


def test_S_F6_a_file_written_a_moment_ago_is_not_reused(
    repository: JsonFileRepository, initiative: InitiativeRecord
) -> None:
    repository.put_unit(initiative.id, make_unit(id="U-1", kind="process_step", label="One"))
    first = repository.list_units(initiative.id, "process_step")
    second = repository.list_units(initiative.id, "process_step")
    assert first[0] is not second[0]  # read from disk both times: two writes in one timer tick
    assert first[0] == second[0]


def test_S_F6_a_missing_units_file_is_an_empty_list_and_is_not_remembered(
    repository: JsonFileRepository, initiative: InitiativeRecord
) -> None:
    assert repository.list_units(initiative.id, "role") == []
    repository.put_unit(initiative.id, make_unit(id="R-1", kind="role", label="Role"))
    assert [u.id for u in repository.list_units(initiative.id, "role")] == ["R-1"]


def test_S_F6_the_initiative_record_is_reused_until_it_is_saved(
    repository: JsonFileRepository, initiative: InitiativeRecord
) -> None:
    _age(repository._layout.initiative_file(initiative.id))  # noqa: SLF001
    first = repository.get_initiative(initiative.id)
    assert repository.get_initiative(initiative.id) is first
    saved = repository.save_initiative(first.model_copy(update={"name": "Renamed"}))
    assert repository.get_initiative(initiative.id).name == "Renamed"
    assert saved.name == "Renamed"


def test_S_F6_a_record_whose_id_does_not_match_its_folder_is_refused_every_time(
    repository: JsonFileRepository, initiative: InitiativeRecord
) -> None:
    path = repository._layout.initiative_file(initiative.id)  # noqa: SLF001
    data = json.loads(path.read_text(encoding="utf-8"))
    data["id"] = "ini-0000beef"
    path.write_text(json.dumps(data), encoding="utf-8")
    _age(path)
    for _ in range(2):
        with pytest.raises(RecordUnreadable):
            repository.get_initiative(initiative.id)


def test_S_F6_a_second_repository_on_the_same_folder_sees_the_first_ones_write(
    tmp_path: Path, repository: JsonFileRepository, initiative: InitiativeRecord
) -> None:
    other = JsonFileRepository(tmp_path / "data", clock=ticking_clock())
    repository.put_unit(initiative.id, make_unit(id="U-1", kind="process_step", label="One"))
    _age(_units_path(repository, initiative.id, "process_step"))
    assert [u.label for u in other.list_units(initiative.id, "process_step")] == ["One"]
    repository.put_unit(initiative.id, make_unit(id="U-1", kind="process_step", label="Two"))
    _age(_units_path(repository, initiative.id, "process_step"))
    assert [u.label for u in other.list_units(initiative.id, "process_step")] == ["Two"]


def test_S_F6_the_path_check_is_remembered_and_a_path_that_leads_out_is_still_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    layout = DataLayout(tmp_path / "data")
    (tmp_path / "data").mkdir()
    inside = layout.root / "initiatives" / "ini-00000001"
    calls = {"n": 0}
    real = Path.resolve

    def counting(self: Path, strict: bool = False) -> Path:
        calls["n"] += 1
        return real(self, strict=strict)

    monkeypatch.setattr(Path, "resolve", counting)
    first = layout._inside(inside)  # noqa: SLF001
    after_first = calls["n"]
    assert layout._inside(inside) == first  # noqa: SLF001
    assert calls["n"] == after_first  # the second answer came from memory
    with pytest.raises(UnsafeIdentifier):
        layout._inside(layout.root.parent / "elsewhere")  # noqa: SLF001
    with pytest.raises(UnsafeIdentifier):  # a refusal is not remembered as an answer
        layout._inside(layout.root.parent / "elsewhere")  # noqa: SLF001
