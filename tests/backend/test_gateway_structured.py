"""Structured output, images and schema reduction in the gateway. Stories: A1 (AIS-01, AIS-20) and
A2 (AIS-07). Replies are synthetic; no network."""

import base64
import hashlib
from pathlib import Path
from typing import Any

import pytest
from pydantic import JsonValue, ValidationError

from ai.call_log import canonical_hash
from ai.gateway import MAX_IMAGE_BYTES, GatewayRequest, ImageInput, reduce_schema
from ai.prompt_loader import PromptLibrary
from tests.backend.test_gateway import Harness, chat_request, ok_response

REAL_PROMPTS = Path(__file__).resolve().parents[2] / "prompts"
PNG = b"\x89PNG\r\n\x1a\nsynthetic image bytes"

SCHEMA: dict[str, JsonValue] = {
    "$schema": "http://json-schema.org/draft-07/schema#",
    "title": "demo output",
    "type": "object",
    "additionalProperties": False,
    "required": ["name", "grade", "items", "pattern"],
    "properties": {
        "name": {"type": ["string", "null"], "minLength": 1, "maxLength": 9},
        "grade": {"type": ["string", "null"], "enum": ["High", "Low", None]},
        "items": {"type": "array", "minItems": 3, "maxItems": 9, "items": {"type": "string"}},
        "pattern": {"type": "integer", "minimum": 1, "maximum": 4},
    },
}


def test_A1_a_schema_is_sent_as_a_reduced_copy_in_output_config(tmp_path: Path) -> None:
    harness = Harness(tmp_path, lambda request: ok_response(text="{}"))
    harness.gateway.complete(chat_request(output_schema=SCHEMA, effort="low"))
    config = harness.body()["output_config"]
    assert config["effort"] == "low"
    assert config["format"]["type"] == "json_schema"
    sent = config["format"]["schema"]
    assert "$schema" not in sent and "title" not in sent
    assert sent["required"] == ["name", "grade", "items", "pattern"]
    assert sent["additionalProperties"] is False


def test_A1_without_a_schema_or_effort_there_is_no_output_config(tmp_path: Path) -> None:
    harness = Harness(tmp_path, lambda request: ok_response())
    harness.gateway.complete(chat_request(effort=None))
    assert "output_config" not in harness.body()


def test_A1_effort_alone_still_goes_in_output_config(tmp_path: Path) -> None:
    harness = Harness(tmp_path, lambda request: ok_response())
    harness.gateway.complete(chat_request(effort="high"))
    assert harness.body()["output_config"] == {"effort": "high"}


def test_A1_the_logged_input_hash_covers_the_schema_so_a_changed_schema_is_a_changed_input(
    tmp_path: Path,
) -> None:
    harness = Harness(tmp_path, lambda request: ok_response())
    harness.gateway.complete(chat_request(output_schema=SCHEMA))
    harness.gateway.complete(chat_request())
    with_schema, without = harness.log_rows()
    assert with_schema["input_hash"] != without["input_hash"]
    plain: JsonValue = {
        "system": None,
        "messages": [{"role": "user", "content": chat_request().user_text}],
    }
    assert without["input_hash"] == canonical_hash(plain)  # as it always was


def test_A1_an_image_is_sent_before_the_text_as_base64(tmp_path: Path) -> None:
    harness = Harness(tmp_path, lambda request: ok_response())
    request = chat_request(images=(ImageInput(media_type="image/png", data=PNG),))
    harness.gateway.complete(request)
    content = harness.body()["messages"][0]["content"]
    assert [block["type"] for block in content] == ["image", "text"]
    assert content[0]["source"] == {
        "type": "base64",
        "media_type": "image/png",
        "data": base64.b64encode(PNG).decode("ascii"),
    }
    assert content[1]["text"] == request.user_text


def test_A1_an_image_changes_the_logged_hash_and_its_bytes_are_never_logged(
    tmp_path: Path,
) -> None:
    harness = Harness(tmp_path, lambda request: ok_response())
    harness.gateway.complete(chat_request())
    harness.gateway.complete(chat_request(images=(ImageInput(media_type="image/png", data=PNG),)))
    plain, imaged = harness.log_rows()
    assert plain["input_hash"] != imaged["input_hash"]
    logged = harness.log_text()
    assert base64.b64encode(PNG).decode("ascii") not in logged
    assert hashlib.sha256(PNG).hexdigest() not in logged  # hashed into the input hash, not listed


def test_A1_text_without_images_stays_a_plain_string_message(tmp_path: Path) -> None:
    harness = Harness(tmp_path, lambda request: ok_response())
    harness.gateway.complete(chat_request())
    assert harness.body()["messages"] == [{"role": "user", "content": chat_request().user_text}]


