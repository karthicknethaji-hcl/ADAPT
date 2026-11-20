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
        self.gateway = Gateway(self.settings, transport=httpx2.MockTransport(record))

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


def test_scaffold_without_the_logger_pin_the_sdk_would_print_the_prompt(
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
