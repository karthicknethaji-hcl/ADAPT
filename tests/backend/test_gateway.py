"""Gateway tests with a fake transport: no network, no real key.

Story: A1 (AIS-01 to AIS-04, AIS-20, AIS-22). Every key, model name and reply below is synthetic.
These tests import the SDK to build the fake transport; only code under backend/ is restricted.
"""

import json
import logging
import os
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx2
import pytest
from pydantic import JsonValue, SecretStr

from ai import gateway as gateway_module
from ai.call_log import NOT_RECORDED, CallLog, CallLogEntry, canonical_hash
from ai.gateway import Gateway, GatewayError, GatewayRequest
from app.config import Settings
from tests.backend.helpers import SENTINEL_KEY, make_settings
from tests.backend.sse_support import as_stream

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


def real_client_gateway(tmp_path: Path, **settings: Any) -> Gateway:
    """A gateway with the real HTTP client (no fake transport). It builds the client but sends
    nothing: tests using it only inspect what the client is configured with."""
    values: dict[str, Any] = {
        "anthropic_api_key": SENTINEL_KEY,
        "anthropic_model_chat": MODEL,
        "live_ai_enabled": True,
        "llm_call_log": tmp_path / "calls.jsonl",
    }
    return Gateway(make_settings(**{**values, **settings}))


class Harness:
    """A gateway wired to a fake transport, with the requests it sent and its log file."""

    def __init__(self, tmp_path: Path, handler: Handler, **settings: Any) -> None:
        self.requests: list[httpx2.Request] = []
        self.sleeps: list[float] = []  # what the gateway would have waited; no test waits for real

        def record(request: httpx2.Request) -> httpx2.Response:
            self.requests.append(request)
            return as_stream(handler(request))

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
        self.gateway = Gateway(
            self.settings, transport=httpx2.MockTransport(record), sleep=self.sleeps.append
        )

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
        # Review finding L2: the SDK exception holds the request headers, so it must not be
        # attached to what we raise, as the cause or as the implicit context.
        assert error.__cause__ is None
        assert error.__context__ is None
    texts.append(harness.log_text())
    assert harness.log_text() != ""  # a call that reached the API is always logged
    assert all(SENTINEL_KEY not in text for text in texts)
    assert any("[redacted]" in text for text in texts) == (scenario != "success")


def test_A1_ambient_anthropic_variables_cannot_replace_the_key_or_add_headers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Review finding H2: the SDK reads ANTHROPIC_CUSTOM_HEADERS even when a key is passed, and it
    # is merged after the credential, so it could replace the key and inject headers.
    ambient = {
        "ANTHROPIC_BASE_URL": "https://ambient.invalid",
        "ANTHROPIC_AUTH_TOKEN": "ambient-token-SENTINEL",
        "ANTHROPIC_CUSTOM_HEADERS": "Authorization: Bearer ambient-other-token\nX-Injected: 1",
        "ANTHROPIC_PROFILE": "no-such-profile",
        "ANTHROPIC_CONFIG_DIR": str(tmp_path / "no-config"),
        "ANTHROPIC_FEDERATION_RULE_ID": "ambient-rule",
        "ANTHROPIC_ORGANIZATION_ID": "ambient-org",
        "ANTHROPIC_IDENTITY_TOKEN": "ambient-identity",
    }
    for name, value in ambient.items():
        monkeypatch.setenv(name, value)
    harness = Harness(tmp_path, lambda request: ok_response())
    harness.gateway.complete(chat_request())
    request = harness.requests[0]
    assert request.url.host == "api.anthropic.com"
    headers = {name.lower(): value for name, value in request.headers.items()}
    assert any(SENTINEL_KEY in value for value in headers.values())  # the configured key was used
    assert not any("ambient" in value for value in headers.values())
    assert "x-injected" not in headers
    for name, value in ambient.items():  # and the variables are put back afterwards
        assert os.environ[name] == value


