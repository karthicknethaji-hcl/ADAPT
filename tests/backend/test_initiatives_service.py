"""Tests for the initiatives service behind Home (spec 03 HOM-03 to HOM-13; stories H2, H3, H5, H6;
M2 change request). The reference initiative is loaded from the synthetic file; the others are made
through the repository. Test data is synthetic."""

import json
from collections.abc import Callable
from pathlib import Path

import pytest

from app.services import initiatives as service_module
from app.services.initiatives import (
    INDEX_NAME,
    INDEX_VERSION,
    InitiativeProtected,
    InitiativeService,
    NameRefused,
)
from loaders.reference_loader import ReferenceLoader
from loaders.reference_manifest import INITIATIVE_ID
from repository.errors import RecordNotFound, WriteFailed
from repository.json_store import JsonFileRepository
from repository.models import InitiativeRecord
from tests.backend.helpers import make_unit, sequential_ids, ticking_clock
from tests.backend.reference_fixture import write_demo_folder


@pytest.fixture
def data_dir(tmp_path: Path) -> Path:
    return tmp_path / "data"


@pytest.fixture
def repository(data_dir: Path) -> JsonFileRepository:
    return JsonFileRepository(data_dir, clock=ticking_clock(), new_id=sequential_ids())


@pytest.fixture
def service(repository: JsonFileRepository) -> InitiativeService:
    return InitiativeService(repository)


def _load_reference(data_dir: Path, tmp_path: Path) -> None:
    folder, manifest = write_demo_folder(tmp_path / "demo")
    ReferenceLoader(data_dir, folder, manifest=manifest, clock=ticking_clock()).ensure()


def _evidence(repository: JsonFileRepository, initiative_id: str) -> None:
    repository.put_unit(
        initiative_id,
        make_unit(id="EU-1", kind="evidence_unit"),
    )


# --- H6: the reference initiative on Home -------------------------------------------------------


def test_H6_the_reference_initiative_shows_the_values_derived_from_its_loaded_data(
    data_dir: Path, tmp_path: Path, service: InitiativeService
) -> None:
    _load_reference(data_dir, tmp_path)
    listing = service.listing()
    assert listing.unreadable == [] and len(listing.entries) == 1
    entry = listing.entries[0]
    assert entry.id == INITIATIVE_ID and entry.name == "SWIFT PTW"
    assert entry.badge == "reference" and entry.protected is True
    assert entry.industry == "Manufacturing"
    assert entry.has_map is True
    # the capabilities are the stored map's nodes at levels 1 to 4, not its root
    stored = JsonFileRepository(data_dir).read_records(INITIATIVE_ID, "capability_nodes")
    assert isinstance(stored, list)
    expected = sum(
        1 for node in stored if isinstance(node, dict) and node.get("lv") in (1, 2, 3, 4)
    )
    assert entry.capabilities == expected and expected > 0
    assert entry.phases == ["supplied", "current", "todo", "todo", "todo"]
    assert entry.open_items == 3  # the synthetic file has 2 differences and 1 not-supplied item
    assert (
        entry.deliverables is not None
    )  # counted from recorded artefacts (M8); see test_deliverables_rows
    assert entry.next == "Confirm the baseline" and entry.attention == "Confirm the baseline"
    assert entry.load is not None and entry.load.state == "loaded" and entry.load.problems == []


def test_H6_a_reference_initiative_that_was_not_fully_loaded_says_so_and_lists_the_difference(
    data_dir: Path, tmp_path: Path, service: InitiativeService
) -> None:
    folder, manifest = write_demo_folder(tmp_path / "demo", with_source_files=False)
    ReferenceLoader(data_dir, folder, manifest=manifest, clock=ticking_clock()).ensure()
    entry = service.listing().entries[0]
    assert entry.load is not None and entry.load.state == "incomplete"
    assert any("not found" in problem for problem in entry.load.problems)


def test_HOM06_capabilities_count_only_levels_one_to_four_and_a_root_alone_is_a_recorded_zero(
    repository: JsonFileRepository, service: InitiativeService
) -> None:
    record = repository.create_initiative("Synthetic map")
    repository.write_records(
        record.id,
        "capability_nodes",
        [
            {"id": "ROOT", "lv": 0, "p": None},
            {"id": "C1", "lv": 1, "p": "ROOT"},
            {"id": "C2", "lv": 2, "p": "C1"},
            {"id": "C4", "lv": 4, "p": "C2"},
            {"id": "ODD", "p": "C1"},  # no readable level: not counted
        ],
    )
    assert service.entry(record.id).capabilities == 3
    repository.write_records(record.id, "capability_nodes", [{"id": "ROOT", "lv": 0, "p": None}])
    assert service.entry(record.id).capabilities == 0  # a map with only its root: a recorded zero


# --- H2: counts and blanks ----------------------------------------------------------------------


