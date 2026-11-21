"""Atomic JSON writes and tolerant reads (spec 01 FND-15; story S-F6 scenario 2).

A write goes to a temporary file in the same folder, is flushed and fsynced, and only then renamed
over the target with os.replace. A reader therefore sees the old file or the new one, never half of
either, and a crash leaves the previous file intact. A leftover temporary file is harmless: it is
never read, and its name ends in .tmp.

On Windows a read or a rename raises PermissionError while another process, such as a virus scanner
or an indexer, has the file open. Both are retried a few times, then reported (a write as
retryable).

The folder itself is not fsynced, because Windows offers no way to do it. A power cut right after a
rename can therefore lose the rename, which leaves the previous file, not a broken one.

Output is deterministic: sorted keys, two-space indent, UTF-8, a final newline. JSON has no NaN or
Infinity, so a value that is not a finite number is refused on write and on read, instead of being
turned into null on the next write.
"""

import json
import math
import os
import shutil
import stat
import tempfile
import time
from collections.abc import Callable
from pathlib import Path
from typing import Final

from pydantic import JsonValue

from repository.errors import RecordUnreadable, WriteFailed

REPLACE_ATTEMPTS: Final = 5
REPLACE_RETRY_SECONDS: Final = 0.05
READ_ATTEMPTS: Final = 5
# A folder rename or removal is retried for longer than a file replace: a virus scanner or an
# indexer on Windows can hold a freshly written file for a few seconds, and the loader's install
# and a delete would otherwise fail until the app restarts. About five seconds in all.
DIRECTORY_ATTEMPTS: Final = 20
DIRECTORY_RETRY_SECONDS: Final = 0.25


class _NonFiniteNumber(ValueError):
    """The file holds NaN, Infinity or -Infinity."""


def render_json(data: JsonValue) -> bytes:
    """The exact bytes written for a value. Raises UnicodeEncodeError on a lone surrogate,
    ValueError on a number that is not finite, and RecursionError on extreme nesting."""
    text = json.dumps(data, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False)
    return (text + "\n").encode("utf-8")


def _remove_quietly(path: Path) -> None:
    try:
        path.unlink(missing_ok=True)
    except OSError:
        # A temporary file we cannot delete is harmless: nothing reads *.tmp files. The write has
        # already failed and is being reported, so there is nothing more to say about the file.
        return


def write_json_atomically(path: Path, data: JsonValue, *, display: str) -> None:
    """Write data to path atomically. `display` names the file in errors; never the full path."""
    try:
        payload = render_json(data)
    except UnicodeEncodeError:
        raise WriteFailed(
            display, "the text holds a character that cannot be stored as UTF-8", retryable=False
        ) from None
    except ValueError:
        # json.dumps raises ValueError for NaN and Infinity, and for an integer of more than 4300
        # digits (Python's limit), so the reason names both.
        raise WriteFailed(
            display,
            "a number cannot be stored: it is not finite (NaN or Infinity) or has too many digits",
            retryable=False,
        ) from None
    except RecursionError:
        raise WriteFailed(display, "the record is nested too deeply", retryable=False) from None
    write_bytes_atomically(path, payload, display=display)


def write_bytes_atomically(path: Path, payload: bytes | bytearray, *, display: str) -> None:
    """Write bytes to path atomically: a temporary file in the same folder, fsynced, then renamed
    over the target. The previous file, if there was one, is intact if this fails."""
    temporary: Path | None = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            dir=path.parent, prefix=f".{path.name}.", suffix=".tmp", delete=False
        ) as handle:
            temporary = Path(handle.name)
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        _replace_with_retries(temporary, path, display)
    except WriteFailed:
        if temporary is not None:
            _remove_quietly(temporary)
        raise
    except OSError as error:
        if temporary is not None:
            _remove_quietly(temporary)
        raise WriteFailed(
            display, error.strerror or type(error).__name__, retryable=False
        ) from None


