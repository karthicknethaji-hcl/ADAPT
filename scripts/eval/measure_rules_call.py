"""Measures what one call of the rules stage costs in output tokens (M6b; the batch engine plan
of 22 Nov 2026). NOT PART OF THE GATE.

    .venv/Scripts/python.exe scripts/eval/measure_rules_call.py --initiative ini-xxxxxxxx

Why: the first live extraction was cut off at 32,000 output tokens on a batch of units, and the
record of that call showed about one output token per visible character, which could mean hidden
reasoning was using part of the budget. This sends the SAME slice of units to the rules prompt a
few times with different settings and prints, for each call, the output tokens, the characters of
the visible reply and the time, so the difference is a number and not a guess.

It reads the units from the initiative in the app's data folder (read only), renders the real
p08.extract_rules prompt, and sends it through the gateway (so the call log has the calls). The
units are the user's own, and nothing is printed of them: only counts, tokens and seconds.

Calls (3): the slice that failed with default settings; the same slice with effort "low"; the
smaller slice the engine now starts with, default settings.

Exit codes: 0 done; 2 live AI cannot run; 3 nothing to measure.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "backend"))

from ai.gateway import Gateway, GatewayError, GatewayRequest  # noqa: E402
from ai.prompt_loader import PromptLibrary, json_input  # noqa: E402
from app import config  # noqa: E402
from app.config import ConfigError, load_settings  # noqa: E402
from discover.ingest import DiscoverIngest  # noqa: E402
from discover.prompt_inputs import sources_table, usable_units  # noqa: E402
from discover.stage_rules import _payload  # noqa: E402
from discover.stores import KIND_EVIDENCE, DiscoverStore  # noqa: E402
from repository.json_store import JsonFileRepository  # noqa: E402

PROMPT_ID = "p08.extract_rules"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0] if __doc__ else "")
    parser.add_argument("--initiative", required=True)
    parser.add_argument("--start", type=int, default=60, help="first unit, counted from 0")
    parser.add_argument("--count", type=int, default=60, help="units in the first two calls")
    parser.add_argument("--small", type=int, default=24, help="units in the third call")
    args = parser.parse_args()
    try:
        settings = load_settings(config.ENV_FILE)
    except ConfigError as error:
        print(f"Live AI cannot run: {error}")
        return 2
    if not settings.live_ai_enabled:
        print("Live AI is not enabled (LIVE_AI_ENABLED). Nothing was sent.")
        return 2
    repository = JsonFileRepository(settings.data_dir)
    store = DiscoverStore(repository)
    sources = ingest_sources(repository, args.initiative)
    roles = {source.id: source.role for source in sources}
    units = usable_units(store.units(args.initiative, KIND_EVIDENCE), roles, as_is_only=True)
    names = [unit.label for unit in store.units(args.initiative, "role")]
    if len(units) <= args.start or not names:
        print("There is nothing to measure here (no units at that position, or no roles).")
        return 3
    library = PromptLibrary(settings.prompt_dir)
    prompt = library.load(PROMPT_ID)
    profile = library.profile()
    gateway = Gateway(settings)
    print(f"Units in the initiative: {len(units)}; roles: {len(names)}")
    runs: list[tuple[str, int, Any]] = [
        ("default effort, the slice that failed", args.count, None),
        ("effort low, the same slice", args.count, "low"),
        (f"default effort, {args.small} units (the engine's first size)", args.small, None),
    ]
    for label, count, effort in runs:
        part = units[args.start : args.start + count]
        rendered = library.render(
            prompt,
            {
                "sources_table": sources_table(sources, as_is_only=True),
                "units_json": _payload(part),
                "roles_json": json_input([{"name": name} for name in names]),
            },
            profile,
        )
        request = GatewayRequest(
            task_kind="extract",
            stage="measure",
            unit=label[:40],
            prompt_id=PROMPT_ID,
            prompt_version=prompt.version,
            user_text=rendered.text,
            max_tokens=32000,
            effort=effort,
            output_schema=rendered.schema,
        )
        try:
            result = gateway.complete(request)
        except GatewayError as error:
            print(f"- {label}: {error.kind}: {error.message[:160]}")
            continue
        try:
            reply = json.loads(result.text)
            rules, other = len(reply.get("rules", [])), len(reply.get("not_a_rule", []))
            made = f"{rules} rules, {other} not a rule"
        except ValueError:
            made = "the reply was not JSON"
        per_char = len(result.text) / result.output_tokens if result.output_tokens else 0
        print(
            f"- {label}: {len(part)} units; input {result.input_tokens} tokens; "
            f"output {result.output_tokens} tokens; visible reply {len(result.text)} characters "
            f"({per_char:.2f} characters per output token); {result.latency_ms / 1000:.0f} s; "
            f"stop {result.stop_reason}; {made}"
        )
    print()
    print(
        "How to read it: a low number of characters per output token means most of the output "
        "was not in the visible reply (hidden reasoning). Compare the first two lines: the same "
        "units, the second with lower effort."
    )
    return 0


def ingest_sources(repository: JsonFileRepository, initiative_id: str) -> list[Any]:
    return list(DiscoverIngest(repository).list_sources(initiative_id))


if __name__ == "__main__":
    raise SystemExit(main())
