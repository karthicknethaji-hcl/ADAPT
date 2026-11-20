"""API smoke test: the one place the live API is called on purpose (spec 02, build step 1).

Run it with scripts/smoke-api.ps1. It is not part of pytest or check.ps1.
The input is one fixed synthetic sentence. No BASF or client content is involved.
The output never includes the key or a proxy password. The reply text is printed to the terminal
only; it is not logged.

Step 1 looks up the configured model strings (no tokens used). Step 2 makes one short chat call.
The smoke test passes if step 2 passes. A failed lookup is reported but does not fail it by itself.
The network lines (proxy, certificate trust, verification) are read back from the HTTP client the
gateway built, and are printed only when they could be confirmed.
"""

import io
import sys
from collections.abc import Callable
from typing import Final

from ai.call_log import NOT_RECORDED, canonical_json
from ai.gateway import (
    ANTHROPIC_API_BASE_URL,
    ErrorKind,
    Gateway,
    GatewayError,
    GatewayRequest,
    LogStatus,
)
from app import config
from app.config import ConfigError, describe_key_source, load_settings

# Defined here on purpose: not a product prompt, so it is not in prompts/ (CLAUDE.md rule 5a).
SMOKE_PROMPT_ID: Final = "smoke.ping"
SMOKE_PROMPT_VERSION: Final = 0
SMOKE_TEXT: Final = "Reply with the single word: ready."

HINTS: Final[dict[ErrorKind, str]] = {
    "config": "Fix the setting named above in the environment file.",
    "disabled": "Set LIVE_AI_ENABLED=true in the environment file to allow live calls.",
    "log_unwritable": "Nothing was sent. Make data/logs (or LLM_CALL_LOG) exist and be writable.",
    "authentication": "The key was rejected. Check the key in the environment file.",
    "permission": "This key's organisation may not be allowed this request.",
    "model_unavailable": (
        "Check the ANTHROPIC_MODEL_* strings, and that this key's organisation can use the model."
    ),
    "connection": (
        "No response. Typical causes are a proxy or TLS inspection on this network. "
        "The detail above names the underlying error. If this network needs a proxy or a "
        "CA bundle, set ANTHROPIC_PROXY or ANTHROPIC_CA_BUNDLE in the environment file: "
        "the gateway ignores proxy and certificate variables in the shell."
    ),
    "timeout": "No reply in time. Retry, or raise ANTHROPIC_TIMEOUT_SECONDS_CHAT.",
}

LOG_WORDS: Final[dict[LogStatus, str]] = {
    "written": "line written",
    "failed": "the line could NOT be written",
    "not_attempted": "no line: nothing was sent",
}


def _report(step: str, error: GatewayError, write: Callable[[str], None]) -> None:
    status = str(error.status_code) if error.status_code is not None else "none (no response)"
    write(f"  FAILED at {step}: {error.kind}")
    write(f"  HTTP status: {status}")
    write(f"  A retry makes sense: {'yes' if error.retryable else 'no'}")
    write(f"  Request id: {error.request_id or NOT_RECORDED}")
    write(f"  Detail: {error.message}")
    hint = HINTS.get(error.kind)
    if hint is not None:
        write(f"  Hint: {hint}")


def _shown(value: int | None) -> str:
    return NOT_RECORDED if value is None else str(value)


def _write_network_lines(gateway: Gateway, write: Callable[[str], None]) -> None:
    """Print what the HTTP client really uses, and only what could be confirmed."""
    try:
        network = gateway.describe_network()
    except GatewayError:
        return  # the steps below report the same configuration problem
    for label, value in (
        ("Proxy in use", network.proxy),
        ("Certificate trust", network.trust),
        ("Certificate verification", network.verification),
    ):
        if value is not None:
            write(f"  {label}: {value}")


def run(gateway: Gateway, write: Callable[[str], None] = print) -> bool:
    """Run both steps and report. Returns True if the chat call passed."""
    write("Blueprint Studio: API smoke test")
    write(f"Endpoint: {ANTHROPIC_API_BASE_URL} (fixed in the gateway; redirects are not followed)")
    _write_network_lines(gateway, write)
    write("")
    write("Step 1 of 2: model lookup (no tokens used)")
    try:
        for info in gateway.describe_models():
            write(f"  {info.id}: {info.display_name}")
            write(
                f"    max_input_tokens={_shown(info.max_input_tokens)}"
                f" max_tokens={_shown(info.max_tokens)}"
            )
            capabilities = (
                NOT_RECORDED if info.capabilities is None else canonical_json(info.capabilities)
            )
            write(f"    capabilities as returned: {capabilities}")
    except GatewayError as error:
        _report("model lookup", error, write)
        write("  This does not fail the smoke test by itself. Step 2 decides.")
    write("")
    write(f"Step 2 of 2: one chat call ({SMOKE_PROMPT_ID} v{SMOKE_PROMPT_VERSION}, synthetic text)")
    passed = False
    log_status: LogStatus
    try:
        result = gateway.complete(
            GatewayRequest(
                task_kind="chat",
                stage="smoke",
                prompt_id=SMOKE_PROMPT_ID,
                prompt_version=SMOKE_PROMPT_VERSION,
                user_text=SMOKE_TEXT,
                max_tokens=256,
                effort="low",
            )
        )
    except GatewayError as error:
        _report("chat call", error, write)
        log_status = error.log_status
    else:
        passed = True
        log_status = result.log_status
        write(f"  model served: {result.model_served}")
        write(f"  stop_reason: {result.stop_reason}")
        write(f"  tokens in/out: {result.input_tokens}/{result.output_tokens}")
        write(f"  request id: {result.request_id}")
        write(f"  latency: {result.latency_ms} ms")
        write(f"  reply: {result.text!r}")
    write(f"  call log: {gateway.call_log.path} ({LOG_WORDS[log_status]})")
    write("")
    write("RESULT: PASS" if passed else "RESULT: FAIL")
    return passed


def main() -> int:
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        settings = load_settings(config.ENV_FILE)
    except ConfigError as error:
        print(f"Configuration problem. {error}")
        return 1
    print(
        f"API key source: {describe_key_source(settings, config.ENV_FILE)} (the key is never shown)"
    )
    print()
    return 0 if run(Gateway(settings)) else 1


if __name__ == "__main__":
    raise SystemExit(main())
