"""Tests for the reference load's status, which the screen reads (spec 10 section 5.5; story R1).
Synthetic file only."""

import logging
from contextlib import ExitStack
from pathlib import Path

import pytest

from loaders.reference_loader import ProgressCallback, ReferenceLoader
from loaders.reference_manifest import Manifest
from loaders.reference_status import (
    BUSY_GAVE_UP_MESSAGE,
    UNEXPECTED_MESSAGE,
    StatusHolder,
    run_reference_load,
    start_reference_load,
)
from repository.staging import StagingArea
from tests.backend.helpers import ticking_clock
from tests.backend.reference_fixture import write_demo_folder


def _maker(data_dir: Path, demo: Path, manifest: Manifest):  # type: ignore[no-untyped-def]
    def make(progress: ProgressCallback) -> ReferenceLoader:
        return ReferenceLoader(
            data_dir, demo, manifest=manifest, clock=ticking_clock(), progress=progress
        )

    return make


def test_R1_the_status_starts_idle() -> None:
    assert StatusHolder().get().state == "idle"


def test_R1_the_status_passes_through_the_named_steps_and_ends_loaded(tmp_path: Path) -> None:
    folder, manifest = write_demo_folder(tmp_path / "demo")
    holder = StatusHolder()
    seen: list[tuple[str, str | None]] = []

    def make(progress: ProgressCallback) -> ReferenceLoader:
        def recording(step: str, index: int, total: int) -> None:
            progress(step, index, total)
            current = holder.get()
            seen.append((current.state, current.step))
            assert (current.steps_done, current.steps_total) == (index, total)

        return ReferenceLoader(
            tmp_path / "data", folder, manifest=manifest, clock=ticking_clock(), progress=recording
        )

    run_reference_load(make, holder)
    assert [step for state, step in seen if state == "loading"][:2] == [
        "Checking the file",
        "Reading the data blocks",
    ]
    assert len(seen) == 7
    assert holder.get().state == "loaded" and holder.get().problems == ()


def test_R1_a_missing_file_gives_file_missing_with_where_to_place_it(tmp_path: Path) -> None:
    holder = StatusHolder()
    empty = tmp_path / "empty"
    empty.mkdir()
    run_reference_load(_maker(tmp_path / "data", empty, Manifest(file_name="gone.html")), holder)
    status = holder.get()
    assert status.state == "file_missing"
    assert (
        status.message is not None and "gone.html" in status.message and "Place" in status.message
    )


def test_R1_a_changed_file_gives_failed_and_names_both_hashes(tmp_path: Path) -> None:
    folder, manifest = write_demo_folder(tmp_path / "demo")
    path = folder / manifest.file_name
    path.write_bytes(path.read_bytes() + b" ")
    holder = StatusHolder()
    run_reference_load(_maker(tmp_path / "data", folder, manifest), holder)
    assert holder.get().state == "failed"
    assert holder.get().message is not None and manifest.file_sha256 in str(holder.get().message)


def test_R1_an_incomplete_load_gives_incomplete_with_the_problems_listed(tmp_path: Path) -> None:
    folder, manifest = write_demo_folder(tmp_path / "demo", with_source_files=False)
    holder = StatusHolder()
    run_reference_load(_maker(tmp_path / "data", folder, manifest), holder)
    status = holder.get()
    assert status.state == "incomplete" and status.problems
    assert status.message is not None and "could not be fully loaded" in status.message


def test_R1_a_load_another_start_is_running_reads_busy_and_then_picks_up_its_result(
    tmp_path: Path,
) -> None:
    folder, manifest = write_demo_folder(tmp_path / "demo")
    data_dir = tmp_path / "data"
    holder = StatusHolder()
    other_start = ExitStack()
    other_start.enter_context(StagingArea(data_dir).exclusive())
    states_while_waiting: list[str] = []

    def wait(_: float) -> None:
        states_while_waiting.append(holder.get().state)
        if len(states_while_waiting) == 2:
            other_start.close()  # the other start is done with the lock

    run_reference_load(
        _maker(data_dir, folder, manifest), holder, busy_attempts=5, busy_wait_seconds=0, sleep=wait
    )
    assert states_while_waiting == ["busy", "busy"]
    assert holder.get().state == "loaded"  # not busy for good


def test_R1_a_load_that_never_finishes_elsewhere_ends_failed_and_says_what_to_do(
    tmp_path: Path,
) -> None:
    folder, manifest = write_demo_folder(tmp_path / "demo")
    data_dir = tmp_path / "data"
    holder = StatusHolder()
    waits: list[float] = []
    with StagingArea(data_dir).exclusive():
        run_reference_load(
            _maker(data_dir, folder, manifest),
            holder,
            busy_attempts=3,
            busy_wait_seconds=0,
            sleep=waits.append,
        )
    assert len(waits) == 2  # three looks, a wait between each
    assert holder.get().state == "failed"
    assert holder.get().message == BUSY_GAVE_UP_MESSAGE and "restart" in BUSY_GAVE_UP_MESSAGE


def test_R1_an_unexpected_error_is_logged_and_shown_plainly_without_its_text(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    folder, manifest = write_demo_folder(tmp_path / "demo")

    def boom(self: ReferenceLoader) -> None:
        raise RuntimeError("secret internal detail")

    monkeypatch.setattr(ReferenceLoader, "ensure", boom)
    holder = StatusHolder()
    with caplog.at_level(logging.ERROR, logger="loaders.reference_status"):
        run_reference_load(_maker(tmp_path / "data", folder, manifest), holder)
    assert holder.get().state == "failed" and holder.get().message == UNEXPECTED_MESSAGE
    assert "secret internal detail" not in str(holder.get().message)
    assert "stopped unexpectedly" in caplog.text


def test_R1_starting_the_load_reads_loading_at_once_and_ends_loaded(tmp_path: Path) -> None:
    folder, manifest = write_demo_folder(tmp_path / "demo")
    holder = StatusHolder()
    thread = start_reference_load(_maker(tmp_path / "data", folder, manifest), holder)
    thread.join(timeout=60)
    assert not thread.is_alive() and holder.get().state == "loaded"
    assert thread.daemon  # a stuck load must never keep the app from stopping