def test_H2_a_new_initiative_has_no_recorded_open_items_deliverables_or_industry(
    repository: JsonFileRepository, service: InitiativeService
) -> None:
    record = repository.create_initiative("Synthetic new initiative")
    entry = service.entry(record.id)
    assert entry.open_items is None and entry.deliverables == 0 and entry.industry is None
    assert entry.capabilities is None  # no map is stored, so there is nothing to count
    assert entry.has_map is False  # opening it goes to the form, not Overview (HOM-09)
    assert entry.phases == ["current", "todo", "todo", "todo", "todo"]
    assert entry.next == "Generate the capability map" and entry.attention is None
    assert entry.badge is None and entry.protected is False and entry.load is None


def test_H2_an_initiative_in_discover_with_no_open_items_shows_a_recorded_zero(
    repository: JsonFileRepository, service: InitiativeService
) -> None:
    record = repository.create_initiative("Synthetic discover initiative")
    _evidence(repository, record.id)
    entry = service.entry(record.id)
    assert entry.phases[1] == "current" and entry.open_items == 0


def test_FND14_the_listing_is_in_id_order_and_holds_every_readable_initiative(
    repository: JsonFileRepository, service: InitiativeService
) -> None:
    ids = [repository.create_initiative(f"Synthetic {number}").id for number in (3, 1, 2)]
    assert [entry.id for entry in service.listing().entries] == sorted(ids)