def remove_tree_with_retries(path: Path) -> bool:
    """Remove a folder and everything in it. A read-only file is made writable and retried, and a
    sharing violation (a virus scanner or an indexer holding a file) is retried a few times.
    True if the folder is gone. It never raises: the caller says what is left."""

    def make_writable_and_retry(
        function: Callable[..., object], target: str, error: BaseException
    ) -> None:
        if not isinstance(error, PermissionError):
            raise error
        Path(target).chmod(stat.S_IWRITE)
        function(target)

    for attempt in range(1, DIRECTORY_ATTEMPTS + 1):
        try:
            shutil.rmtree(path, onexc=make_writable_and_retry)
        except OSError:
            if attempt == DIRECTORY_ATTEMPTS:
                break
            time.sleep(DIRECTORY_RETRY_SECONDS)
        else:
            break
    return not path.exists()


def rename_with_retries(source: Path, target: Path) -> None:
    """Rename a folder. The target must not exist. On Windows a rename raises PermissionError while
    another program has something inside the folder open, so it is retried a few times, then the
    last error is raised."""
    for attempt in range(1, DIRECTORY_ATTEMPTS + 1):
        try:
            source.rename(target)
        except PermissionError:
            if attempt == DIRECTORY_ATTEMPTS:
                raise
            time.sleep(DIRECTORY_RETRY_SECONDS)
        else:
            return


def _replace_with_retries(temporary: Path, target: Path, display: str) -> None:
    for attempt in range(1, REPLACE_ATTEMPTS + 1):
        try:
            temporary.replace(target)
        except PermissionError:
            if attempt == REPLACE_ATTEMPTS:
                raise WriteFailed(
                    display, "another program is holding the file open", retryable=True
                ) from None
            time.sleep(REPLACE_RETRY_SECONDS)
        else:
            return


def _read_bytes_with_retries(path: Path, display: str) -> bytes:
    """Read a file, retrying a sharing violation for up to about 0.2 s. A caller that holds a lock
    keeps it during those waits: they are short, and another program holds the file anyway."""
    for attempt in range(1, READ_ATTEMPTS + 1):
        try:
            return path.read_bytes()
        except PermissionError:
            # On Windows, opening a folder as a file is also a PermissionError. Waiting would not
            # help, and "another program" would be the wrong thing to say.
            if path.is_dir():
                raise RecordUnreadable(display, "it is a folder, not a file") from None
            if attempt == READ_ATTEMPTS:
                raise RecordUnreadable(
                    display,
                    "another program is holding the file open, or this account may not read it",
                ) from None
            time.sleep(REPLACE_RETRY_SECONDS)
    raise AssertionError("unreachable")  # pragma: no cover


def read_bytes(path: Path, *, display: str) -> bytes:
    """Read a whole file as bytes (an upload). A missing file raises FileNotFoundError; a folder or
    a file another program holds open is RecordUnreadable, with a reason that names no content."""
    return _read_bytes_with_retries(path, display)


def _refuse_constant(name: str) -> object:
    raise _NonFiniteNumber(name)


def _parse_float(text: str) -> float:
    """A number such as 1e999 is read as infinity by float(); the constants hook never sees it."""
    value = float(text)
    if not math.isfinite(value):
        raise _NonFiniteNumber(text)
    return value


def read_json(path: Path, *, display: str) -> JsonValue:
    """Read a JSON file. A missing file raises FileNotFoundError; anything else wrong is
    RecordUnreadable with a short reason that never includes the file's content."""
    raw = _read_bytes_with_retries(path, display)
    try:
        # utf-8-sig also accepts a byte-order mark, which Notepad adds when someone edits a file.
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise RecordUnreadable(display, "the file is not UTF-8 text") from None
    try:
        parsed: JsonValue = json.loads(
            text, parse_constant=_refuse_constant, parse_float=_parse_float
        )
    except json.JSONDecodeError as error:
        raise RecordUnreadable(
            display, f"the file is not valid JSON (line {error.lineno})"
        ) from None
    except _NonFiniteNumber:
        raise RecordUnreadable(
            display, "the file holds NaN or Infinity, which JSON does not allow"
        ) from None
    except RecursionError:
        raise RecordUnreadable(display, "the file is nested too deeply") from None
    except ValueError:
        # An integer of more than 4300 digits: Python refuses to convert it.
        raise RecordUnreadable(
            display, "the file holds a number that is too large to read"
        ) from None
    return parsed
