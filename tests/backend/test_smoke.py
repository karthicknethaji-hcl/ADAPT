"""Smoke-script logic tests against a fake transport. The live call itself is never made here.

Story: A1 (AIS-01, AIS-04, AIS-20). The smoke script is run for real only by scripts/smoke-api.ps1.
"""

import json
from pathlib import Path

import httpx2
import pytest

from ai import smoke
from ai.gateway import Gateway, NetworkSummary
from ai.smoke import SMOKE_PROMPT_ID, SMOKE_PROMPT_VERSION, run
from app.config import Settings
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


def with_fake_api(monkeypatch: pytest.MonkeyPatch, handler: Handler) -> list[httpx2.Request]:
    """Make smoke.main() build its gateway on a fake transport: it can never reach the network."""
    seen: list[httpx2.Request] = []

    def recording(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        return handler(request)

    def factory(settings: Settings) -> Gateway:
        return Gateway(settings, transport=httpx2.MockTransport(recording))

    monkeypatch.setattr(smoke, "Gateway", factory)
    return seen


def configure_live_settings(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    values = {
        "ANTHROPIC_API_KEY": SENTINEL_KEY,
        "ANTHROPIC_MODEL_GENERATE": MODEL,
        "ANTHROPIC_MODEL_EXTRACT": MODEL,
        "ANTHROPIC_MODEL_CHAT": MODEL,
        "ANTHROPIC_MAX_RETRIES": "0",
        "LIVE_AI_ENABLED": "true",
        "LLM_CALL_LOG": str(tmp_path / "calls.jsonl"),  # never the real data/logs
    }
    for name, value in values.items():
        monkeypatch.setenv(name, value)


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


def test_A1_smoke_main_reports_a_configuration_problem_and_exits_1(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    seen = with_fake_api(monkeypatch, lambda request: ok_response())
    monkeypatch.setenv("APP_HOST", "0.0.0.0")
    assert smoke.main() == 1
    output = capsys.readouterr().out
    assert "Configuration problem" in output
    assert "no authentication" in output
    assert seen == []


def test_A1_smoke_main_with_live_ai_off_fails_before_any_request(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    seen = with_fake_api(monkeypatch, lambda request: ok_response())
    monkeypatch.setenv("LLM_CALL_LOG", str(tmp_path / "calls.jsonl"))
    assert smoke.main() == 1
    output = capsys.readouterr().out
    assert "RESULT: FAIL" in output
    assert "LIVE_AI_ENABLED" in output
    assert "API key source: not set" in output
    assert "no line: nothing was sent" in output
    assert seen == []


def test_A1_smoke_main_passes_and_says_nothing_about_the_network_it_cannot_confirm(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    configure_live_settings(monkeypatch, tmp_path)
    monkeypatch.setenv("HTTPS_PROXY", "http://user:proxy-password-123@proxy.invalid:3128")
    with_fake_api(monkeypatch, route(model_response, lambda request: ok_response()))
    assert smoke.main() == 0
    output = capsys.readouterr().out
    assert "RESULT: PASS" in output
    assert "API key source: the process environment" in output
    assert "(line written)" in output
    # A fake transport has no connection pool to read back, so no network line is printed, and the
    # shell's HTTPS_PROXY, which the gateway ignores, is not mentioned either.
    assert "Proxy in use" not in output
    assert "HTTPS_PROXY" not in output
    assert "proxy-password-123" not in output
    assert SENTINEL_KEY not in output


def test_A1_smoke_prints_the_network_lines_the_gateway_confirmed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = Harness(tmp_path, route(model_response, lambda request: ok_response()))
    confirmed = NetworkSummary(
        proxy="proxy.invalid:3128",
        trust="CA bundle file corp.pem",
        verification="certificates required and hostname checked",
    )
    monkeypatch.setattr(harness.gateway, "describe_network", lambda: confirmed)
    _, output = run_smoke(harness)
    assert "Proxy in use: proxy.invalid:3128" in output
    assert "Certificate trust: CA bundle file corp.pem" in output
    assert "Certificate verification: certificates required and hostname checked" in output


def test_A1_smoke_does_not_claim_tls_verification_unless_the_gateway_confirmed_it(
    tmp_path: Path,
) -> None:
    harness = Harness(tmp_path, route(model_response, lambda request: ok_response()))
    _, output = run_smoke(harness)
    assert "TLS verification" not in output
    assert "certificate checks" not in output
    assert "Certificate verification" not in output


def test_A1_smoke_shows_the_underlying_network_error_and_points_at_the_explicit_settings(
    tmp_path: Path,
) -> None:
    cause = httpx2.ConnectError("[SSL: CERTIFICATE_VERIFY_FAILED] synthetic")
    harness = Harness(tmp_path, raises(cause))
    passed, output = run_smoke(harness)
    assert not passed
    assert "FAILED at chat call: connection" in output
    assert "CERTIFICATE_VERIFY_FAILED" in output
    assert "ANTHROPIC_PROXY" in output
    assert "ANTHROPIC_CA_BUNDLE" in output