def test_A1_a_redirect_is_never_followed_so_the_prompt_goes_to_one_host(tmp_path: Path) -> None:
    # Review finding M2: the SDK follows redirects by default, including a cross-host 307 that
    # re-sends the whole request body.
    def redirect(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(307, headers={"location": "https://other.example/v1/messages"})

    harness = Harness(tmp_path, redirect)
    with pytest.raises(GatewayError) as caught:
        harness.gateway.complete(chat_request())
    assert [request.url.host for request in harness.requests] == ["api.anthropic.com"]
    assert (caught.value.kind, caught.value.status_code) == ("unexpected", 307)
    assert harness.log_rows()[0]["error_type"] == "unexpected"


def test_A1_sdk_debug_logging_cannot_print_the_prompt(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    # Review finding M4: ANTHROPIC_LOG=debug makes the SDK log whole request bodies. The env
    # variable is read when the SDK is imported, so this sets the logger levels it would set.
    document_text = "CONFIDENTIAL-DOC-TEXT-7731"
    logging.getLogger("anthropic").setLevel(logging.DEBUG)
    logging.getLogger("httpx2").setLevel(logging.DEBUG)
    caplog.set_level(logging.DEBUG)
    harness = Harness(tmp_path, lambda request: ok_response())
    harness.gateway.complete(chat_request(user_text=document_text))
    assert document_text not in caplog.text
    assert logging.getLogger("anthropic").level == logging.WARNING


def test_A1_scaffold_without_the_logger_pin_the_sdk_would_print_the_prompt(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A control for the test above: it proves that test can fail, by switching the pin off.
    document_text = "CONFIDENTIAL-DOC-TEXT-7731"
    monkeypatch.setattr(gateway_module, "_quiet_sdk_loggers", lambda: None)
    logging.getLogger("anthropic").setLevel(logging.DEBUG)
    caplog.set_level(logging.DEBUG)
    harness = Harness(tmp_path, lambda request: ok_response())
    harness.gateway.complete(chat_request(user_text=document_text))
    assert document_text in caplog.text
    logging.getLogger("anthropic").setLevel(logging.WARNING)  # leave the logger as we found it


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
    assert [request.extensions["timeout"]["connect"] for request in harness.requests] == [
        10.0,
        10.0,
        10.0,
    ]  # the connect timeout is short whatever the task time is
    assert [harness.body(i)["model"] for i in range(3)] == [
        "model-generate-test",
        "model-extract-test",
        "model-chat-test",
    ]
    assert [request.extensions["timeout"]["read"] for request in harness.requests] == [111, 222, 33]


def test_A1_retry_count_comes_from_configuration_and_every_attempt_is_logged(
    tmp_path: Path,
) -> None:
    """M3 changed this: the gateway retries by its own policy (the SDK's is off) and writes one line
    for each attempt that reached the API, numbered, so the log shows what really happened."""
    harness = Harness(tmp_path, lambda request: error_response(500), anthropic_max_retries=1)
    with pytest.raises(GatewayError) as caught:
        harness.gateway.complete(chat_request())
    assert len(harness.requests) == 2  # the first attempt and one retry
    assert [row["attempt"] for row in harness.log_rows()] == [1, 2]
    assert caught.value.attempts == 2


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


def model_response(request: httpx2.Request) -> httpx2.Response:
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
    harness = Harness(tmp_path, model_response)  # all three kinds use the same model string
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
        model_response,
        anthropic_model_generate="model-b",
        anthropic_model_extract="model-a",
        anthropic_model_chat="model-b",
    )
    assert [info.id for info in harness.gateway.describe_models()] == ["model-a", "model-b"]


def test_A1_a_model_lookup_that_returns_a_page_is_a_gateway_error(tmp_path: Path) -> None:
    page = httpx2.Response(200, text="<html>login</html>", headers={"content-type": "text/html"})
    harness = Harness(tmp_path, lambda request: page)
    with pytest.raises(GatewayError) as caught:
        harness.gateway.describe_models()
    assert caught.value.kind == "unexpected"
    assert caught.value.__context__ is None


@pytest.mark.parametrize(
    "reply",
    [
        pytest.param(
            lambda: httpx2.Response(
                200, text="<html>login required</html>", headers={"content-type": "text/html"}
            ),
            id="html-page",
        ),
        pytest.param(lambda: httpx2.Response(200, json={}), id="empty-json"),
        pytest.param(
            lambda: httpx2.Response(200, json={**message_json(), "usage": None}), id="no-usage"
        ),
        pytest.param(
            lambda: httpx2.Response(
                200, content=b"{not json", headers={"content-type": "application/json"}
            ),
            id="broken-json",
        ),
    ],
)
def test_A1_a_reply_that_is_not_a_usable_message_is_a_logged_gateway_error(
    tmp_path: Path, reply: Callable[[], httpx2.Response]
) -> None:
    # Review finding H1: a proxy or login page answering 200 used to escape as a raw exception
    # with no log line.
    harness = Harness(tmp_path, lambda request: reply())
    with pytest.raises(GatewayError) as caught:
        harness.gateway.complete(chat_request())
    assert caught.value.kind == "unexpected"
    assert caught.value.__cause__ is None
    assert caught.value.__context__ is None
    (row,) = harness.log_rows()
    assert (row["status"], row["error_type"]) == ("error", "unexpected")
    assert row["tokens"] == NOT_RECORDED
    assert row["output_hash"] == NOT_RECORDED


def test_A1_a_lone_surrogate_in_a_reply_is_replaced_and_the_call_is_still_logged(
    tmp_path: Path,
) -> None:
    # Review finding H1: such text cannot be hashed as UTF-8 and used to lose the paid reply.
    body = json.dumps(message_json(text="a\ud800b")).encode("ascii")
    reply = httpx2.Response(
        200, content=body, headers={"content-type": "application/json", "request-id": "req_x"}
    )
    harness = Harness(tmp_path, lambda request: reply)
    result = harness.gateway.complete(chat_request())
    assert result.text == "a?b"
    (row,) = harness.log_rows()
    assert row["status"] == "ok"
    assert row["output_hash"] == canonical_hash({"text": "a?b"})


def test_A1_an_unwritable_call_log_stops_the_call_before_anything_is_sent(tmp_path: Path) -> None:
    # A directory where the log file should be makes opening it fail. The check runs first, so no
    # request is sent and no money is spent on a reply that could not be logged.
    harness = Harness(tmp_path, lambda request: ok_response(), llm_call_log=tmp_path)
    with pytest.raises(GatewayError) as caught:
        harness.gateway.complete(chat_request())
    assert caught.value.kind == "log_unwritable"
    assert caught.value.log_status == "not_attempted"
    assert harness.requests == []
    assert SENTINEL_KEY not in str(caught.value)


def fail_every_log_write(monkeypatch: pytest.MonkeyPatch) -> None:
    """The log passes its check before sending, then fails when the line is written."""

    def refuse(self: CallLog, entry: CallLogEntry) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(CallLog, "append", refuse)


def test_A1_a_reply_is_returned_not_discarded_when_its_log_line_cannot_be_written(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = Harness(tmp_path, lambda request: ok_response())
    fail_every_log_write(monkeypatch)
    result = harness.gateway.complete(chat_request())
    assert result.text == "ready"
    assert result.log_status == "failed"
    assert len(harness.requests) == 1


def test_A1_a_failed_call_whose_log_line_cannot_be_written_raises_its_own_error_marked_failed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = Harness(tmp_path, lambda request: error_response(401))
    fail_every_log_write(monkeypatch)
    with pytest.raises(GatewayError) as caught:
        harness.gateway.complete(chat_request())
    assert caught.value.kind == "authentication"
    assert caught.value.log_status == "failed"


def test_A1_a_written_line_is_reported_as_written(tmp_path: Path) -> None:
    harness = Harness(tmp_path, lambda request: ok_response())
    assert harness.gateway.complete(chat_request()).log_status == "written"
    harness_401 = Harness(tmp_path / "second", lambda request: error_response(401))
    with pytest.raises(GatewayError) as caught:
        harness_401.gateway.complete(chat_request())
    assert caught.value.log_status == "written"


def test_A1_errors_raised_before_sending_write_no_line_and_say_so(tmp_path: Path) -> None:
    harness = Harness(tmp_path, lambda request: ok_response(), live_ai_enabled=False)
    with pytest.raises(GatewayError) as caught:
        harness.gateway.complete(chat_request())
    assert caught.value.log_status == "not_attempted"
    assert harness.log_text() == ""


def test_A1_ambient_proxy_and_certificate_variables_are_ignored(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The client is built from an allow-list with trust_env=False. A proxy in the shell is not
    # used, and a certificate file path in the shell, even a broken one, is not even opened.
    monkeypatch.setenv("HTTPS_PROXY", "http://ambient-proxy.invalid:9")
    monkeypatch.setenv("ALL_PROXY", "http://ambient-proxy.invalid:9")
    monkeypatch.setenv("SSL_CERT_FILE", str(tmp_path / "missing.pem"))
    monkeypatch.setenv("SSL_CERT_DIR", str(tmp_path / "missing-dir"))
    summary = real_client_gateway(tmp_path).describe_network()
    assert summary.proxy == "none (direct connection)"
    assert summary.verification == "certificates required and hostname checked"
    assert "ambient" not in summary.model_dump_json()


@pytest.mark.skipif(
    sys.platform not in ("win32", "darwin"), reason="truststore is the default here"
)
def test_A1_the_default_trust_is_the_operating_system_certificate_store(tmp_path: Path) -> None:
    # What the first two live calls used, and what the gateway must keep using by default.
    summary = real_client_gateway(tmp_path).describe_network()
    assert summary.trust == "operating system certificate store (truststore)"
    assert summary.verification == "certificates required and hostname checked"


def test_A1_an_explicit_proxy_is_used_and_its_credentials_are_never_shown(tmp_path: Path) -> None:
    settings = {"anthropic_proxy": "http://user:proxy-password-123@proxy.invalid:3128"}
    summary = real_client_gateway(tmp_path, **settings).describe_network()
    assert summary.proxy == "proxy.invalid:3128"
    assert "proxy-password-123" not in summary.model_dump_json()
    assert "user" not in (summary.proxy or "")


def test_A1_an_explicit_ca_bundle_is_loaded_named_and_verified(tmp_path: Path) -> None:
    certifi = pytest.importorskip("certifi")  # a real PEM file to load; not used otherwise
    summary = real_client_gateway(
        tmp_path, anthropic_ca_bundle=Path(certifi.where())
    ).describe_network()
    assert summary.trust is not None
    assert summary.trust.startswith("CA bundle file ")
    assert summary.verification == "certificates required and hostname checked"


def test_A1_a_missing_or_unreadable_ca_bundle_is_a_config_error_naming_the_variable(
    tmp_path: Path,
) -> None:
    not_a_certificate = tmp_path / "not-a-cert.pem"
    not_a_certificate.write_text("this is not a certificate", encoding="utf-8")
    for bundle in (tmp_path / "missing.pem", not_a_certificate):
        with pytest.raises(GatewayError) as caught:
            real_client_gateway(tmp_path, anthropic_ca_bundle=bundle).describe_network()
        assert caught.value.kind == "config"
        assert "ANTHROPIC_CA_BUNDLE" in str(caught.value)


def test_A1_the_network_summary_confirms_only_what_it_can_read_back(tmp_path: Path) -> None:
    harness = Harness(tmp_path, lambda request: ok_response())  # a fake transport, no real pool
    summary = harness.gateway.describe_network()
    assert (summary.proxy, summary.trust, summary.verification) == (None, None, None)


def pool_for_the_api(gateway: Gateway) -> Any:
    """The connection pool the real client uses for the API URL. Private attributes, for tests."""
    gateway.describe_network()  # builds the client; sends nothing
    http_client = gateway._http_client
    assert http_client is not None
    transport: Any = http_client._transport_for_url(httpx2.URL("https://api.anthropic.com"))
    return transport._pool


def test_A1_an_https_proxy_uses_the_gateways_trust_not_the_shells_certificate_variables(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Review finding M-1. Without this, httpcore builds the TLS context for an https:// proxy
    # itself, and reads SSL_CERT_FILE; here that file does not exist, so the client would not build.
    monkeypatch.setenv("SSL_CERT_FILE", str(tmp_path / "missing.pem"))
    monkeypatch.setenv("SSL_CERT_DIR", str(tmp_path / "missing-dir"))
    gateway = real_client_gateway(tmp_path, anthropic_proxy="https://proxy.invalid:3129")
    pool = pool_for_the_api(gateway)
    assert pool._proxy_ssl_context is not None
    assert pool._proxy_ssl_context is pool._ssl_context  # the same trust for both hops
    summary = gateway.describe_network()
    assert summary.proxy == "proxy.invalid:3129"
    assert summary.proxy_tls is not None
    assert summary.proxy_tls.startswith("https: TLS to the proxy uses the same")


def test_A1_an_https_proxy_uses_the_explicit_ca_bundle_for_the_proxy_hop_too(
    tmp_path: Path,
) -> None:
    certifi = pytest.importorskip("certifi")
    gateway = real_client_gateway(
        tmp_path,
        anthropic_proxy="https://proxy.invalid:3129",
        anthropic_ca_bundle=Path(certifi.where()),
    )
    pool = pool_for_the_api(gateway)
    assert pool._proxy_ssl_context is gateway._ca_context
    assert pool._ssl_context is gateway._ca_context


def test_A1_an_http_proxy_gets_no_tls_context_and_is_said_to_be_unencrypted(
    tmp_path: Path,
) -> None:
    gateway = real_client_gateway(tmp_path, anthropic_proxy="http://proxy.invalid:3128")
    assert pool_for_the_api(gateway)._proxy_ssl_context is None  # httpcore refuses one for http
    summary = gateway.describe_network()
    assert summary.proxy_tls == "http: the connection to the proxy itself is not encrypted"


def test_A1_the_real_client_keeps_the_sdks_tcp_keepalive_options_direct_and_proxied(
    tmp_path: Path,
) -> None:
    # Review finding M-3. Passing a transport makes the SDK skip its own transport setup, which
    # includes keepalive. The gateway copies those options, so a long call survives idle firewalls.
    import socket

    for settings in ({}, {"anthropic_proxy": "http://proxy.invalid:3128"}):
        pool = pool_for_the_api(real_client_gateway(tmp_path, **settings))
        options = pool._socket_options
        assert options is not None
        assert (socket.SOL_SOCKET, socket.SO_KEEPALIVE, True) in options


def test_A1_the_sdk_client_is_built_from_exactly_the_allowed_arguments(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The allow-list, pinned: if the gateway starts passing something else, or stops passing
    # open_telemetry=False, this fails. Review nit: OpenTelemetry tracing stays off.
    import anthropic

    captured: dict[str, Any] = {}

    class Spy(anthropic.Anthropic):
        def __init__(self, **kwargs: Any) -> None:
            captured.update(kwargs)
            super().__init__(**kwargs)

    monkeypatch.setattr(anthropic, "Anthropic", Spy)
    real_client_gateway(tmp_path).describe_network()
    assert set(captured) == {"api_key", "base_url", "max_retries", "http_client", "open_telemetry"}
    assert captured["open_telemetry"] is False
    assert captured["base_url"] == "https://api.anthropic.com"
    assert captured["http_client"].follow_redirects is False
    assert captured["http_client"].trust_env is False


def test_A1_racing_threads_build_one_client_between_them(tmp_path: Path) -> None:
    # Review finding L-3: without a lock, racing threads each built a client and dropped the rest.
    import threading

    harness = Harness(tmp_path, lambda request: ok_response())
    barrier = threading.Barrier(8)
    clients: list[object] = []

    def build() -> None:
        barrier.wait()
        clients.append(harness.gateway._get_client())

    threads = [threading.Thread(target=build) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(clients) == 8
    assert len({id(client) for client in clients}) == 1


def test_A1_the_connect_timeout_is_short_and_the_read_timeout_is_the_tasks_own(
    tmp_path: Path,
) -> None:
    # Review finding L-1: a bare float made the connect timeout the whole task time as well.
    harness = Harness(
        tmp_path,
        lambda request: ok_response(),
        anthropic_timeout_seconds_generate=120,
        anthropic_timeout_seconds_chat=4,
    )
    harness.gateway.complete(chat_request(task_kind="generate"))
    harness.gateway.complete(chat_request(task_kind="chat"))
    generate, chat = (request.extensions["timeout"] for request in harness.requests)
    assert (generate["connect"], generate["read"]) == (10.0, 120.0)
    assert (chat["connect"], chat["read"]) == (4.0, 4.0)  # never longer than the task's own time


def test_A1_a_changed_internal_shape_gives_an_unconfirmed_summary_not_an_exception(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Review finding L-2: the read-back uses private attributes of the HTTP library.
    gateway = real_client_gateway(tmp_path)
    gateway.describe_network()
    http_client = gateway._http_client
    assert http_client is not None

    class Pool:
        _proxy_url = "http://proxy.invalid:3128"  # a str, where the library has an object

    class Transport:
        _pool = Pool()

    monkeypatch.setattr(http_client, "_transport_for_url", lambda url: Transport())
    summary = gateway.describe_network()
    assert (summary.proxy, summary.trust, summary.verification) == (None, None, None)
    monkeypatch.setattr(http_client, "_transport_for_url", lambda: 1)  # another signature
    assert gateway.describe_network().proxy is None


def test_A1_an_ipv6_proxy_is_shown_with_brackets(tmp_path: Path) -> None:
    summary = real_client_gateway(tmp_path, anthropic_proxy="http://[::1]:8080").describe_network()
    assert summary.proxy == "[::1]:8080"


def test_A1_a_ca_bundle_path_with_a_nul_byte_is_a_config_error_not_a_crash(tmp_path: Path) -> None:
    with pytest.raises(GatewayError) as caught:
        real_client_gateway(
            tmp_path, anthropic_ca_bundle=Path("bad\x00name.pem")
        ).describe_network()
    assert caught.value.kind == "config"
    assert "ANTHROPIC_CA_BUNDLE" in str(caught.value)


# --- untrusted text from the server and from the caller (review findings H-1, M-2, L-6) ---


def json_reply(obj: dict[str, Any], headers: dict[str, str] | None = None) -> httpx2.Response:
    """A 200 reply whose JSON is written with ASCII escapes, so a lone surrogate survives."""
    all_headers = {"content-type": "application/json", **(headers or {})}
    return httpx2.Response(200, content=json.dumps(obj).encode("ascii"), headers=all_headers)


def json_handler(headers: dict[str, str] | None = None, **message: Any) -> Handler:
    """A handler that answers every request with json_reply(message_json(**message))."""

    def handler(request: httpx2.Request) -> httpx2.Response:
        return json_reply(message_json(**message), headers)

    return handler


def test_A1_a_lone_surrogate_in_the_model_name_does_not_lose_the_reply(tmp_path: Path) -> None:
    harness = Harness(tmp_path, lambda request: json_reply(message_json(model="a\ud800b")))
    result = harness.gateway.complete(chat_request())
    assert result.text == "ready"
    assert result.model_served == NOT_RECORDED  # not a plain identifier
    assert result.log_status == "written"
    (row,) = harness.log_rows()  # the line is valid JSON
    assert row["model"] == NOT_RECORDED


def test_A1_a_request_with_a_lone_surrogate_is_refused_before_any_call(tmp_path: Path) -> None:
    for field in ("stage", "unit", "prompt_id", "system", "user_text"):
        with pytest.raises(ValueError, match="UTF-8"):
            chat_request(**{field: "a\ud800b"})


def test_A1_a_log_field_that_cannot_be_encoded_is_escaped_not_fatal(tmp_path: Path) -> None:
    log = CallLog(tmp_path / "calls.jsonl")
    entry = CallLogEntry.model_validate(
        {
            "timestamp": "2026-01-01T00:00:00.000Z",
            "user": "local",
            "stage": "a\ud800b",
            "unit": NOT_RECORDED,
            "model": "m",
            "prompt_id": "p",
            "prompt_version": 0,
            "input_hash": "a" * 64,
            "output_hash": "b" * 64,
            "tokens": NOT_RECORDED,
            "cost": NOT_RECORDED,
            "org_and_key_alias": {"org": NOT_RECORDED, "key_alias": NOT_RECORDED},
            "training_use_blocked_confirmed": NOT_RECORDED,
            "status": "ok",
            "error_type": NOT_RECORDED,
            "request_id": "r",
        }
    )
    log.append(entry)
    row = json.loads(log.path.read_text(encoding="utf-8"))
    assert "\\ud800" in log.path.read_text(encoding="utf-8")  # a JSON escape in the file
    assert row["stage"] == "a\ud800b"  # one valid line, and parsing it gives the value back


def test_A1_a_value_error_while_writing_the_log_is_reported_as_failed_not_raised(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = Harness(tmp_path, lambda request: ok_response())

    def refuse(self: CallLog, entry: CallLogEntry) -> None:
        raise UnicodeEncodeError("utf-8", "x", 0, 1, "synthetic")

    monkeypatch.setattr(CallLog, "append", refuse)
    assert harness.gateway.complete(chat_request()).log_status == "failed"


def test_A1_a_stop_reason_that_echoes_the_key_or_is_huge_is_redacted_and_cut(
    tmp_path: Path,
) -> None:
    for stop_reason in (SENTINEL_KEY, "y" * 5000, "line1\nFAKE LOG LINE\x1b[31mred"):
        harness = Harness(tmp_path, json_handler(stop_reason=stop_reason))
        with pytest.raises(GatewayError) as caught:
            harness.gateway.complete(chat_request())
        shown = str(caught.value)
        assert SENTINEL_KEY not in shown
        assert len(shown) < 400
        assert "\n" not in shown
        assert "\x1b" not in shown


def test_A1_a_request_id_or_model_that_holds_the_key_or_is_huge_reads_not_recorded(
    tmp_path: Path,
) -> None:
    for bad in (SENTINEL_KEY, "x" * 50000, "has space", "line1\nline2"):
        harness = Harness(tmp_path, json_handler({"request-id": bad}, model=bad))
        result = harness.gateway.complete(chat_request())
        assert result.request_id == NOT_RECORDED
        assert result.model_served == NOT_RECORDED
        assert SENTINEL_KEY not in harness.log_text()
        assert "x" * 1000 not in harness.log_text()


def test_A1_a_request_id_on_an_error_reply_gets_the_same_treatment(tmp_path: Path) -> None:
    def reply(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(
            401,
            json={"type": "error", "error": {"type": "api_error", "message": "no"}},
            headers={"request-id": SENTINEL_KEY},
        )

    harness = Harness(tmp_path, reply)
    with pytest.raises(GatewayError) as caught:
        harness.gateway.complete(chat_request())
    assert caught.value.request_id is None
    assert SENTINEL_KEY not in harness.log_text()
    assert harness.log_rows()[0]["request_id"] == NOT_RECORDED


def test_A1_server_error_text_is_one_printable_line(tmp_path: Path) -> None:
    # Review finding L-6: newlines, escape codes and lone surrogates stayed in the message.
    message = "line1\nFAKE LOG LINE \x1b[31mred\x1b[0m x\ud800y"
    body = json.dumps({"type": "error", "error": {"type": "api_error", "message": message}})
    harness = Harness(
        tmp_path,
        lambda request: httpx2.Response(
            400, content=body.encode("ascii"), headers={"content-type": "application/json"}
        ),
    )
    with pytest.raises(GatewayError) as caught:
        harness.gateway.complete(chat_request())
    shown = str(caught.value)
    assert shown.isprintable()
    assert "FAKE LOG LINE" in shown  # kept as text, just not as a second line
    shown.encode("utf-8")  # and it can be sent as JSON or printed


def test_A1_redaction_also_covers_the_decoded_proxy_password_and_its_basic_auth_form(
    tmp_path: Path,
) -> None:
    # Review finding L-5. The URL carries the password percent-encoded; a library may print the
    # decoded one, or the base64 of user:password as an Authorization header.
    import base64

    gateway = real_client_gateway(
        tmp_path, anthropic_proxy="http://user:p%40ss%3Aw0rd@proxy.invalid:3128"
    )
    basic = base64.b64encode(b"user:p@ss:w0rd").decode()
    for text in (
        "password p@ss:w0rd rejected",
        f"Proxy-Authorization: Basic {basic}",
        "raw form p%40ss%3Aw0rd",
    ):
        shown = gateway._redact(text)
        assert "p@ss:w0rd" not in shown
        assert basic not in shown
        assert "p%40ss%3Aw0rd" not in shown
        assert "[redacted]" in shown


def test_A1_redaction_also_covers_the_escaped_forms_of_a_key_and_a_proxy_password(
    tmp_path: Path,
) -> None:
    # Review finding M1. A key like this is refused by the config loader, so the settings are built
    # without validation to prove the second line of defence: the gateway redacts the backslash-
    # escaped form that an HTTP library prints in its error text.
    key = "sk-ant-\x07-control-inside"
    text = f"Illegal header value {('Bearer ' + key).encode()!r} in the request"
    settings = Settings.model_construct(
        anthropic_api_key=SecretStr(key),
        anthropic_model_chat=MODEL,
        anthropic_max_retries=0,
        live_ai_enabled=True,
        llm_call_log=tmp_path / "calls.jsonl",
    )
    gateway = Gateway(settings, transport=httpx2.MockTransport(raises(httpx2.ConnectError(text))))
    with pytest.raises(GatewayError) as caught:
        gateway.complete(chat_request())
    shown = str(caught.value)
    assert "[redacted]" in shown
    for leaked in ("sk-ant", "control-inside", "x07"):
        assert leaked not in shown


def test_A1_redaction_covers_a_proxy_url_and_its_password(tmp_path: Path) -> None:
    # Tested on the redaction function itself: a proxy mount would take priority over a fake
    # transport and send the test to the network.
    proxy = "http://user:proxy-password-123@proxy.invalid:3128"
    gateway = real_client_gateway(tmp_path, anthropic_proxy=proxy)
    redact = gateway._redact  # the private method is the unit under test
    for text in (
        f"proxy error talking to {proxy}",
        "the password proxy-password-123 was rejected",
        f"json form {json.dumps(proxy)}",
    ):
        shown = redact(text)
        assert "proxy-password-123" not in shown
        assert "[redacted]" in shown


def test_A1_a_reply_with_no_text_is_an_error_and_is_logged_with_its_tokens(
    tmp_path: Path,
) -> None:
    harness = Harness(tmp_path, lambda request: ok_response(text=""))
    with pytest.raises(GatewayError) as caught:
        harness.gateway.complete(chat_request())
    assert caught.value.kind == "unexpected"
    (row,) = harness.log_rows()
    assert (row["status"], row["error_type"]) == ("error", "unexpected")
    assert row["tokens"] == {"input_tokens": 12, "output_tokens": 3}


def test_A1_server_text_in_an_error_is_bounded_and_never_echoes_the_prompt(
    tmp_path: Path,
) -> None:
    # Review finding M5: a block page that echoes the request used to be copied into the message.
    page = httpx2.Response(
        403,
        text=f"<html>blocked: {PROMPT_TEXT}</html>" * 200,
        headers={"content-type": "text/html", "request-id": "req_test_err"},
    )
    harness = Harness(tmp_path, lambda request: page)
    with pytest.raises(GatewayError) as caught:
        harness.gateway.complete(chat_request())
    assert PROMPT_TEXT not in str(caught.value)
    assert "no detail" in str(caught.value)
    assert len(str(caught.value)) < 200


def test_A1_a_long_api_error_message_is_cut_to_300_characters(tmp_path: Path) -> None:
    harness = Harness(tmp_path, lambda request: error_response(400, "y" * 5000))
    with pytest.raises(GatewayError) as caught:
        harness.gateway.complete(chat_request())
    assert str(caught.value).endswith("...")
    assert "y" * 300 not in str(caught.value)
    assert len(str(caught.value)) < 400


# --- performance work (23 Nov 2026): latency, cache tokens and rate-limit headers in the log ---


def test_P0_the_log_line_holds_the_latency_and_leaves_unknown_cache_tokens_out(
    tmp_path: Path,
) -> None:
    harness = Harness(tmp_path, lambda request: ok_response())
    result = harness.gateway.complete(chat_request())
    (row,) = harness.log_rows()
    assert isinstance(row["latency_ms"], int) and row["latency_ms"] >= 0
    assert row["latency_ms"] <= result.latency_ms + 5
    assert row["tokens"] == {"input_tokens": 12, "output_tokens": 3}  # no cache keys when unknown
    assert "rate_limit" not in row  # none sent, none written
    assert (result.cache_creation_input_tokens, result.cache_read_input_tokens) == (None, None)
    assert result.rate_limit == {}


def test_P0_cache_tokens_and_rate_limit_headers_are_logged_when_the_api_sends_them(
    tmp_path: Path,
) -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        body = message_json()
        body["usage"] = {
            "input_tokens": 12,
            "output_tokens": 3,
            "cache_creation_input_tokens": 1000,
            "cache_read_input_tokens": 0,
        }
        return httpx2.Response(
            200,
            json=body,
            headers={
                "request-id": "req_test_1",
                "anthropic-ratelimit-output-tokens-limit": "90000",
                "anthropic-ratelimit-output-tokens-remaining": "89000",
                "anthropic-ratelimit-output-tokens-reset": "2026-11-23T10:00:00Z",
                "x-other": "ignored",
            },
        )

    harness = Harness(tmp_path, handler)
    result = harness.gateway.complete(chat_request())
    assert (result.cache_creation_input_tokens, result.cache_read_input_tokens) == (1000, 0)
    (row,) = harness.log_rows()
    assert row["tokens"] == {
        "input_tokens": 12,
        "output_tokens": 3,
        "cache_creation_input_tokens": 1000,
        "cache_read_input_tokens": 0,
    }
    assert row["rate_limit"] == {
        "output-tokens-limit": "90000",
        "output-tokens-remaining": "89000",
        "output-tokens-reset": "2026-11-23T10:00:00Z",
    }


def test_P0_a_rate_limit_header_that_is_not_short_and_plain_is_dropped() -> None:
    from ai.gateway import rate_limit_snapshot

    shown = rate_limit_snapshot(
        {
            "anthropic-ratelimit-requests-limit": "50",
            "anthropic-ratelimit-requests-reset": "x" * 200,
            "anthropic-ratelimit-requests-note": "a\nb",
            "content-type": "application/json",
        }
    )
    assert shown == {"requests-limit": "50"}
    assert rate_limit_snapshot(None) == {}


def test_P0_a_rate_limited_failure_logs_its_headers_and_latency(tmp_path: Path) -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        response = error_response(429)
        response.headers["anthropic-ratelimit-output-tokens-remaining"] = "0"
        response.headers["retry-after"] = "5"
        return response

    harness = Harness(tmp_path, handler)
    with pytest.raises(GatewayError) as caught:
        harness.gateway.complete(chat_request())
    assert caught.value.kind == "rate_limited"
    assert caught.value.rate_limit == {"output-tokens-remaining": "0"}
    (row,) = harness.log_rows()
    assert row["status"] == "error"
    assert row["rate_limit"] == {"output-tokens-remaining": "0"}
    assert isinstance(row["latency_ms"], int)