@pytest.mark.parametrize(
    "bad",
    [
        {"media_type": "image/tiff", "data": PNG},
        {"media_type": "image/png", "data": b""},
        {"media_type": "image/png", "data": b"x" * (MAX_IMAGE_BYTES + 1)},
    ],
    ids=["media type", "empty", "too large"],
)
def test_A1_an_image_the_api_would_refuse_is_refused_before_any_call(bad: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        ImageInput(**bad)


def test_A1_more_than_twenty_images_are_refused_before_any_call() -> None:
    image = ImageInput(media_type="image/png", data=PNG)
    with pytest.raises(ValidationError):
        GatewayRequest(
            task_kind="extract",
            stage="s",
            prompt_id="p02.transcribe_page",
            prompt_version=1,
            user_text="t",
            max_tokens=10,
            images=(image,) * 21,
        )


# --- reduce_schema ------------------------------------------------------------------------------


def test_A2_reduce_removes_what_the_api_refuses_and_keeps_what_it_accepts() -> None:
    reduced = reduce_schema(SCHEMA)
    assert isinstance(reduced, dict)
    props = reduced["properties"]
    assert isinstance(props, dict)
    assert props["items"] == {"type": "array", "minItems": 1, "items": {"type": "string"}}
    assert props["pattern"] == {"type": "integer"}  # a property NAMED pattern is not the keyword
    assert reduced["required"] == SCHEMA["required"]


def test_A2_a_nullable_type_becomes_an_anyof_with_null_and_the_enum_loses_its_null() -> None:
    reduced = reduce_schema(SCHEMA)
    assert isinstance(reduced, dict)
    props = reduced["properties"]
    assert isinstance(props, dict)
    assert props["name"] == {"anyOf": [{"type": "string"}, {"type": "null"}]}
    assert props["grade"] == {
        "anyOf": [{"type": "string", "enum": ["High", "Low"]}, {"type": "null"}]
    }


def test_A2_min_items_of_zero_or_one_is_kept_and_a_larger_one_is_lowered_to_one() -> None:
    def reduce(n: int) -> JsonValue:
        return reduce_schema({"type": "array", "minItems": n, "items": {"type": "string"}})

    assert reduce(0) == {"type": "array", "minItems": 0, "items": {"type": "string"}}
    assert reduce(1) == {"type": "array", "minItems": 1, "items": {"type": "string"}}
    assert reduce(5) == {"type": "array", "minItems": 1, "items": {"type": "string"}}


def test_A2_reduction_does_not_change_its_input_and_is_stable() -> None:
    before = repr(SCHEMA)
    once = reduce_schema(SCHEMA)
    assert repr(SCHEMA) == before
    assert reduce_schema(once) == once


def test_A2_a_reply_the_reduced_schema_allows_is_still_rejected_by_the_full_schema() -> None:
    """The API may return one item where the full schema wants three. The reduced copy allows it,
    and the verifier library's schema check, which uses the FULL schema, rejects it."""
    from ai.verifiers import schema_valid

    reply = {"name": "x", "grade": None, "items": ["a"], "pattern": 2}
    assert schema_valid(reply, SCHEMA) != []


def _walk(node: JsonValue, seen: list[str], anyofs: list[int]) -> None:
    if isinstance(node, dict):
        if "anyOf" in node:
            anyofs.append(1)
        if isinstance(node.get("type"), list):
            seen.append("a type array")
        if node.get("type") == "object" and node.get("additionalProperties") is not False:
            seen.append("an object that allows extra fields")
        properties = node.get("properties")
        required = node.get("required", [])
        if isinstance(properties, dict) and isinstance(required, list):
            seen.extend(f"optional {name}" for name in properties if name not in required)
        for key, value in node.items():
            if key == "properties" and isinstance(value, dict):
                for sub in value.values():
                    _walk(sub, seen, anyofs)
            elif key in {"items", "anyOf", "allOf", "additionalProperties"}:
                _walk(value, seen, anyofs)
            elif key in {
                "minLength",
                "maxLength",
                "minimum",
                "maximum",
                "maxItems",
                "pattern",
                "$schema",
            }:
                seen.append(key)
    elif isinstance(node, list):
        for item in node:
            _walk(item, seen, anyofs)


def test_A2_every_real_prompt_schema_reduces_to_what_the_api_documents_as_accepted() -> None:
    """Documented limits (docs, structured outputs): no minLength, maxLength, minimum, maximum,
    maxItems or pattern here; objects close their fields; at most 16 anyOf or type-array fields
    and 24 optional fields per schema. A schema over a limit is reported to Nethaji, not worked
    around."""
    library = PromptLibrary(REAL_PROMPTS)
    for prompt_id in library.active_ids():
        schema = library.load(prompt_id).schema
        problems: list[str] = []
        anyofs: list[int] = []
        _walk(reduce_schema(schema), problems, anyofs)
        optional = [p for p in problems if p.startswith("optional")]
        hard = [p for p in problems if not p.startswith("optional")]
        assert hard == [], f"{prompt_id}: {hard}"
        assert len(anyofs) <= 16, f"{prompt_id}: {len(anyofs)} anyOf fields"
        assert len(optional) <= 24, f"{prompt_id}: {len(optional)} optional fields"


def test_A2_reduction_reaches_inside_oneof_not_if_and_pattern_properties() -> None:
    nested: JsonValue = {
        "type": "object",
        "oneOf": [{"type": "string", "minLength": 2}],
        "not": {"type": "string", "maxLength": 3},
        "patternProperties": {"^x": {"type": "string", "pattern": "^a"}},
    }
    reduced = reduce_schema(nested)
    assert reduced == {
        "type": "object",
        "oneOf": [{"type": "string"}],
        "not": {"type": "string"},
        "patternProperties": {"^x": {"type": "string"}},
    }


def test_A2_a_type_that_is_only_null_becomes_the_null_type_not_an_empty_list() -> None:
    assert reduce_schema({"type": ["null"], "minLength": 2}) == {"type": "null"}
