"""Tests for the staging area (M2 change request, gap 9; spec 10 REF-01, REF-06; story R1).

A load is built in staging and renamed into place in one step; one loader runs at a time; orphans
are removed at startup. Test data is synthetic.
"""

import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

from repository import staging as staging_module
from repository.errors import LoaderBusy, WriteFailed
from repository.interface import LoadedInitiative
from repository.json_store import JsonFileRepository
from repository.staging import LOCK_NAME, StagingArea
from tests.backend.helpers import sequential_ids, ticking_clock

BACKEND = Path(__file__).resolve().parents[2] / "backend"


@pytest.fixture
def data_dir(tmp_path: Path) -> Path:
    return tmp_path / "data"


@pytest.fixture
def staging(data_dir: Path) -> StagingArea:
    return StagingArea(data_dir)


def _build_in(area: Path, name: str = "Synthetic reference") -> str:
    repository = JsonFileRepository(area, clock=ticking_clock(), new_id=sequential_ids())
    record = repository.create_initiative(name)
    repository.write_records(record.id, "sources", [{"id": "1A"}])
    return record.id


def _listed(data_dir: Path) -> list[str]:
    repository = JsonFileRepository(data_dir)
    return [
        load.record.id
        for load in repository.list_initiatives()
        if isinstance(load, LoadedInitiative)
    ]


def test_R1_a_build_that_is_never_installed_is_invisible_to_the_listing(
    staging: StagingArea, data_dir: Path
) -> None:
    # The crash case: the loader wrote everything and died before the rename. Home sees nothing.
    area = staging.new_area()
    _build_in(area)
    assert JsonFileRepository(data_dir).list_initiatives() == []
    assert area.parent == data_dir / "staging"


def test_R1_install_moves_the_finished_initiative_into_place_in_one_step(
    staging: StagingArea, data_dir: Path
) -> None:
    area = staging.new_area()
    initiative_id = _build_in(area)
    staging.install(area, initiative_id)
    assert _listed(data_dir) == [initiative_id]
    assert (data_dir / "initiatives" / initiative_id / "records" / "sources.json").is_file()
    assert not area.exists()  # the staging folder is cleaned up


def test_R1_install_refuses_to_overwrite_an_existing_initiative(
    staging: StagingArea, data_dir: Path
) -> None:
    first = staging.new_area()
    initiative_id = _build_in(first, "First")
    staging.install(first, initiative_id)
    second = staging.new_area()
    _build_in(second, "Second")
    with pytest.raises(WriteFailed, match="already exists"):
        staging.install(second, initiative_id)
    repository = JsonFileRepository(data_dir)
    assert repository.get_initiative(initiative_id).name == "First"


def test_R1_install_with_nothing_built_creates_nothing(
    staging: StagingArea, data_dir: Path
) -> None:
    area = staging.new_area()
    with pytest.raises(WriteFailed, match="nothing was built"):
        staging.install(area, "ini-00000001")
    assert JsonFileRepository(data_dir).list_initiatives() == []


def test_R1_install_retries_when_windows_holds_a_handle_and_then_succeeds(
    staging: StagingArea, data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    area = staging.new_area()
    initiative_id = _build_in(area)
    real_rename = Path.rename
    attempts = {"count": 0}

    def flaky(self: Path, target: Path) -> Path:
        attempts["count"] += 1
        if attempts["count"] <= 2:
            raise PermissionError("held")
        return real_rename(self, target)

    monkeypatch.setattr(Path, "rename", flaky)
    staging.install(area, initiative_id)
    assert attempts["count"] == 3
    assert _listed(data_dir) == [initiative_id]


def test_R1_install_that_keeps_failing_says_nothing_was_created_and_may_be_retried(
    staging: StagingArea, data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    area = staging.new_area()
    initiative_id = _build_in(area)

    def held(self: Path, target: Path) -> Path:
        raise PermissionError("held")

    monkeypatch.setattr(Path, "rename", held)
    with pytest.raises(WriteFailed) as caught:
        staging.install(area, initiative_id)
    assert caught.value.retryable is True
    assert "No initiative was created" in str(caught.value)
    assert JsonFileRepository(data_dir).list_initiatives() == []


def test_R1_orphaned_staging_folders_are_removed_and_the_lock_file_stays(
    staging: StagingArea, data_dir: Path
) -> None:
    crashed_load = staging.new_area()
    interrupted_delete = data_dir / "staging" / "removed-ini-00000002-abcd"
    (interrupted_delete / "uploads").mkdir(parents=True)
    (interrupted_delete / "uploads" / "x.pdf").write_bytes(b"x")
    with staging.exclusive():
        removed = staging.clear_orphans()
    assert sorted(removed) == sorted(
        [
            crashed_load.relative_to(data_dir).as_posix(),
            interrupted_delete.relative_to(data_dir).as_posix(),
        ]
    )
    remaining = sorted(entry.name for entry in (data_dir / "staging").iterdir())
    assert remaining == [LOCK_NAME]


def test_R1_a_second_loader_in_the_same_process_is_refused_and_does_nothing(
    staging: StagingArea, data_dir: Path
) -> None:
    with staging.exclusive(), pytest.raises(LoaderBusy), StagingArea(data_dir).exclusive():
        pass
    with staging.exclusive():  # released: a later start may load
        pass


def _hold_the_lock_in_another_process(data_dir: Path) -> subprocess.Popen[str]:
    program = textwrap.dedent(
        f"""
        import sys, time
        from pathlib import Path
        sys.path.insert(0, {str(BACKEND)!r})
        from repository.staging import StagingArea
        with StagingArea(Path({str(data_dir)!r})).exclusive():
            print("held", flush=True)
            time.sleep(120)
        """
    )
    return subprocess.Popen(
        [sys.executable, "-I", "-c", program],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


def test_R1_a_second_start_in_another_process_is_refused_and_a_killed_one_frees_the_lock(
    data_dir: Path,
) -> None:
    # This is the double start under reload, and the crash: the operating system releases the file
    # lock when the holding process ends, however it ends, so no stale lock can block a later start.
    holder = _hold_the_lock_in_another_process(data_dir)
    try:
        assert holder.stdout is not None
        assert holder.stdout.readline().strip() == "held"
        with pytest.raises(LoaderBusy), StagingArea(data_dir).exclusive():
            pass
    finally:
        holder.kill()
        holder.wait(timeout=30)
        for stream in (holder.stdout, holder.stderr):
            if stream is not None:
                stream.close()
    # Windows frees a killed process's lock a moment after it ends, so a start right after a crash
    # asks to wait for it. Without the wait this can fail for a few milliseconds.
    with StagingArea(data_dir).exclusive(wait_seconds=10):
        pass


class _OsThatRefusesTheFirstWrite:
    """The os module, except that writing the lock file's one byte is refused, as it is when another
    start made the file at the same instant and already holds the lock on that byte."""

    def __getattr__(self, name: str) -> object:
        return getattr(os, name)

    @staticmethod
    def write(descriptor: int, data: bytes) -> int:
        raise PermissionError(13, "the process cannot access the file")


def test_R1_a_refused_write_to_the_lock_file_is_busy_not_a_failure_and_frees_the_in_process_lock(
    staging: StagingArea, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(staging_module, "os", _OsThatRefusesTheFirstWrite())
    with pytest.raises(LoaderBusy), staging.exclusive():
        pass
    monkeypatch.undo()
    with staging.exclusive():  # the in-process lock was released: a later start can load
        pass
