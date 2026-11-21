"""Path safety for the repository. Story: S-F6 (FND-14, FND-15). Condition 5 of the M1 approval.

Identifiers become folder and file names, so every one is checked before a path is built, and every
built path must stay inside the data folder.
"""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from app.config import REPO_ROOT
from repository.errors import UnsafeIdentifier
from repository.json_store import JsonFileRepository
from repository.paths import (
    DataLayout,
    check_initiative_id,
    check_kind,
    check_unit_id,
    is_reserved_name,
    kind_problem,
    plain,
)
from tests.backend.helpers import link_directory

UNSAFE_INITIATIVE_IDS: list[object] = [
    "",
    "..",
    "../x",
    "ini-a1b2c3d4/..",
    "ini-a1b2c3d4/x",
    "ini-a1b2c3d4\\x",
    "ini-A1B2C3D4",  # uppercase would collide on a case-folding file system
    "ini-a1b2c3d",
    "ini-a1b2c3d45",
    "ini-a1b2c3d4 ",
    " ini-a1b2c3d4",
    "ini-a1b2c3d4\n",
    "ini-a1b2c3d4\x00",
    "ini-a1b2c3d4:stream",
    "ini-ａ１b2c3d4",  # fullwidth lookalikes
    "C:evil",
    "con",
    "nul",
    123,
    None,
]

UNSAFE_KINDS: list[object] = [
    "",
    "..",
    "../x",
    "a/b",
    "a\\b",
    "C:evil",
    "con",
    "CON",
    "Con",
    "nul",
    "aux",
    "prn",
    "com0",
    "com1",
    "com9",
    "lpt0",
    "lpt9",
    "nul.json",
    "step.",
    "step ",
    " step",
    "Step",
    "1step",
    "a" * 65,
    "ｃｏｎ",  # fullwidth "con"
    "con\x00",
    "step:stream",
    7,
    None,
]


@pytest.mark.parametrize("value", ["ini-a1b2c3d4", "ini-00000000", "ini-ffffffff"])
def test_FND14_a_well_formed_initiative_id_is_accepted(value: str) -> None:
    assert check_initiative_id(value) == value


@pytest.mark.parametrize("value", UNSAFE_INITIATIVE_IDS)
def test_FND14_an_unsafe_initiative_id_is_refused_without_echoing_it(value: object) -> None:
    with pytest.raises(UnsafeIdentifier) as caught:
        check_initiative_id(value)
    if isinstance(value, str) and value:
        assert value not in str(caught.value)
    assert "Nothing was read or written" in str(caught.value)


@pytest.mark.parametrize("value", ["process_step", "step", "raci_cell", "a", "x" * 64, "req_01"])
def test_FND14_a_well_formed_kind_is_accepted(value: str) -> None:
    assert check_kind(value) == value


@pytest.mark.parametrize("value", UNSAFE_KINDS)
def test_FND14_an_unsafe_kind_is_refused(value: object) -> None:
    with pytest.raises(UnsafeIdentifier):
        check_kind(value)


@pytest.mark.parametrize(
    "name",
    ["con", "prn", "aux", "nul", *[f"com{n}" for n in range(10)], *[f"lpt{n}" for n in range(10)]],
)
def test_FND14_every_reserved_device_name_is_refused_for_the_reason_that_it_is_reserved(
    name: str,
) -> None:
    # These all fit the slug pattern, so only the explicit list stops them.
    assert is_reserved_name(name)
    assert is_reserved_name(name.upper())
    assert is_reserved_name(f"{name}.json")
    assert is_reserved_name(f"{name}. ")
    problem = kind_problem(name)
    assert problem is not None
    assert "reserved" in problem


@pytest.mark.parametrize("name", ["console", "auxiliary", "com", "com10", "lpt", "nulls", "step"])
def test_FND14_names_that_only_resemble_a_reserved_name_are_allowed(name: str) -> None:
    assert not is_reserved_name(name)
    assert kind_problem(name) is None


@pytest.mark.parametrize("value", ["STEP-0001", "REQ-001", "SD-01", "DF-01", "QA#12", "1.2.3"])
def test_FND14_the_unit_ids_the_specs_use_are_accepted(value: str) -> None:
    assert check_unit_id(value) == value


@pytest.mark.parametrize(
    "value", ["", "a/b", "a\\b", "a b", "a\nb", "a\x00b", "-x", "#x", ".x", "x" * 129, None, 3]
)
def test_FND14_an_unsafe_unit_id_is_refused(value: object) -> None:
    with pytest.raises(UnsafeIdentifier):
        check_unit_id(value)


