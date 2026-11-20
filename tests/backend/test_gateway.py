"""Gateway tests with a fake transport: no network, no real key.

Story: A1 (AIS-01 to AIS-04, AIS-20, AIS-22). Every key, model name and reply below is synthetic.
These tests import the SDK to build the fake transport; only code under backend/ is restricted.
"""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import anthropic
import httpx2
import pytest
from pydantic import JsonValue

from ai.call_log import NOT_RECORDED, canonical_hash
from ai.gateway import Gateway, GatewayError, GatewayRequest
from tests.backend.helpers import SENTINEL_KEY, make_settings

Handler = Callable[[httpx2.Request], httpx2.Response]

MODEL = "model-chat-test"
PROMPT_TEXT = "Reply with the single word: ready."


def message_json(
    *, stop_reason: str = "end_turn", text: str = "ready", model: str = MODEL
) -> dict[str, Any]:
    return {
        "id": "msg_test",
        "type": "message",
        "role": "assistant",
        "model": model,
        "content": [{"type": "text", "text": text}],
        "stop_reason": stop_reason,
        "stop_sequence": None,
        "usage": {"input_tokens": 12, "output_tokens": 3},
    }


def ok_response(**overrides: Any) -> httpx2.Response:
    return httpx2.Response(
        200, json=message_json(**overrides), headers={"request-id": "req_test_1"}
    )


def error_response(status: int, message: str = "synthetic failure") -> httpx2.Response:
    body = {"type": "error", "error": {"type": "api_error", "message": message}}
    return httpx2.Response(status, json=body, headers={"request-id": "req_test_err"})


def raises(exc: Exception) -> Handler:
    def handler(request: httpx2.Request) -> httpx2.Response:
        raise exc

    return handler


def chat_request(**overrides: Any) -> GatewayRequest:
    values: dict[str, Any] = {
        "task_kind": "chat",
        "stage": "smoke",
        "prompt_id": "smoke.ping",
        "prompt_version": 0,
        "user_text": PROMPT_TEXT,
        "max_tokens": 256,
        "effort": "low",
    }
    return GatewayRequest(**{**values, **overrides})


class Harness:
    """A gateway wired to a fake transport, with the requests it sent and its log file."""

    def __init__(self, tmp_path: Path, handler: Handler, **settings: Any) -> None:
        self.requests: list[httpx2.Request] = []

        def record(request: httpx2.Request) -> httpx2.Response:
            self.requests.append(request)
            return handler(request)

        defaults: dict[str, Any] = {
            "anthropic_api_key": SENTINEL_KEY,
            "anthropic_model_generate": MODEL,
            "anthropic_model_extract": MODEL,
            "anthropic_model_chat": MODEL,
            "anthropic_max_retries": 0,
            "live_ai_enabled": True,
            "llm_call_log": tmp_path / "calls.jsonl",
        }
        self.settings = make_settings(**{**defaults, **settings})
        client = anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(record))
        self.gateway = Gateway(self.settings, http_client=client)

    @property
    def log_path(self) -> Path:
        return self.settings.llm_call_log

    def log_text(self) -> str:
        return self.log_path.read_text(encoding="utf-8") if self.log_path.exists() else ""

    def log_rows(self) -> list[dict[str, Any]]:
        return [json.loads(line) for line in self.log_text().splitlines()]

    def body(self, index: int = 0) -> dict[str, Any]:
        body: dict[str, Any] = json.loads(self.requests[index].content)
        return body