def test_H3_an_initiative_deleted_while_the_list_is_being_built_is_left_out_not_an_error(
    repository: JsonFileRepository,
    service: InitiativeService,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    keep = repository.create_initiative("Synthetic kept")
    gone = repository.create_initiative("Synthetic deleted meanwhile")
    real = JsonFileRepository.list_uploads

    def vanishing(
        self: JsonFileRepository, initiative_id: str, *, subfolder: str | None = None
    ) -> list[str]:
        if initiative_id == gone.id:
            raise RecordNotFound("initiative", initiative_id)
        return real(self, initiative_id, subfolder=subfolder)

    monkeypatch.setattr(JsonFileRepository, "list_uploads", vanishing)
    listing = service.listing()
    assert [entry.id for entry in listing.entries] == [keep.id]
    assert listing.unreadable == []


# --- Partial state: one bad initiative does not hide the others ---------------------------------


def test_spec03_an_initiative_whose_files_cannot_be_read_is_listed_apart_and_the_others_still_load(
    data_dir: Path, repository: JsonFileRepository, service: InitiativeService
) -> None:
    good = repository.create_initiative("Synthetic good")
    bad = repository.create_initiative("Synthetic bad")
    _evidence(repository, bad.id)
    units = data_dir / "initiatives" / bad.id / "units" / "evidence_unit.json"
    units.write_text("{ not json", encoding="utf-8")
    broken_header = data_dir / "initiatives" / "ini-0000ffff"
    broken_header.mkdir(parents=True)
    (broken_header / "initiative.json").write_text("[]", encoding="utf-8")
    listing = service.listing()
    assert [entry.id for entry in listing.entries] == [good.id]
    reasons = {item.folder: item.reason for item in listing.unreadable}
    assert set(reasons) == {bad.id, "ini-0000ffff"}
    assert "evidence_unit.json" in next(i.path for i in listing.unreadable if i.folder == bad.id)


# --- The index ----------------------------------------------------------------------------------


def _index_file(data_dir: Path) -> Path:
    return data_dir / "cache" / f"{INDEX_NAME}.json"


def test_spec03_the_index_is_written_and_used_while_an_initiative_has_not_changed(
    repository: JsonFileRepository,
    service: InitiativeService,
    data_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    record = repository.create_initiative("Synthetic cached")
    built: list[str] = []
    original = service_module.InitiativeService._build

    def counting(self: InitiativeService, record: InitiativeRecord):  # type: ignore[no-untyped-def]
        built.append(record.id)
        return original(self, record)

    monkeypatch.setattr(service_module.InitiativeService, "_build", counting)
    first = service.listing()
    assert _index_file(data_dir).is_file() and built == [record.id]
    second = service.listing()
    assert built == [record.id]  # not rebuilt: it came from the index
    assert second.entries == first.entries


def test_spec03_a_change_to_the_initiative_makes_its_index_entry_stale_and_it_is_rebuilt(
    repository: JsonFileRepository, service: InitiativeService
) -> None:
    record = repository.create_initiative("Synthetic changing")
    assert service.listing().entries[0].open_items is None
    _evidence(repository, record.id)  # reaching Discover changes the count
    assert service.listing().entries[0].open_items == 0


def test_spec03_a_unit_file_damaged_by_hand_shows_as_unreadable_not_hidden_by_the_index(
    repository: JsonFileRepository, service: InitiativeService, data_dir: Path
) -> None:
    record = repository.create_initiative("Synthetic hand edit")
    _evidence(repository, record.id)
    assert len(service.listing().entries) == 1  # now it is in the index
    units_file = data_dir / "initiatives" / record.id / "units" / "evidence_unit.json"
    units_file.write_text("{ damaged by hand, and longer than the file was", encoding="utf-8")
    listing = service.listing()  # updated_at did not move; the change marker did
    assert listing.entries == []
    assert [item.folder for item in listing.unreadable] == [record.id]


@pytest.mark.parametrize(
    "damage",
    [
        lambda path: path.unlink(),
        lambda path: path.write_text("{ not json", encoding="utf-8"),
        lambda path: path.write_text('{"version": 99, "entries": {}}', encoding="utf-8"),
        lambda path: path.write_text('{"version": 1, "entries": {"x": 5}}', encoding="utf-8"),
    ],
    ids=["missing", "not json", "other version", "wrong shape"],
)
def test_spec03_a_missing_unreadable_or_foreign_index_is_rebuilt_and_loses_nothing(
    repository: JsonFileRepository,
    service: InitiativeService,
    data_dir: Path,
    damage: Callable[[Path], object],
) -> None:
    repository.create_initiative("Synthetic survivor")
    before = service.listing()
    damage(_index_file(data_dir))
    after = InitiativeService(repository).listing()
    assert after.entries == before.entries
    assert json.loads(_index_file(data_dir).read_text(encoding="utf-8"))["version"] == INDEX_VERSION


def test_spec03_an_index_that_cannot_be_written_does_not_stop_home(
    repository: JsonFileRepository,
    service: InitiativeService,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository.create_initiative("Synthetic no cache")

    def refuse(name: str, data: object) -> None:
        raise WriteFailed("cache/home_index.json", "disk full", retryable=True)

    monkeypatch.setattr(repository, "write_cache", refuse)
    assert len(service.listing().entries) == 1


# --- H5: rename -----------------------------------------------------------------------------------


def test_H5_rename_saves_the_new_name_and_moves_the_updated_time(
    repository: JsonFileRepository, service: InitiativeService
) -> None:
    record = repository.create_initiative("Synthetic old name")
    entry = service.rename(record.id, "  Synthetic new name  ")
    assert entry.name == "Synthetic new name"
    stored = repository.get_initiative(record.id)
    assert stored.name == "Synthetic new name" and stored.updated_at > record.updated_at
    assert service.listing().entries[0].name == "Synthetic new name"


@pytest.mark.parametrize(
    "name",
    ["", "   ", "x" * 121, "two\nlines", "tab\there"],
    ids=["empty", "blank", "long", "newline", "tab"],
)
def test_H5_a_refused_name_leaves_the_name_unchanged_and_says_why(
    repository: JsonFileRepository, service: InitiativeService, name: str
) -> None:
    record = repository.create_initiative("Synthetic keep me")
    with pytest.raises(NameRefused) as caught:
        service.rename(record.id, name)
    assert "was not changed" in str(caught.value)
    assert repository.get_initiative(record.id) == record


def test_H6_the_reference_initiative_cannot_be_renamed_and_nothing_is_written(
    data_dir: Path, tmp_path: Path, repository: JsonFileRepository, service: InitiativeService
) -> None:
    _load_reference(data_dir, tmp_path)
    before = repository.get_initiative(INITIATIVE_ID)
    with pytest.raises(InitiativeProtected, match="cannot be renamed or deleted"):
        service.rename(INITIATIVE_ID, "Another name")
    assert repository.get_initiative(INITIATIVE_ID) == before  # not even updated_at moved


def test_H5_renaming_an_unknown_initiative_is_not_found(service: InitiativeService) -> None:
    with pytest.raises(RecordNotFound):
        service.rename("ini-0000ffff", "Name")


def test_H5_a_synthetic_initiative_can_be_renamed_and_carries_the_synthetic_badge(
    repository: JsonFileRepository, service: InitiativeService
) -> None:
    record = repository.create_initiative("Synthetic one")
    repository.update_initiative(record.id, lambda r: r.model_copy(update={"synthetic": True}))
    entry = service.entry(record.id)
    assert entry.badge == "synthetic" and entry.protected is False
    assert service.rename(record.id, "Synthetic renamed").badge == "synthetic"


# --- H5: delete -----------------------------------------------------------------------------------


def test_H5_delete_removes_the_initiative_its_files_and_its_index_entry(
    repository: JsonFileRepository, service: InitiativeService, data_dir: Path
) -> None:
    record = repository.create_initiative("Synthetic doomed")
    repository.write_upload(record.id, "1A_guide.pdf", b"bytes")
    other = repository.create_initiative("Synthetic kept")
    assert len(service.listing().entries) == 2
    assert service.delete(record.id) is None
    assert [entry.id for entry in service.listing().entries] == [other.id]
    assert not (data_dir / "initiatives" / record.id).exists()
    index = json.loads(_index_file(data_dir).read_text(encoding="utf-8"))
    assert list(index["entries"]) == [other.id]


def test_H6_the_reference_initiative_cannot_be_deleted_and_stays_intact(
    data_dir: Path, tmp_path: Path, repository: JsonFileRepository, service: InitiativeService
) -> None:
    _load_reference(data_dir, tmp_path)
    with pytest.raises(InitiativeProtected, match="cannot be renamed or deleted"):
        service.delete(INITIATIVE_ID)
    assert repository.get_initiative(INITIATIVE_ID).reference is True
    assert len(repository.list_uploads(INITIATIVE_ID)) == 8


def test_H5_deleting_an_unknown_initiative_is_not_found(service: InitiativeService) -> None:
    with pytest.raises(RecordNotFound):
        service.delete("ini-0000ffff")
