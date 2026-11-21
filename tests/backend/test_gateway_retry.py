"""The gateway's own retry policy. Stories: A4 (AIS-03, AIS-13; spec 02 section 4.6), A1 (AIS-20).

No test waits for real: the harness's sleeper records each wait. All replies are synthetic."""

from pathlib import Path
from typing import Any

import httpx2
import pytest

from ai.gateway import GatewayError, GatewayResult
from tests.backend.test_gateway import (
    Harness,
    chat_request,
    error_response,
    ok_response,
    raises,
)


def sequence(*responses: httpx2.Response | Exception) -> Any:
    """A handler that answers each request with the next response (the last one repeats)."""
    remaining = list(responses)

    def handler(request: httpx2.Request) -> httpx2.Response:
        item = remaining.pop(0) if len(remaining) > 1 else remaining[0]
        if isinstance(item, Exception):
            raise item
        return item

    return handler


def with_header(status: int, name: str, value: str) -> httpx2.Response:
    response = error_response(status)
    response.headers[name] = value
    return response


def test_A4_a_failure_is_retried_up_to_the_configured_count_with_doubling_waits(
    tmp_path: Path,
) -> None:
    harness = Harness(tmp_path, lambda request: error_response(500), anthropic_max_retries=3)
    with pytest.raises(GatewayError) as caught:
        harness.gateway.complete(chat_request())
    assert len(harness.requests) == 4
    waits = [s for s in harness.sleeps if s > 0]
    assert sum(waits) == pytest.approx(2.0 + 4.0 + 8.0)
    assert caught.value.kind == "server" and caught.value.attempts == 4


def test_A4_a_wait_is_never_longer_than_the_configured_limit(tmp_path: Path) -> None:
    harness = Harness(
        tmp_path,
        lambda request: error_response(500),
        anthropic_max_retries=3,
        anthropic_retry_wait_max_seconds=5,
    )
    with pytest.raises(GatewayError):
        harness.gateway.complete(chat_request())
    assert sum(harness.sleeps) == pytest.approx(2.0 + 4.0 + 5.0)


def test_A4_a_wait_is_made_in_slices_so_a_cancel_is_heard(tmp_path: Path) -> None:
    harness = Harness(tmp_path, lambda request: error_response(500), anthropic_max_retries=1)
    with pytest.raises(GatewayError):
        harness.gateway.complete(chat_request())
    assert max(harness.sleeps) <= 0.25 and len(harness.sleeps) == 8  # 2 seconds in 0.25 slices


@pytest.mark.parametrize(
    "failure",
    [
        error_response(500),
        error_response(529),
        error_response(429),
        httpx2.ReadTimeout("synthetic"),
        httpx2.ConnectError("synthetic"),
    ],
    ids=["500", "529 overloaded", "429 rate limit", "timeout", "connection"],
)
def test_A4_timeout_connection_overload_server_and_rate_limit_are_retried(
    tmp_path: Path, failure: httpx2.Response | Exception
) -> None:
    harness = Harness(tmp_path, sequence(failure), anthropic_max_retries=2)
    with pytest.raises(GatewayError) as caught:
        harness.gateway.complete(chat_request())
    assert len(harness.requests) == 3
    assert caught.value.retryable is True


@pytest.mark.parametrize("status", [400, 401, 403, 404, 408, 409, 413, 422])
def test_A4_nothing_else_is_retried_and_the_sdks_own_retrying_is_off(
    tmp_path: Path, status: int
) -> None:
    """The SDK retries 408 and 409 by itself. The gateway turns that off, so one request is sent."""
    harness = Harness(tmp_path, lambda request: error_response(status), anthropic_max_retries=3)
    with pytest.raises(GatewayError):
        harness.gateway.complete(chat_request())
    assert len(harness.requests) == 1 and harness.sleeps == []


@pytest.mark.parametrize("stop_reason", ["refusal", "max_tokens"])
def test_A4_a_refusal_or_a_cut_off_reply_is_not_retried(tmp_path: Path, stop_reason: str) -> None:
    harness = Harness(
        tmp_path,
        lambda request: ok_response(stop_reason=stop_reason, text="part"),
        anthropic_max_retries=3,
    )
    with pytest.raises(GatewayError):
        harness.gateway.complete(chat_request())
    assert len(harness.requests) == 1


def test_A4_the_servers_own_advice_header_does_not_override_the_policy(tmp_path: Path) -> None:
    harness = Harness(
        tmp_path,
        lambda request: with_header(500, "x-should-retry", "false"),
        anthropic_max_retries=1,
    )
    with pytest.raises(GatewayError):
        harness.gateway.complete(chat_request())
    assert len(harness.requests) == 2


