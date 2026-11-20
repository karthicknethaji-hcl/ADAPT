"""Atomic JSON writes and tolerant reads (spec 01 FND-15; story S-F6 scenario 2).

A write goes to a temporary file in the same folder, is flushed and fsynced, and only then renamed
over the target with os.replace. A reader therefore sees the old file or the new one, never half of
either, and a crash leaves the previous file intact. A leftover temporary file is harmless: it is
never read, and its name ends in .tmp.

On Windows os.replace raises PermissionError while another process, such as a virus scanner or an
indexer, has the target open. The write is retried a few times, then reported as retryable.

The folder itself is not fsynced, because Windows offers no way to do it. A power cut right after a
rename can therefore lose the rename, which leaves the previous file, not a broken one.

Output is deterministic: sorted keys, two-space indent, UTF-8, a final newline.
"""

import json
import os
import tempfile
import time
from pathlib import Path
from typing import Final

from pydantic import JsonValue

from repository.errors import RecordUnreadable, WriteFailed

REPLACE_ATTEMPTS: Final = 5
REPLACE_RETRY_SECONDS: Final = 0.05


def render_json(data: JsonValue) -> bytes:
    """The exact bytes written for a value. Raises UnicodeEncodeError on a lone surrogate."""
    text = json.dumps(data, sort_keys=True, indent=2, ensure_ascii=False)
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


def read_json(path: Path, *, display: str) -> JsonValue:
    """Read a JSON file. A missing file raises FileNotFoundError; anything else wrong is
    RecordUnreadable with a short reason that never includes the file's content."""
    raw = path.read_bytes()
    try:
        # utf-8-sig also accepts a byte-order mark, which Notepad adds when someone edits a file.
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise RecordUnreadable(display, "the file is not UTF-8 text") from None
    try:
        parsed: JsonValue = json.loads(text)
    except json.JSONDecodeError as error:
        raise RecordUnreadable(
            display, f"the file is not valid JSON (line {error.lineno})"
        ) from None
    return parsed
