"""The gateway reads a reply as a stream (23 Nov 2026; spec 02 AIS-03, AIS-12): a reply arrives in
pieces and is used only when it is whole, the request id and the rate-limit headers come from the
stream, a Cancel is heard while the model writes, and an error event inside an open stream is an
overload or a rate limit to retry, not an "unexpected response"."""

from pathlib import Path

import httpx2
import pytest

from ai.gateway import GatewayError
from tests.backend.sse_support import _event, events_of
from tests.backend.test_gateway import Harness, chat_request, message_json


def stream_response(body: str, *, headers: dict[str, str] | None = None) -> httpx2.Response:
    return httpx2.Response(
        200,
        headers={
            "content-type": "text/event-stream",
            "request-id": "req_stream_1",
            **(headers or {}),
        },
        content=body.encode(),
    )


def test_P4_a_reply_that_comes_in_many_pieces_is_joined_whole(tmp_path: Path) -> None:
    text = "The department head approves the request. " * 40
    body = events_of(message_json(text=text), pieces=25)
    harness = Harness(tmp_path, lambda request: stream_response(body))
    result = harness.gateway.complete(chat_request())
    assert result.text == text and result.stop_reason == "end_turn"
    assert (result.input_tokens, result.output_tokens) == (12, 3)
    assert result.request_id == "req_stream_1"
    (row,) = harness.log_rows()
    assert row["status"] == "ok" and row["tokens"]["output_tokens"] == 3


def test_P4_the_request_is_a_streaming_request_and_the_headers_come_from_the_stream(
    tmp_path: Path,
) -> None:
    body = events_of(message_json())
    harness = Harness(
        tmp_path,
        lambda request: stream_response(
            body, headers={"anthropic-ratelimit-output-tokens-remaining": "1999000"}
        ),
    )
    result = harness.gateway.complete(chat_request())
    assert harness.body()["stream"] is True
    assert result.rate_limit == {"output-tokens-remaining": "1999000"}
    assert harness.log_rows()[0]["rate_limit"] == {"output-tokens-remaining": "1999000"}


def test_P4_a_reply_cut_off_at_max_tokens_is_still_reported_as_truncated(tmp_path: Path) -> None:
    body = events_of(message_json(stop_reason="max_tokens", text='{"units": [{"id"'))
    harness = Harness(tmp_path, lambda request: stream_response(body))
    with pytest.raises(GatewayError) as caught:
        harness.gateway.complete(chat_request())
    assert caught.value.kind == "truncated"


def test_P4_a_cancel_is_heard_while_the_model_writes_and_the_partial_reply_is_not_used(
    tmp_path: Path,
) -> None:
    body = events_of(message_json(text="x" * 400), pieces=40)
    harness = Harness(tmp_path, lambda request: stream_response(body))
    seen = {"n": 0}

    def stop() -> bool:
        seen["n"] += 1
        return seen["n"] > 5

    with pytest.raises(GatewayError) as caught:
        harness.gateway.complete(chat_request(), should_stop=stop)
    assert caught.value.kind == "cancelled"
    assert len(harness.requests) == 1  # no second call
    (row,) = harness.log_rows()
    assert row["status"] == "error" and row["error_type"] == "cancelled"


@pytest.mark.parametrize(
    ("error_type", "kind"),
    [("overloaded_error", "server"), ("rate_limit_error", "rate_limited"), ("api_error", "server")],
)
def test_P4_an_error_event_inside_an_open_stream_is_a_retryable_failure(
    tmp_path: Path, error_type: str, kind: str
) -> None:
    start = events_of(message_json()).split("event: content_block_start")[0]
    body = start + _event(
        "error", {"type": "error", "error": {"type": error_type, "message": "synthetic"}}
    )
    harness = Harness(tmp_path, lambda request: stream_response(body), anthropic_max_retries=1)
    with pytest.raises(GatewayError) as caught:
        harness.gateway.complete(chat_request())
    assert caught.value.kind == kind and caught.value.retryable is True
    assert len(harness.requests) == 2  # asked once more, as for any retryable failure
