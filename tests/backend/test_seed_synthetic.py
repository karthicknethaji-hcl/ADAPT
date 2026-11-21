"""The two behaviours of the dev-only synthetic script that the gate keeps (M2 change request,
ruling H): it refuses to write into the app's data folder, and every initiative it writes is
badged Synthetic and never Reference run. Nothing else about the script is tested here.
Synthetic data only."""

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

from app.services.initiatives import InitiativeService
from repository.json_store import JsonFileRepository
from tests.backend.helpers import ticking_clock

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "dev" / "seed_synthetic_initiatives.py"


def _script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("seed_synthetic_initiatives", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["seed_synthetic_initiatives"] = module
    spec.loader.exec_module(module)
    return module


seed_script = _script()


# --- 1. It refuses to write into the app's data folder ------------------------------------------


def test_ruling_H_the_script_refuses_the_data_folder_and_anything_inside_it(tmp_path: Path) -> None:
    data = tmp_path / "data"
    for target in (data, data / "initiatives", data / "initiatives" / "ini-00000001" / "units"):
        with pytest.raises(seed_script.SeedRefused) as caught:
            seed_script.check_target(target, [data])
        assert "Nothing was written" in str(caught.value)


def test_ruling_H_the_script_refuses_the_repositorys_own_data_folder_by_default() -> None:
    repo_data = seed_script.REPO_ROOT / "data"
    assert repo_data in seed_script.protected_folders({})
    with pytest.raises(seed_script.SeedRefused):
        seed_script.check_target(repo_data, seed_script.protected_folders({}))
    with pytest.raises(seed_script.SeedRefused):
        seed_script.check_target(repo_data / "initiatives", seed_script.protected_folders({}))


def test_ruling_H_the_script_refuses_the_folder_DATA_DIR_names(tmp_path: Path) -> None:
    configured = tmp_path / "somewhere" / "real-data"
    protected = seed_script.protected_folders({"DATA_DIR": str(configured)})
    assert configured in protected
    with pytest.raises(seed_script.SeedRefused):
        seed_script.check_target(configured, protected)
    with pytest.raises(seed_script.SeedRefused):
        seed_script.check_target(configured / "initiatives", protected)


def test_ruling_H_a_relative_DATA_DIR_is_read_against_the_repository_root() -> None:
    protected = seed_script.protected_folders({"DATA_DIR": "my-data"})
    assert seed_script.REPO_ROOT / "my-data" in protected


def test_ruling_H_a_path_that_climbs_back_into_data_is_still_refused(tmp_path: Path) -> None:
    data = tmp_path / "data"
    sneaky = tmp_path / "elsewhere" / ".." / "data" / "initiatives"
    with pytest.raises(seed_script.SeedRefused):
        seed_script.check_target(sneaky, [data])


def test_ruling_H_a_separate_folder_is_accepted(tmp_path: Path) -> None:
    data = tmp_path / "data"
    target = tmp_path / "demo-data"
    assert seed_script.check_target(target, [data]) == target.resolve()
    # a sibling whose name only starts like the data folder is not inside it
    assert (
        seed_script.check_target(tmp_path / "data-demo", [data])
        == (tmp_path / "data-demo").resolve()
    )


def test_ruling_H_main_refuses_with_a_message_and_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    data = tmp_path / "data"
    monkeypatch.setenv("DATA_DIR", str(data))
    assert seed_script.main(["--target", str(data)], env_file=tmp_path / "no.env") == 2
    assert "Nothing was written" in capsys.readouterr().err
    assert not data.exists()


def test_ruling_H_main_refuses_the_folder_only_the_env_file_names(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """DATA_DIR is normally set in .env, not in the shell: the guard must still see it."""
    monkeypatch.delenv("DATA_DIR", raising=False)
    real = tmp_path / "real-data"
    env_file = tmp_path / "test.env"
    env_file.write_text(f"DATA_DIR={real}\n", encoding="utf-8")
    for target in (real, real / "initiatives"):
        assert seed_script.main(["--target", str(target)], env_file=env_file) == 2
        assert "Nothing was written" in capsys.readouterr().err
        assert not real.exists()


def test_ruling_H_main_writes_to_a_separate_folder_when_the_env_file_names_another(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("DATA_DIR", raising=False)
    env_file = tmp_path / "test.env"
    env_file.write_text(f"DATA_DIR={tmp_path / 'real-data'}\n", encoding="utf-8")
    demo = tmp_path / "demo-data"
    assert seed_script.main(["--target", str(demo), "--count", "1"], env_file=env_file) == 0
    assert len(JsonFileRepository(demo).list_initiatives()) == 1
    assert not (tmp_path / "real-data").exists()


def test_ruling_H_main_refuses_when_the_apps_data_folder_cannot_be_worked_out(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The gate forbids reading the real .env, so the default env file is a refusal: a guess could
    write into real data."""
    demo = tmp_path / "demo-data"
    assert seed_script.main(["--target", str(demo)]) == 2
    assert "Nothing was written" in capsys.readouterr().err
    assert not demo.exists()


# --- 2. Every synthetic initiative is badged Synthetic, never Reference run ---------------------


def test_ruling_H_every_initiative_the_script_writes_is_synthetic_and_none_is_the_reference(
    tmp_path: Path,
) -> None:
    ids = seed_script.seed(tmp_path / "demo", 3, ticking_clock())
    repository = JsonFileRepository(tmp_path / "demo")
    records = [repository.get_initiative(initiative_id) for initiative_id in ids]
    assert len(records) == 3
    assert all(record.synthetic is True and record.reference is False for record in records)


def test_ruling_H_home_badges_every_one_of_them_Synthetic_and_never_Reference_run(
    tmp_path: Path,
) -> None:
    seed_script.seed(tmp_path / "demo", 3, ticking_clock())
    listing = InitiativeService(JsonFileRepository(tmp_path / "demo")).listing()
    assert listing.unreadable == [] and len(listing.entries) == 3
    assert [entry.badge for entry in listing.entries] == ["synthetic"] * 3
    assert not any(entry.protected for entry in listing.entries)  # they can be renamed and deleted


def test_ruling_H_a_record_cannot_be_both_synthetic_and_reference(tmp_path: Path) -> None:
    from repository.errors import InvalidRecord

    ids = seed_script.seed(tmp_path / "demo", 1, ticking_clock())
    repository = JsonFileRepository(tmp_path / "demo")
    with pytest.raises(InvalidRecord):
        repository.update_initiative(ids[0], lambda r: r.model_copy(update={"reference": True}))
    assert repository.get_initiative(ids[0]).reference is False
