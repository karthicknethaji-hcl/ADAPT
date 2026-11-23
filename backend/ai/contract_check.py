"""API contract check for the performance work (23 Nov 2026). Live calls, synthetic text only.

Run it with scripts/contract-check.ps1. Like the smoke test it is not part of pytest or check.ps1.
It goes through the gateway, so the only module that imports the SDK is still the gateway. No BASF
or client content is involved, the key is never shown, and reply text is not printed.

What it answers (each is reported as measured, and nothing is assumed):
  1  Do the `anthropic-ratelimit-*` headers reach the call log through the raw-response path?
  2  How long does the first call with a new output schema take compared with later calls that use
     the same schema (the schema is compiled on first use), and with a second, different schema?
  3  Does the extract model (Haiku) accept the `effort` setting, and does it change the time?
  4  How many output tokens a second does the extract model write, end to end?
Cache and streaming checks are added when the gateway has those features (Phases 2 and 4).
"""

import io
import statistics
import sys
from collections.abc import Callable
from typing import Final

from pydantic import JsonValue

from ai.gateway import Effort, Gateway, GatewayError, GatewayRequest, GatewayResult
from app import config
from app.config import ConfigError, load_settings

PROMPT_ID: Final = "contract.synthetic_list"
TEXT: Final = (
    "Invent ten made-up fruit names. For each give a one-sentence description of an imaginary "
    "taste. Use the schema."
)
SCHEMA_A: Final[dict[str, JsonValue]] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["items"],
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["name", "taste"],
                "properties": {"name": {"type": "string"}, "taste": {"type": "string"}},
            },
        }
    },
}
# Same task, different structure: a new schema the API has not seen.
SCHEMA_B: Final[dict[str, JsonValue]] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["fruits", "count"],
    "properties": {
        "count": {"type": "integer"},
        "fruits": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["label", "flavour", "sweet"],
                "properties": {
                    "label": {"type": "string"},
                    "flavour": {"type": "string"},
                    "sweet": {"type": "boolean"},
                },
            },
        },
    },
}


def _call(
    gateway: Gateway,
    schema: dict[str, JsonValue],
    effort: Effort | None,
) -> GatewayResult | GatewayError:
    try:
        return gateway.complete(
            GatewayRequest(
                task_kind="extract",
                stage="contract",
                prompt_id=PROMPT_ID,
                prompt_version=0,
                user_text=TEXT,
                max_tokens=1500,
                effort=effort,
                output_schema=schema,
            )
        )
    except GatewayError as error:
        return error


def _line(label: str, outcome: GatewayResult | GatewayError) -> str:
    if isinstance(outcome, GatewayError):
        return f"  {label}: FAILED {outcome.kind}: {outcome.message}"
    speed = outcome.output_tokens / (outcome.latency_ms / 1000) if outcome.latency_ms else 0.0
    return (
        f"  {label}: {outcome.latency_ms} ms, {outcome.input_tokens} in, "
        f"{outcome.output_tokens} out, {speed:.0f} tok/s, stop={outcome.stop_reason}"
    )


def run(gateway: Gateway, write: Callable[[str], None] = print) -> bool:
    write("Contract check: synthetic text, extract model, structured output")
    write("")
    write("Step 1 and 2: the same schema three times, then a different schema")
    first = [_call(gateway, SCHEMA_A, None) for _ in range(3)]
    other = _call(gateway, SCHEMA_B, None)
    for number, outcome in enumerate(first, start=1):
        write(_line(f"schema A, call {number}", outcome))
    write(_line("schema B, call 1 (new schema)", other))
    good = [o for o in first if isinstance(o, GatewayResult)]
    headers = [o.rate_limit for o in good if o.rate_limit]
    write("")
    if headers:
        write("  rate-limit headers read through the raw-response path (last call):")
        for name, value in sorted(headers[-1].items()):
            write(f"    {name} = {value}")
    else:
        write("  NO rate-limit headers came back on a successful call.")
    cache = [(o.cache_creation_input_tokens, o.cache_read_input_tokens) for o in good]
    write(f"  usage cache fields (creation, read) per call: {cache}")
    if len(good) == 3 and isinstance(other, GatewayResult):
        warm = statistics.median([o.latency_ms for o in good[1:]])
        write(
            f"  first schema-A call {good[0].latency_ms} ms; later median {warm:.0f} ms; "
            f"new schema B {other.latency_ms} ms"
        )
    write("")
    write("Step 3: the effort setting on the extract model")
    effort_results = {e: _call(gateway, SCHEMA_A, e) for e in ("low", "high")}
    for name, outcome in effort_results.items():
        write(_line(f"effort={name}", outcome))
    write("")
    write("Step 4: speed (output tokens a second, end to end, schema A without effort)")
    speeds = [
        o.output_tokens / (o.latency_ms / 1000) for o in good if o.latency_ms and o.output_tokens
    ]
    if speeds:
        write(f"  median {statistics.median(speeds):.0f} tok/s over {len(speeds)} calls")
    ok = bool(headers) and all(isinstance(o, GatewayResult) for o in [*first, other])
    write("")
    write("RESULT: PASS (headers read, schema calls worked)" if ok else "RESULT: FAIL")
    return ok


def main() -> int:
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        settings = load_settings(config.ENV_FILE)
    except ConfigError as error:
        print(f"Configuration problem. {error}")
        return 1
    return 0 if run(Gateway(settings)) else 1


if __name__ == "__main__":
    raise SystemExit(main())