def test_A4_zero_retries_sends_exactly_one_request(tmp_path: Path) -> None:
    harness = Harness(tmp_path, lambda request: error_response(500), anthropic_max_retries=0)
    with pytest.raises(GatewayError) as caught:
        harness.gateway.complete(chat_request())
    assert len(harness.requests) == 1 and caught.value.attempts == 1


def test_A4_a_retry_after_header_sets_the_wait(tmp_path: Path) -> None:
    harness = Harness(
        tmp_path,
        sequence(with_header(429, "retry-after", "7"), ok_response()),
        anthropic_max_retries=2,
    )
    result = harness.gateway.complete(chat_request())
    assert result.attempts == 2
    assert sum(harness.sleeps) == pytest.approx(7.0)


def test_A4_a_retry_after_longer_than_the_limit_stops_the_retrying_and_says_so(
    tmp_path: Path,
) -> None:
    harness = Harness(
        tmp_path,
        lambda request: with_header(429, "retry-after", "120"),
        anthropic_max_retries=3,
        anthropic_retry_wait_max_seconds=30,
    )
    with pytest.raises(GatewayError) as caught:
        harness.gateway.complete(chat_request())
    assert len(harness.requests) == 1 and harness.sleeps == []
    assert caught.value.retryable is True and caught.value.retry_after == 120.0
    assert caught.value.kind == "rate_limited"


@pytest.mark.parametrize("value", ["abc", "-5", "inf", "nan", "Wed, 21 Oct 2026 07:28:00 GMT", ""])
def test_A4_a_retry_after_that_is_not_a_plain_number_is_ignored(tmp_path: Path, value: str) -> None:
    harness = Harness(
        tmp_path, lambda request: with_header(429, "retry-after", value), anthropic_max_retries=1
    )
    with pytest.raises(GatewayError) as caught:
        harness.gateway.complete(chat_request())
    assert caught.value.retry_after is None
    assert sum(harness.sleeps) == pytest.approx(2.0)


def test_A4_a_call_that_succeeds_after_a_failure_returns_the_reply_and_logs_both(
    tmp_path: Path,
) -> None:
    harness = Harness(
        tmp_path, sequence(error_response(503), ok_response()), anthropic_max_retries=2
    )
    result = harness.gateway.complete(chat_request(), run_id="run-0001")
    assert isinstance(result, GatewayResult) and result.attempts == 2
    rows = harness.log_rows()
    assert [(row["attempt"], row["status"]) for row in rows] == [(1, "error"), (2, "ok")]
    assert {row["run_id"] for row in rows} == {"run-0001"}
    assert rows[0]["error_type"] == "server"


def test_A4_a_cancel_while_waiting_stops_before_the_next_call_and_keeps_the_log(
    tmp_path: Path,
) -> None:
    harness = Harness(tmp_path, lambda request: error_response(500), anthropic_max_retries=3)
    calls = {"n": 0}

    def stop_after_one_slice() -> bool:
        calls["n"] += 1
        return len(harness.sleeps) >= 1

    with pytest.raises(GatewayError) as caught:
        harness.gateway.complete(chat_request(), should_stop=stop_after_one_slice)
    assert caught.value.kind == "cancelled" and caught.value.retryable is False
    assert len(harness.requests) == 1 and len(harness.log_rows()) == 1
    assert len(harness.sleeps) == 1  # heard within one slice, not after the whole wait


def test_A4_a_stop_that_is_already_set_makes_no_wait_and_no_second_call(tmp_path: Path) -> None:
    harness = Harness(tmp_path, lambda request: error_response(500), anthropic_max_retries=3)
    with pytest.raises(GatewayError) as caught:
        harness.gateway.complete(chat_request(), should_stop=lambda: True)
    assert caught.value.kind == "cancelled" and harness.sleeps == []
    assert len(harness.requests) == 1


def test_A4_the_failure_names_what_failed_and_that_a_retry_makes_sense(tmp_path: Path) -> None:
    harness = Harness(tmp_path, raises(httpx2.ReadTimeout("synthetic")), anthropic_max_retries=1)
    with pytest.raises(GatewayError) as caught:
        harness.gateway.complete(chat_request())
    error = caught.value
    assert error.kind == "timeout" and error.retryable and error.log_status == "written"
    assert "No reply within the configured time" in str(error)


def test_A4_a_nothing_sent_error_reports_zero_attempts(tmp_path: Path) -> None:
    harness = Harness(tmp_path, lambda request: ok_response(), live_ai_enabled=False)
    with pytest.raises(GatewayError) as caught:
        harness.gateway.complete(chat_request())
    assert caught.value.attempts == 0 and harness.requests == []
