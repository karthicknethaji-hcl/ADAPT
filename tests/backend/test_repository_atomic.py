"""Atomic writes. Story: S-F6 scenario 2 (FND-15): an interrupted write keeps the old file."""

import os
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path

import pytest
from pydantic import JsonValue

from repository import atomic
from repository.atomic import read_json, render_json, write_json_atomically
from repository.errors import RecordUnreadable, WriteFailed

BACKEND = Path(__file__).resolve().parents[2] / "backend"
OLD: dict[str, JsonValue] = {"old": True, "n": 1}


@pytest.fixture
def target(tmp_path: Path) -> Path:
    path = tmp_path / "data" / "record.json"
    write_json_atomically(path, OLD, display="record.json")
    return path


def _temporary_files(folder: Path) -> list[Path]:
    return sorted(folder.glob("*.tmp"))


def test_FND15_the_file_is_sorted_two_space_indented_utf8_with_a_final_newline(
    tmp_path: Path,
) -> None:
    path = tmp_path / "out.json"
    write_json_atomically(path, {"b": 1, "a": [1, 2], "c": {"z": None, "y": True}}, display="x")
    expected = [
        "{",
        '  "a": [',
        "    1,",
        "    2",
        "  ],",
        '  "b": 1,',
        '  "c": {',
        '    "y": true,',
        '    "z": null',
        "  }",
        "}",
    ]
    assert path.read_bytes() == ("\n".join(expected) + "\n").encode("utf-8")


def test_FND15_non_ascii_text_is_kept_as_utf8_not_escaped(tmp_path: Path) -> None:
    path = tmp_path / "out.json"
    write_json_atomically(path, {"text": "Grüße"}, display="x")
    assert "Grüße".encode() in path.read_bytes()
    assert read_json(path, display="x") == {"text": "Grüße"}


def test_FND15_the_same_value_always_produces_the_same_bytes(tmp_path: Path) -> None:
    first, second = tmp_path / "a.json", tmp_path / "b.json"
    write_json_atomically(first, {"b": 2, "a": 1}, display="x")
    write_json_atomically(second, {"a": 1, "b": 2}, display="x")
    assert first.read_bytes() == second.read_bytes()