def test_FND14_built_paths_follow_the_storage_layout_inside_the_data_folder(
    tmp_path: Path,
) -> None:
    layout = DataLayout(tmp_path / "data")
    root = (tmp_path / "data").resolve()
    assert layout.initiative_file("ini-a1b2c3d4") == root / "initiatives" / "ini-a1b2c3d4" / (
        "initiative.json"
    )
    assert layout.units_file("ini-a1b2c3d4", "process_step") == (
        root / "initiatives" / "ini-a1b2c3d4" / "units" / "process_step.json"
    )


def test_FND14_messages_show_paths_relative_to_the_data_folder_never_the_full_path(
    tmp_path: Path,
) -> None:
    layout = DataLayout(tmp_path / "data")
    shown = layout.display(layout.initiative_file("ini-a1b2c3d4"))
    assert shown == "initiatives/ini-a1b2c3d4/initiative.json"
    assert str(tmp_path) not in shown


def test_FND14_a_junction_inside_the_data_folder_cannot_lead_outside_it(tmp_path: Path) -> None:
    data = tmp_path / "data"
    outside = tmp_path / "outside"
    (data / "initiatives").mkdir(parents=True)
    outside.mkdir()
    if not link_directory(data / "initiatives" / "ini-aaaaaaaa", outside):
        pytest.skip("this machine would not create a directory junction or symbolic link")
    layout = DataLayout(data)
    with pytest.raises(UnsafeIdentifier) as caught:
        layout.initiative_file("ini-aaaaaaaa")
    assert "outside the data folder" in str(caught.value)
    with pytest.raises(UnsafeIdentifier):
        JsonFileRepository(data).get_initiative("ini-aaaaaaaa")
    assert list(outside.iterdir()) == []


def test_FND14_the_repository_refuses_unsafe_ids_before_touching_the_disk(tmp_path: Path) -> None:
    repository = JsonFileRepository(tmp_path / "data")
    with pytest.raises(UnsafeIdentifier):
        repository.get_initiative("../../etc")
    with pytest.raises(UnsafeIdentifier):
        repository.list_units("ini-a1b2c3d4", "con")
    with pytest.raises(UnsafeIdentifier):
        repository.get_unit("ini-a1b2c3d4", "process_step", "a/b")
    assert not (tmp_path / "data").exists()


def _git_ignores(path: str) -> bool:
    if shutil.which("git") is None:
        pytest.skip("git is not on the PATH, so ignore rules cannot be checked")
    result = subprocess.run(
        ["git", "-c", "core.excludesFile=", "check-ignore", "-q", path],
        cwd=REPO_ROOT,
        check=False,
    )
    if result.returncode not in (0, 1):
        pytest.skip("this folder is not a git repository, so ignore rules cannot be checked")
    return result.returncode == 0


@pytest.mark.parametrize(
    "path",
    [
        "data/initiatives/ini-aaaaaaaa/initiative.json",
        "data/logs/llm_calls.jsonl",
        "engagements/basf-ptw/anything.json",
    ],
)
def test_FND14_the_data_and_engagement_folders_are_git_ignored(path: str) -> None:
    assert _git_ignores(path)


@pytest.mark.parametrize(
    "path", ["tests/data/fixture.json", "backend/app/data/x.py", "frontend/src/data/x.ts"]
)
def test_FND14_a_folder_that_only_happens_to_be_called_data_is_not_ignored(path: str) -> None:
    # The ignore rule is anchored to the root /data/, so synthetic fixtures can be committed.
    assert not _git_ignores(path)


@pytest.mark.skipif(sys.platform != "win32", reason="the extended-length prefix is a Windows form")
def test_FND14_the_windows_extended_prefix_is_dropped_so_two_spellings_compare_equal() -> None:
    from pathlib import Path as P

    assert plain(P("\\\\?\\C:\\a\\b")) == P("C:\\a\\b")
    assert plain(P("C:\\a\\b")) == P("C:\\a\\b")


@pytest.mark.skipif(sys.platform != "win32", reason="the extended-length prefix is a Windows form")
def test_FND14_an_extended_unc_path_becomes_an_ordinary_unc_path() -> None:
    # A data folder on a share used to keep the prefix and get a spurious "outside the data folder".
    from pathlib import Path as P

    assert plain(P("\\\\?\\UNC\\host\\share\\data")) == P("\\\\host\\share\\data")


@pytest.mark.skipif(sys.platform != "win32", reason="the extended-length prefix is a Windows form")
@pytest.mark.parametrize(
    "extended",
    [
        "\\\\?\\Volume{01234567-89ab-cdef-0123-456789abcdef}\\data",
        "\\\\?\\GLOBALROOT\\Device\\HarddiskVolume1\\data",
        "\\\\?\\pipe\\name",
    ],
)
def test_FND14_an_extended_form_with_no_drive_letter_is_left_alone_not_made_relative(
    extended: str,
) -> None:
    # Stripping the prefix would have turned these into a relative path like Volume{...}\data.
    from pathlib import Path as P

    assert str(plain(P(extended))).startswith("\\\\?\\")