def test_A1_a_call_goes_through_the_gateway_and_is_logged(tmp_path: Path) -> None:
    harness = Harness(tmp_path, lambda request: ok_response())
    result = harness.gateway.complete(chat_request())

    assert (result.text, result.stop_reason, result.model_served) == ("ready", "end_turn", MODEL)
    assert (result.input_tokens, result.output_tokens) == (12, 3)
    assert result.request_id == "req_test_1"

    assert len(harness.requests) == 1
    assert str(harness.requests[0].url) == "https://api.anthropic.com/v1/messages"
    body = harness.body()
    assert body["model"] == MODEL
    assert body["max_tokens"] == 256
    assert body["output_config"] == {"effort": "low"}
    assert body["messages"] == [{"role": "user", "content": PROMPT_TEXT}]
    for absent in ("system", "temperature", "top_p", "top_k"):
        assert absent not in body

    (row,) = harness.log_rows()
    assert (row["prompt_id"], row["prompt_version"], row["model"]) == ("smoke.ping", 0, MODEL)
    assert (row["stage"], row["user"], row["unit"]) == ("smoke", "local", NOT_RECORDED)
    assert (row["status"], row["error_type"], row["request_id"]) == (
        "ok",
        NOT_RECORDED,
        "req_test_1",
    )
    assert row["tokens"] == {"input_tokens": 12, "output_tokens": 3}
    assert row["cost"] == NOT_RECORDED
    sent: JsonValue = {"system": None, "messages": [{"role": "user", "content": PROMPT_TEXT}]}
    assert row["input_hash"] == canonical_hash(sent)
    assert row["output_hash"] == canonical_hash({"text": "ready"})
    assert PROMPT_TEXT not in harness.log_text()  # hashes only, never the text


def test_A1_unit_and_system_prompt_are_logged_by_hash_and_name(tmp_path: Path) -> None:
    harness = Harness(tmp_path, lambda request: ok_response())
    harness.gateway.complete(chat_request(unit="unit-7", system="Be brief."))
    assert harness.body()["system"] == "Be brief."
    (row,) = harness.log_rows()
    assert row["unit"] == "unit-7"
    sent: JsonValue = {
        "system": "Be brief.",
        "messages": [{"role": "user", "content": PROMPT_TEXT}],
    }
    assert row["input_hash"] == canonical_hash(sent)


@pytest.mark.parametrize(
    ("settings", "expected_alias", "expected_flag"),
    [
        ({}, {"org": NOT_RECORDED, "key_alias": NOT_RECORDED}, NOT_RECORDED),
        (
            {
                "anthropic_org_label": "Org label",
                "anthropic_key_alias": "Key alias",
                "training_use_blocked_confirmed": True,
            },
            {"org": "Org label", "key_alias": "Key alias"},
            True,
        ),
        ({"training_use_blocked_confirmed": False}, None, False),
    ],
)
def test_A1_org_alias_and_training_flag_come_from_configuration_only(
    tmp_path: Path,
    settings: dict[str, Any],
    expected_alias: dict[str, str] | None,
    expected_flag: bool | str,
) -> None:
    harness = Harness(tmp_path, lambda request: ok_response(), **settings)
    harness.gateway.complete(chat_request())
    (row,) = harness.log_rows()
    if expected_alias is not None:
        assert row["org_and_key_alias"] == expected_alias
    assert row["training_use_blocked_confirmed"] == expected_flag


@pytest.mark.parametrize("scenario", ["success", "401", "500", "connection"])
def test_A1_the_key_never_reaches_the_log_or_an_error_message(
    tmp_path: Path, scenario: str
) -> None:
    # Worst case: the API or the network error text repeats the key. It must still be redacted.
    handlers: dict[str, Handler] = {
        "success": lambda request: ok_response(),
        "401": lambda request: error_response(401, f"invalid key {SENTINEL_KEY}"),
        "500": lambda request: error_response(500, f"upstream saw {SENTINEL_KEY}"),
        "connection": raises(httpx2.ConnectError(f"cannot connect, key {SENTINEL_KEY}")),
    }
    harness = Harness(tmp_path, handlers[scenario])
    texts: list[str] = []
    try:
        texts.append(repr(harness.gateway.complete(chat_request())))
    except GatewayError as error:
        texts += [str(error), repr(error), error.message, repr(error.args)]
    texts.append(harness.log_text())
    assert harness.log_text() != ""  # a call that reached the API is always logged
    assert all(SENTINEL_KEY not in text for text in texts)
    assert any("[redacted]" in text for text in texts) == (scenario != "success")


