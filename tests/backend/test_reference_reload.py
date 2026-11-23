"""Stories: R1, R3 and R4 (REF-01, REF-02, REF-06, REF-09; M9 rehearsal of Path B). A reference file
that is not the recorded one stops the load with nothing left behind, not a half-made initiative;
and deleting only the reference initiative's folder and starting again loads it again with the same
counts while another initiative in the same data folder is left as it was. Synthetic file only."""

import shutil
from pathlib import Path

import pytest

from loaders.errors import ReferenceFileChanged
from loaders.reference_loader import ReferenceLoader
from loaders.reference_manifest import INITIATIVE_ID, Manifest
from repository.json_store import JsonFileRepository
from tests.backend.helpers import ticking_clock
from tests.backend.reference_fixture import write_demo_folder


@pytest.fixture
def demo(tmp_path: Path) -> tuple[Path, Manifest]:
    return write_demo_folder(tmp_path / "demo")


def _loader(data_dir: Path, folder: Path, manifest: Manifest) -> ReferenceLoader:
    return ReferenceLoader(data_dir, folder, manifest=manifest, clock=ticking_clock())


def test_R1_REF02_a_changed_file_stops_the_load_and_leaves_no_initiative_behind(
    tmp_path: Path, demo: tuple[Path, Manifest]
) -> None:
    folder, manifest = demo
    path = folder / manifest.file_name
    path.write_bytes(path.read_bytes() + b" ")
    data = tmp_path / "data"
    with pytest.raises(ReferenceFileChanged):
        _loader(data, folder, manifest).ensure()
    initiatives = data / "initiatives"
    assert not initiatives.exists() or [p.name for p in initiatives.iterdir()] == []
    assert JsonFileRepository(data).list_initiatives() == []  # nothing for Home to show


def test_R4_REF09_deleting_only_the_reference_folder_and_restarting_loads_it_again(
    tmp_path: Path, demo: tuple[Path, Manifest]
) -> None:
    folder, manifest = demo
    data = tmp_path / "data"
    first = _loader(data, folder, manifest).ensure()
    assert first.created is True and first.state == "loaded"
    repository = JsonFileRepository(data)
    before_units = len(repository.list_units(INITIATIVE_ID, "process_step"))

    other = data / "initiatives" / "ini-0000beef"
    other.mkdir(parents=True)
    (other / "initiative.json").write_text("{}", encoding="utf-8")

    shutil.rmtree(data / "initiatives" / INITIATIVE_ID)  # the runbook: delete only this folder
    again = _loader(data, folder, manifest).ensure()
    assert again.created is True and again.state == "loaded"
    assert [c.actual for c in again.checks] == [c.actual for c in first.checks]
    assert len(repository.list_units(INITIATIVE_ID, "process_step")) == before_units
    assert (other / "initiative.json").read_text(encoding="utf-8") == "{}"  # untouched


def test_R4_a_second_start_with_the_initiative_present_does_nothing(
    tmp_path: Path, demo: tuple[Path, Manifest]
) -> None:
    folder, manifest = demo
    data = tmp_path / "data"
    _loader(data, folder, manifest).ensure()
    again = _loader(data, folder, manifest).ensure()
    assert again.created is False and again.state == "loaded"
