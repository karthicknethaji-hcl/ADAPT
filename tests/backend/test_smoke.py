"""Smoke-script logic tests against a fake transport. The live call itself is never made here.

Story: A1 (AIS-01, AIS-04, AIS-20). The smoke script is run for real only by scripts/smoke-api.ps1.
"""

import json
from pathlib import Path

import httpx2

from ai.smoke import SMOKE_PROMPT_ID, SMOKE_PROMPT_VERSION, run
from tests.backend.helpers import SENTINEL_KEY
from tests.backend.test_gateway import (
    MODEL,
    Handler,
    Harness,
    error_response,
    model_response,
    ok_response,
    raises,
)


def route(models: Handler, messages: Handler) -> Handler:
    def handler(request: httpx2.Request) -> httpx2.Response:
        return (models if request.url.path.startswith("/v1/models") else messages)(request)

    return handler


def run_smoke(harness: Harness) -> tuple[bool, str]:
    lines: list[str] = []
    passed = run(harness.gateway, lines.append)
    return passed, "\n".join(lines)


def test_A1_smoke_passes_on_a_clean_reply_and_prints_no_key(tmp_path: Path) -> None:
    harness = Harness(tmp_path, route(model_response, lambda request: ok_response()))
    passed, output = run_smoke(harness)
    assert passed
    assert "RESULT: PASS" in output
    for expected in (
        MODEL,
        "end_turn",
        "req_test_1",
        "12/3",
        "image_input",
        "https://api.anthropic.com",
    ):
        assert expected in output
    assert SENTINEL_KEY not in output
    (row,) = [json.loads(line) for line in harness.log_text().splitlines()]
    assert (row["prompt_id"], row["prompt_version"]) == (SMOKE_PROMPT_ID, SMOKE_PROMPT_VERSION)
    assert (row["prompt_id"], row["prompt_version"]) == ("smoke.ping", 0)


def test_A1_smoke_fails_naming_the_kind_and_status_when_the_key_is_rejected(
    tmp_path: Path,
) -> None:
    harness = Harness(tmp_path, lambda request: error_response(401, f"bad key {SENTINEL_KEY}"))
    passed, output = run_smoke(harness)
    assert not passed
    assert "RESULT: FAIL" in output
    assert "authentication" in output
    assert "HTTP status: 401" in output
    assert "A retry makes sense: no" in output
    assert SENTINEL_KEY not in output


def test_A1_a_failed_model_lookup_does_not_fail_the_smoke_when_the_chat_call_passes(
    tmp_path: Path,
) -> None:
    harness = Harness(
        tmp_path, route(lambda request: error_response(404), lambda request: ok_response())
    )
    passed, output = run_smoke(harness)
    assert passed
    assert "FAILED at model lookup: model_unavailable" in output
    assert "RESULT: PASS" in output


def test_A1_smoke_shows_the_underlying_network_error_and_keeps_tls_verification_on(
    tmp_path: Path,
) -> None:
    cause = httpx2.ConnectError("[SSL: CERTIFICATE_VERIFY_FAILED] synthetic")
    harness = Harness(tmp_path, raises(cause))
    passed, output = run_smoke(harness)
    assert not passed
    assert "FAILED at chat call: connection" in output
    assert "CERTIFICATE_VERIFY_FAILED" in output
    assert "TLS verification stays on" in output