def test_A1_ambient_credentials_and_base_url_cannot_redirect_the_call(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://ambient.invalid")
    monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", "ambient-token-SENTINEL")
    harness = Harness(tmp_path, lambda request: ok_response())
    harness.gateway.complete(chat_request())
    request = harness.requests[0]
    assert request.url.host == "api.anthropic.com"
    header_values = list(request.headers.values())
    assert any(SENTINEL_KEY in value for value in header_values)  # the configured key was used
    assert not any("ambient-token" in value for value in header_values)


def test_A1_each_task_kind_uses_its_own_model_and_timeout(tmp_path: Path) -> None:
    harness = Harness(
        tmp_path,
        lambda request: ok_response(),
        anthropic_model_generate="model-generate-test",
        anthropic_model_extract="model-extract-test",
        anthropic_model_chat="model-chat-test",
        anthropic_timeout_seconds_generate=111,
        anthropic_timeout_seconds_extract=222,
        anthropic_timeout_seconds_chat=33,
    )
    for kind in ("generate", "extract", "chat"):
        harness.gateway.complete(chat_request(task_kind=kind))
    assert [harness.body(i)["model"] for i in range(3)] == [
        "model-generate-test",
        "model-extract-test",
        "model-chat-test",
    ]
    assert [request.extensions["timeout"]["read"] for request in harness.requests] == [111, 222, 33]


def test_A1_retry_count_comes_from_configuration_and_a_retried_call_is_logged_once(
    tmp_path: Path,
) -> None:
    harness = Harness(tmp_path, lambda request: error_response(500), anthropic_max_retries=1)
    with pytest.raises(GatewayError):
        harness.gateway.complete(chat_request())
    assert len(harness.requests) == 2  # the first attempt and one retry
    assert len(harness.log_rows()) == 1  # one gateway call, one log line


def test_A1_a_missing_key_is_a_config_error_naming_the_variable_and_sends_nothing(
    tmp_path: Path,
) -> None:
    harness = Harness(tmp_path, lambda request: ok_response(), anthropic_api_key=None)
    with pytest.raises(GatewayError) as caught:
        harness.gateway.complete(chat_request())
    assert caught.value.kind == "config"
    assert "ANTHROPIC_API_KEY" in str(caught.value)
    assert harness.requests == []
    assert harness.log_text() == ""


def test_A1_a_missing_model_is_a_config_error_naming_the_variable(tmp_path: Path) -> None:
    harness = Harness(tmp_path, lambda request: ok_response(), anthropic_model_chat=None)
    with pytest.raises(GatewayError) as caught:
        harness.gateway.complete(chat_request())
    assert caught.value.kind == "config"
    assert "ANTHROPIC_MODEL_CHAT" in str(caught.value)
    assert harness.requests == []


def test_A1_live_ai_switched_off_refuses_before_sending_or_logging(tmp_path: Path) -> None:
    harness = Harness(tmp_path, lambda request: ok_response(), live_ai_enabled=False)
    with pytest.raises(GatewayError) as completion:
        harness.gateway.complete(chat_request())
    with pytest.raises(GatewayError) as lookup:
        harness.gateway.describe_models()
    assert completion.value.kind == lookup.value.kind == "disabled"
    assert "LIVE_AI_ENABLED" in str(completion.value)
    assert harness.requests == []
    assert harness.log_text() == ""


@pytest.mark.parametrize(
    ("status", "kind", "retryable"),
    [
        (400, "bad_request", False),
        (401, "authentication", False),
        (403, "permission", False),
        (404, "model_unavailable", False),
        (429, "rate_limited", True),
        (500, "server", True),
        (529, "server", True),
    ],
)
def test_A1_http_errors_map_to_a_kind_and_retry_advice_and_are_logged(
    tmp_path: Path, status: int, kind: str, retryable: bool
) -> None:
    harness = Harness(tmp_path, lambda request: error_response(status))
    with pytest.raises(GatewayError) as caught:
        harness.gateway.complete(chat_request())
    error = caught.value
    assert (error.kind, error.retryable, error.status_code) == (kind, retryable, status)
    assert error.request_id == "req_test_err"
    assert f"HTTP {status}" in str(error)
    (row,) = harness.log_rows()
    assert (row["status"], row["error_type"], row["request_id"]) == ("error", kind, "req_test_err")
    assert row["tokens"] == NOT_RECORDED
    assert row["output_hash"] == NOT_RECORDED


def test_A1_a_connection_failure_names_the_root_cause_so_tls_or_proxy_problems_show(
    tmp_path: Path,
) -> None:
    cause = httpx2.ConnectError("[SSL: CERTIFICATE_VERIFY_FAILED] synthetic")
    harness = Harness(tmp_path, raises(cause))
    with pytest.raises(GatewayError) as caught:
        harness.gateway.complete(chat_request())
    assert caught.value.kind == "connection"
    assert caught.value.retryable is True
    assert "ConnectError" in str(caught.value)
    assert "CERTIFICATE_VERIFY_FAILED" in str(caught.value)
    assert harness.log_rows()[0]["error_type"] == "connection"


def test_A1_a_timeout_is_its_own_kind(tmp_path: Path) -> None:
    harness = Harness(tmp_path, raises(httpx2.ReadTimeout("synthetic timeout")))
    with pytest.raises(GatewayError) as caught:
        harness.gateway.complete(chat_request())
    assert caught.value.kind == "timeout"
    assert caught.value.retryable is True
    assert "ReadTimeout" in str(caught.value)


@pytest.mark.parametrize(
    ("stop_reason", "kind"),
    [("refusal", "refusal"), ("max_tokens", "truncated"), ("tool_use", "unexpected")],
)
def test_A1_a_reply_that_is_not_a_clean_end_is_an_error_and_is_logged_with_its_tokens(
    tmp_path: Path, stop_reason: str, kind: str
) -> None:
    harness = Harness(tmp_path, lambda request: ok_response(stop_reason=stop_reason, text="part"))
    with pytest.raises(GatewayError) as caught:
        harness.gateway.complete(chat_request())
    assert caught.value.kind == kind
    assert caught.value.retryable is False
    (row,) = harness.log_rows()
    assert (row["status"], row["error_type"]) == ("error", kind)
    assert row["tokens"] == {"input_tokens": 12, "output_tokens": 3}
    assert row["output_hash"] == canonical_hash({"text": "part"})


def _model_response(request: httpx2.Request) -> httpx2.Response:
    model_id = request.url.path.rsplit("/", 1)[-1]
    return httpx2.Response(
        200,
        json={
            "id": model_id,
            "type": "model",
            "display_name": f"Display {model_id}",
            "created_at": "2026-01-01T00:00:00Z",
            "max_input_tokens": 1000,
            "max_tokens": 100,
            "capabilities": {"image_input": {"supported": True}},
        },
    )


def test_A1_model_lookup_returns_limits_and_capabilities_as_returned_and_logs_nothing(
    tmp_path: Path,
) -> None:
    harness = Harness(tmp_path, _model_response)  # all three kinds use the same model string
    (info,) = harness.gateway.describe_models()
    assert len(harness.requests) == 1  # one lookup per distinct model string
    assert harness.requests[0].method == "GET"
    assert info.id == MODEL
    assert (info.max_input_tokens, info.max_tokens) == (1000, 100)
    assert info.capabilities == {"image_input": {"supported": True}}
    assert harness.log_text() == ""  # a lookup is not a model call


def test_A1_model_lookup_asks_once_per_distinct_model_string_in_sorted_order(
    tmp_path: Path,
) -> None:
    harness = Harness(
        tmp_path,
        _model_response,
        anthropic_model_generate="model-b",
        anthropic_model_extract="model-a",
        anthropic_model_chat="model-b",
    )
    assert [info.id for info in harness.gateway.describe_models()] == ["model-a", "model-b"]