def test_S_F6_a_failed_rename_leaves_the_previous_file_and_no_temporary_file(
    target: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(*args: object, **kwargs: object) -> None:
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(os, "replace", fail)
    with pytest.raises(WriteFailed) as caught:
        write_json_atomically(target, {"new": True}, display="record.json")
    assert caught.value.retryable is False
    assert "No space left on device" in str(caught.value)
    assert "previous file is intact" in str(caught.value)
    assert read_json(target, display="x") == OLD
    assert _temporary_files(target.parent) == []


def test_S_F6_a_failed_fsync_leaves_the_previous_file_and_no_temporary_file(
    target: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(*args: object, **kwargs: object) -> None:
        raise OSError(5, "Input/output error")

    monkeypatch.setattr(os, "fsync", fail)
    with pytest.raises(WriteFailed):
        write_json_atomically(target, {"new": True}, display="record.json")
    assert read_json(target, display="x") == OLD
    assert _temporary_files(target.parent) == []


def test_FND15_text_that_cannot_be_stored_as_utf8_fails_and_the_previous_file_stays(
    target: Path,
) -> None:
    with pytest.raises(WriteFailed) as caught:
        write_json_atomically(target, {"text": "\ud800"}, display="record.json")  # lone surrogate
    assert caught.value.retryable is False
    assert read_json(target, display="x") == OLD
    assert _temporary_files(target.parent) == []


def _flaky_replace(failures: int) -> tuple[Callable[..., None], list[int]]:
    real = os.replace
    calls: list[int] = []

    def replace(source: object, destination: object) -> None:
        calls.append(1)
        if len(calls) <= failures:
            raise PermissionError(13, "The process cannot access the file")
        real(source, destination)  # type: ignore[arg-type]

    return replace, calls


def test_FND15_a_file_held_open_for_a_moment_is_retried_and_then_written(
    target: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    replace, calls = _flaky_replace(failures=2)
    monkeypatch.setattr(os, "replace", replace)
    monkeypatch.setattr(time, "sleep", lambda seconds: None)
    write_json_atomically(target, {"new": True}, display="record.json")
    assert len(calls) == 3
    assert read_json(target, display="x") == {"new": True}
    assert _temporary_files(target.parent) == []


def test_FND15_when_the_retries_run_out_the_write_is_reported_retryable_and_the_old_file_stays(
    target: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    replace, calls = _flaky_replace(failures=10**6)
    monkeypatch.setattr(os, "replace", replace)
    monkeypatch.setattr(time, "sleep", lambda seconds: None)
    with pytest.raises(WriteFailed) as caught:
        write_json_atomically(target, {"new": True}, display="record.json")
    assert caught.value.retryable is True
    assert len(calls) == atomic.REPLACE_ATTEMPTS
    assert read_json(target, display="x") == OLD
    assert _temporary_files(target.parent) == []


_KILLED_WRITER = (
    "import os, sys\n"
    "from pathlib import Path\n"
    "from repository.atomic import write_json_atomically\n"
    "def die(*args, **kwargs):\n"
    "    os._exit(7)\n"  # the process dies at the point named in argv[2]
    "setattr(os, sys.argv[2], die)\n"
    "write_json_atomically(Path(sys.argv[1]), {'new': True}, display='record.json')\n"
)


@pytest.mark.parametrize("dies_at", ["fsync", "replace"])
def test_S_F6_a_process_killed_mid_write_leaves_the_previous_complete_file(
    target: Path, dies_at: str
) -> None:
    # "fsync": killed after the data is written, before it is made durable. "replace": killed
    # after the temporary file is complete, before the rename. Either way the target is untouched.
    result = subprocess.run(
        [sys.executable, "-c", _KILLED_WRITER, str(target), dies_at],
        cwd=BACKEND,
        capture_output=True,
        timeout=60,
        check=False,
    )
    assert result.returncode == 7
    # "When the app restarts": the old file reads back whole, and a leftover temporary file exists.
    assert read_json(target, display="x") == OLD
    leftover = _temporary_files(target.parent)
    assert len(leftover) == 1
    # The new data was complete and written out before the process died, which pins that the
    # temporary file is filled and flushed before the rename is attempted.
    assert leftover[0].read_bytes() == render_json({"new": True})
    # A later write is not blocked by the leftover.
    write_json_atomically(target, {"after": "restart"}, display="record.json")
    assert read_json(target, display="x") == {"after": "restart"}


def test_FND15_reading_a_missing_file_raises_file_not_found(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        read_json(tmp_path / "missing.json", display="x")


@pytest.mark.parametrize(
    ("content", "reason"),
    [
        (b"{not json", "not valid JSON"),
        (b"\xff\xfe\x00", "not UTF-8"),
        (b"", "not valid JSON"),
    ],
)
def test_FND15_an_unreadable_file_gives_a_short_reason_that_never_holds_its_content(
    tmp_path: Path, content: bytes, reason: str
) -> None:
    path = tmp_path / "bad.json"
    path.write_bytes(content)
    with pytest.raises(RecordUnreadable) as caught:
        read_json(path, display="bad.json")
    assert reason in str(caught.value)
    assert "bad.json" in str(caught.value)


def test_FND15_a_byte_order_mark_from_an_editor_is_accepted(tmp_path: Path) -> None:
    path = tmp_path / "bom.json"
    path.write_bytes(b'\xef\xbb\xbf{"a": 1}')
    assert read_json(path, display="x") == {"a": 1}


def test_FND15_a_half_written_temporary_file_left_by_a_crash_is_never_read(
    target: Path,
) -> None:
    (target.parent / ".record.json.crashed.tmp").write_bytes(b'{"half": ')
    assert read_json(target, display="x") == OLD
    write_json_atomically(target, {"after": "crash"}, display="record.json")
    assert read_json(target, display="x") == {"after": "crash"}


def test_FND15_a_number_that_is_not_finite_is_refused_on_write_and_the_old_file_stays(
    target: Path,
) -> None:
    for bad in (float("nan"), float("inf"), float("-inf")):
        with pytest.raises(WriteFailed) as caught:
            write_json_atomically(target, {"x": bad}, display="record.json")
        assert "not finite" in str(caught.value)
        assert caught.value.retryable is False
    assert read_json(target, display="x") == OLD
    assert _temporary_files(target.parent) == []


@pytest.mark.parametrize("constant", ["NaN", "Infinity", "-Infinity"])
def test_FND15_a_file_holding_a_non_finite_number_is_unreadable_not_silently_changed(
    tmp_path: Path, constant: str
) -> None:
    path = tmp_path / "weird.json"
    path.write_text('{"x": ' + constant + "}", encoding="utf-8")
    with pytest.raises(RecordUnreadable) as caught:
        read_json(path, display="weird.json")
    assert "NaN or Infinity" in str(caught.value)


def test_FND15_extreme_nesting_is_refused_on_write_and_on_read_without_a_crash(
    target: Path, tmp_path: Path
) -> None:
    nested: JsonValue = []
    for _ in range(100_000):
        nested = [nested]
    with pytest.raises(WriteFailed) as write_error:
        write_json_atomically(target, {"deep": nested}, display="record.json")
    assert "nested too deeply" in str(write_error.value)
    assert read_json(target, display="x") == OLD
    path = tmp_path / "deep.json"
    path.write_text("[" * 100_000 + "]" * 100_000, encoding="utf-8")
    with pytest.raises(RecordUnreadable) as read_error:
        read_json(path, display="deep.json")
    assert "nested too deeply" in str(read_error.value)


def _flaky_read(failures: int) -> tuple[Callable[[Path], bytes], list[int]]:
    real = Path.read_bytes
    calls: list[int] = []

    def read_bytes(self: Path) -> bytes:
        calls.append(1)
        if len(calls) <= failures:
            raise PermissionError(13, "The process cannot access the file")
        return real(self)

    return read_bytes, calls


def test_FND15_a_file_held_open_for_a_moment_is_retried_when_it_is_read(
    target: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    read_bytes, calls = _flaky_read(failures=2)
    monkeypatch.setattr(Path, "read_bytes", read_bytes)
    monkeypatch.setattr(time, "sleep", lambda seconds: None)
    assert read_json(target, display="record.json") == OLD
    assert len(calls) == 3


def test_FND15_a_file_that_stays_held_open_is_reported_as_unreadable_for_that_reason(
    target: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    read_bytes, calls = _flaky_read(failures=10**6)
    monkeypatch.setattr(Path, "read_bytes", read_bytes)
    monkeypatch.setattr(time, "sleep", lambda seconds: None)
    with pytest.raises(RecordUnreadable) as caught:
        read_json(target, display="record.json")
    assert "holding the file open" in str(caught.value)
    assert len(calls) == atomic.READ_ATTEMPTS
