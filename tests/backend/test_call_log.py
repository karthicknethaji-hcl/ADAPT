"""Call log tests. Story: A1 (AIS-20, AIS-22). Data is synthetic."""

import hashlib
import json
import re
from pathlib import Path

from ai.call_log import (
    NOT_RECORDED,
    CallLog,
    CallLogEntry,
    OrgAndKeyAlias,
    TokenUsage,
    canonical_hash,
    canonical_json,
    utc_timestamp,
)


def make_entry(**overrides: object) -> CallLogEntry:
    values: dict[str, object] = {
        "timestamp": "2026-01-01T00:00:00.000Z",
        "user": "local",
        "stage": "test",
        "unit": NOT_RECORDED,
        "model": "model-test",
        "prompt_id": "test.prompt",
        "prompt_version": 1,
        "input_hash": "a" * 64,
        "output_hash": "b" * 64,
        "tokens": TokenUsage(input_tokens=1, output_tokens=2),
        "cost": NOT_RECORDED,
        "org_and_key_alias": OrgAndKeyAlias(org=NOT_RECORDED, key_alias=NOT_RECORDED),
        "training_use_blocked_confirmed": NOT_RECORDED,
        "status": "ok",
        "error_type": NOT_RECORDED,
        "request_id": "req_test",
    }
    return CallLogEntry.model_validate({**values, **overrides})


def test_A1_hash_is_sha256_of_canonical_json_and_ignores_key_order() -> None:
    assert canonical_hash({"b": 1, "a": 2}) == canonical_hash({"a": 2, "b": 1})
    expected = hashlib.sha256(b'{"a":2,"b":1}').hexdigest()
    assert canonical_hash({"b": 1, "a": 2}) == expected
    assert re.fullmatch(r"[0-9a-f]{64}", expected)


def test_A1_non_ascii_text_is_kept_as_utf8_not_escaped() -> None:
    assert canonical_json({"t": "é"}) == '{"t":"é"}'


def test_A1_each_entry_is_one_json_line_with_sorted_keys(tmp_path: Path) -> None:
    log = CallLog(tmp_path / "nested" / "logs" / "calls.jsonl")  # the folders do not exist yet
    log.append(make_entry(request_id="req_1"))
    log.append(make_entry(request_id="req_2"))
    raw = log.path.read_bytes()
    assert b"\r\n" not in raw  # LF on Windows too
    lines = raw.decode("utf-8").splitlines()
    assert len(lines) == 2
    parsed = [json.loads(line) for line in lines]
    assert [row["request_id"] for row in parsed] == ["req_1", "req_2"]
    for row in parsed:
        assert list(row) == sorted(row)


def test_A1_entry_has_exactly_the_agreed_fields_and_none_for_prompt_or_reply_text() -> None:
    assert set(CallLogEntry.model_fields) == {
        # spec 02 section 4.5
        "timestamp",
        "user",
        "stage",
        "unit",
        "model",
        "prompt_id",
        "prompt_version",
        "input_hash",
        "output_hash",
        "tokens",
        "cost",
        "org_and_key_alias",
        "training_use_blocked_confirmed",
        # agreed for failed calls
        "status",
        "error_type",
        "request_id",
    }


def test_A1_unknown_values_are_written_as_not_recorded(tmp_path: Path) -> None:
    log = CallLog(tmp_path / "calls.jsonl")
    log.append(make_entry(tokens=NOT_RECORDED, output_hash=NOT_RECORDED))
    row = json.loads(log.path.read_text(encoding="utf-8"))
    assert row["tokens"] == NOT_RECORDED
    assert row["output_hash"] == NOT_RECORDED
    assert row["cost"] == NOT_RECORDED
    assert row["training_use_blocked_confirmed"] == NOT_RECORDED
    assert row["org_and_key_alias"] == {"org": NOT_RECORDED, "key_alias": NOT_RECORDED}


def test_A1_timestamp_is_utc_iso_8601_with_milliseconds_and_z() -> None:
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z", utc_timestamp())
