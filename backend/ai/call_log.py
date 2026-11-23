"""The call log: one JSON line per model call (spec 02 AIS-20, AIS-22, section 4.5).

Fields follow spec 02 section 4.5, plus status, error_type and request_id (agreed for failed calls)
and, from M3, attempt and run_id (one line per attempt, and the run it belongs to).
A value that is not known reads "Not recorded", never an invented value. The log holds hashes of
the request and reply, never the prompt or reply text.
"""

import hashlib
import json
import os
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, JsonValue

NOT_RECORDED: Final = "Not recorded"
NotRecorded = Literal["Not recorded"]


def canonical_json(value: JsonValue) -> str:
    """Stable text for hashing and logging: sorted keys, no extra spaces, UTF-8 characters kept."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def canonical_hash(value: JsonValue) -> str:
    """SHA-256, as hex, of the canonical JSON of a value.

    A lone surrogate (not valid Unicode, but a Python string can hold one) is written as a
    backslash escape instead of raising, so a strange reply can never stop the log line.
    """
    return hashlib.sha256(
        canonical_json(value).encode("utf-8", errors="backslashreplace")
    ).hexdigest()


def utc_timestamp() -> str:
    """UTC ISO-8601 with milliseconds and a Z suffix."""
    return datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


# One lock for every CallLog in the process, so two gateways writing the same file take turns.
_APPEND_LOCK = threading.Lock()

# json.dumps with ensure_ascii=False leaves these three characters in a line, and str.splitlines()
# would split one record at them. They are written as escapes instead, which is still valid JSON.
_LINE_SEPARATORS = {"\u0085": "\\u0085", " ": "\\u2028", " ": "\\u2029"}


def _one_physical_line(text: str) -> str:
    for character, escape in _LINE_SEPARATORS.items():
        text = text.replace(character, escape)
    return text


class TokenUsage(BaseModel):
    model_config = ConfigDict(frozen=True)

    input_tokens: int
    output_tokens: int
    # Added for the performance work (23 Nov 2026). None when the API did not report them, and then
    # left out of the log line, so a line written before this change reads the same.
    cache_creation_input_tokens: int | None = None
    cache_read_input_tokens: int | None = None


class OrgAndKeyAlias(BaseModel):
    """Organisation label and key alias from configuration (AIS-22). Unset parts: Not recorded."""

    model_config = ConfigDict(frozen=True)

    org: str
    key_alias: str


class CallLogEntry(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    timestamp: str
    user: str
    stage: str
    unit: str
    model: str
    prompt_id: str
    prompt_version: int
    input_hash: str
    output_hash: str
    tokens: TokenUsage | NotRecorded
    cost: str  # "Not recorded" until a price table is configured (decision 4)
    org_and_key_alias: OrgAndKeyAlias
    # Read from configuration only. The code never sets it to true.
    training_use_blocked_confirmed: bool | NotRecorded
    status: Literal["ok", "error"]
    error_type: str  # the gateway error kind, or "Not recorded" when status is ok
    request_id: str
    # Added in M3. One line is written for each attempt, and run_id links the line to its run.
    attempt: int = 1
    run_id: str = NOT_RECORDED
    # Added for the performance work (23 Nov 2026). Both are left out of the line when unknown.
    # latency_ms: the time the call took, measured by the gateway, success or failure.
    # rate_limit: the `anthropic-ratelimit-*` response headers (name without the prefix), kept only
    # when short and plain, so the real limits and the remaining budget show in the log.
    latency_ms: int | None = None
    rate_limit: dict[str, str] | None = None


class CallLog:
    """Append-only JSONL file. Each entry is written to the file in one call.

    Every record is one physical line. A lone surrogate in a field (not valid Unicode) is written
    as a backslash escape instead of raising. If the file does not end with a newline, which is a
    torn last line after a crash or a full disk, the next record starts on a new line, so one bad
    line cannot swallow the record after it.
    """

    def __init__(self, path: Path) -> None:
        self._path = path

    @property
    def path(self) -> Path:
        return self._path

    def check_writable(self) -> None:
        """Raise OSError if a line could not be appended. Creates the folder and an empty file."""
        with _APPEND_LOCK:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            with self._path.open("a", encoding="utf-8", newline="\n"):
                pass

    def append(self, entry: CallLogEntry) -> None:
        line = (
            _one_physical_line(canonical_json(entry.model_dump(mode="json", exclude_none=True)))
            + "\n"
        )
        with _APPEND_LOCK:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            start = "" if self._ends_a_line() else "\n"
            with self._path.open(
                "a", encoding="utf-8", errors="backslashreplace", newline="\n"
            ) as handle:
                handle.write(start + line)

    def _ends_a_line(self) -> bool:
        try:
            if self._path.stat().st_size == 0:
                return True
            with self._path.open("rb") as handle:
                handle.seek(-1, os.SEEK_END)
                return handle.read(1) == b"\n"
        except FileNotFoundError:
            return True
