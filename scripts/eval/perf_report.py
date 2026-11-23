"""Where the time of the AI runs goes: a report from the call log and the stored run records.

Metadata only. It reads token counts, times, stop reasons and prompt ids; it never reads or prints
document text, prompts or replies. Run it from the repo root with the project's Python:

    .venv/Scripts/python.exe scripts/eval/perf_report.py --data-dir data
    .venv/Scripts/python.exe scripts/eval/perf_report.py --data-dir <folder> --since 2026-11-23

Sections:
1. Per prompt and model: calls, errors by kind, tokens in and out, cache tokens, median latency.
2. Waste: output tokens of replies cut off at max_tokens, and the replies the run records list as
   thrown away for failing their own checks.
3. Per run: wall clock, the sum of call latencies from the run record, the share, and the calls.
4. Rate limits: the last `anthropic-ratelimit-*` snapshot per model in the call log, if any.

Latency comes from `latency_ms` in the call log (written since 23 Nov 2026) and, for older lines,
from `runs/<run>/response.json` (matched by call number to the prompt in `request.json`).
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

NOT_RECORDED = "Not recorded"


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if not path.exists():
        return rows
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            value = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            rows.append(value)
    return rows


def _tok(row: dict[str, Any], key: str) -> int:
    tokens = row.get("tokens")
    if isinstance(tokens, dict):
        value = tokens.get(key)
        return value if isinstance(value, int) else 0
    return 0


def _median(values: list[float]) -> str:
    return f"{statistics.median(values):.1f}" if values else "-"


def _parse_time(text: str) -> datetime | None:
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None


def _run_records(data_dir: Path) -> list[dict[str, Any]]:
    """Every run: its record, and its calls as (prompt id, model, latency seconds)."""
    runs: list[dict[str, Any]] = []
    for run_file in sorted(data_dir.glob("initiatives/*/runs/run-*/run.json")):
        try:
            record = json.loads(run_file.read_text(encoding="utf-8"))
        except OSError, json.JSONDecodeError:
            continue
        folder = run_file.parent
        calls: list[dict[str, Any]] = []
        try:
            requests = json.loads((folder / "request.json").read_text(encoding="utf-8"))
            responses = json.loads((folder / "response.json").read_text(encoding="utf-8"))
        except OSError, json.JSONDecodeError:
            requests, responses = [], []
        by_call = {r.get("call"): r for r in requests if isinstance(r, dict)}
        for response in responses if isinstance(responses, list) else []:
            if not isinstance(response, dict):
                continue
            request = by_call.get(response.get("call"), {})
            prompt = request.get("prompt") if isinstance(request.get("prompt"), dict) else {}
            latency = response.get("latency_ms")
            calls.append(
                {
                    "prompt": prompt.get("id", NOT_RECORDED),
                    "version": prompt.get("version"),
                    "model": str(response.get("model", NOT_RECORDED)),
                    "latency_s": latency / 1000 if isinstance(latency, int) else None,
                    "attempts": response.get("attempts", 1),
                }
            )
        failed: list[Any] = []
        try:
            result = json.loads((folder / "result.json").read_text(encoding="utf-8"))
            found = result.get("failed_asks") if isinstance(result, dict) else None
            failed = found if isinstance(found, list) else []
        except OSError, json.JSONDecodeError:
            pass
        runs.append(
            {
                "failed_asks": failed,
                "initiative": folder.parts[-3],
                "run": folder.name,
                "pipeline": record.get("pipeline"),
                "status": record.get("status"),
                "started": record.get("started_at") or "",
                "ended": record.get("ended_at") or "",
                "calls": calls,
            }
        )
    return runs


def build_report(data_dir: Path, log_path: Path, since: str | None) -> str:
    rows = _read_jsonl(log_path)
    if since:
        rows = [r for r in rows if str(r.get("timestamp", "")) >= since]
    out: list[str] = ["# Performance report", "", f"Call log: {len(rows)} lines."]

    # 1. per prompt and model
    groups: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        groups[(str(row.get("prompt_id")), str(row.get("model")))].append(row)
    out += ["", "## Per prompt and model", ""]
    out.append(
        "| prompt | model | calls | errors | in tokens | out tokens | cache read | cache write | "
        "median latency s |"
    )
    out.append("|---|---|---:|---|---:|---:|---:|---:|---:|")
    for (prompt, model), items in sorted(groups.items()):
        errors = Counter(str(r.get("error_type")) for r in items if r.get("status") != "ok")
        latencies = [r["latency_ms"] / 1000 for r in items if isinstance(r.get("latency_ms"), int)]
        out.append(
            f"| {prompt} | {model} | {len(items)} | "
            f"{dict(errors) if errors else '-'} | "
            f"{sum(_tok(r, 'input_tokens') for r in items)} | "
            f"{sum(_tok(r, 'output_tokens') for r in items)} | "
            f"{sum(_tok(r, 'cache_read_input_tokens') for r in items)} | "
            f"{sum(_tok(r, 'cache_creation_input_tokens') for r in items)} | "
            f"{_median(latencies)} |"
        )

    # 2. waste
    truncated = [r for r in rows if r.get("error_type") == "truncated"]
    failed_asks = sum(len(run["failed_asks"]) for run in _run_records(data_dir))
    out += ["", "## Waste", ""]
    out.append(
        f"- Replies cut off at max_tokens: {len(truncated)}, "
        f"{sum(_tok(r, 'output_tokens') for r in truncated)} output tokens thrown away."
    )
    out.append(
        f"- Replies thrown away for failing their own checks, as the run records list them: "
        f"{failed_asks}. (The call log cannot tell a re-ask from a normal batch, because batches "
        "of one stage share a unit label, so it is not used for this.)"
    )
    connection = sum(1 for r in rows if r.get("error_type") == "connection")
    out.append(f"- Connection failures: {connection}.")
    out.append(
        f"- Rate limited (429): {sum(1 for r in rows if r.get('error_type') == 'rate_limited')}."
    )

    # 3. per run
    out += ["", "## Per run (from the run records)", ""]
    out.append(
        "| initiative | run | pipeline | status | wall min | sum latency min | share | calls |"
    )
    out.append("|---|---|---|---|---:|---:|---:|---:|")
    for run in _run_records(data_dir):
        if since and run["started"] < since:
            continue
        start, end = _parse_time(run["started"]), _parse_time(run["ended"])
        wall = (end - start).total_seconds() / 60 if start and end else None
        total = sum(c["latency_s"] or 0 for c in run["calls"]) / 60
        share = f"{total / wall:.0%}" if wall else "-"
        out.append(
            f"| {run['initiative']} | {run['run']} | {run['pipeline']} | {run['status']} | "
            f"{f'{wall:.1f}' if wall is not None else '-'} | {total:.1f} | {share} | "
            f"{len(run['calls'])} |"
        )
        per_prompt: dict[str, list[float]] = defaultdict(list)
        for call in run["calls"]:
            if call["latency_s"] is not None:
                per_prompt[f"{call['prompt']} v{call['version']}"].append(call["latency_s"])
        for name, values in sorted(per_prompt.items()):
            out.append(
                f"|  |  | {name} |  | | {sum(values) / 60:.1f} | | {len(values)} "
                f"(median {statistics.median(values):.0f} s) |"
            )

    # 4. rate limits
    out += ["", "## Last rate-limit snapshot per model", ""]
    last: dict[str, dict[str, Any]] = {}
    for row in rows:
        if isinstance(row.get("rate_limit"), dict):
            last[str(row.get("model"))] = row
    if not last:
        out.append("None recorded yet (the log writes them from 23 Nov 2026 on).")
    for model, row in sorted(last.items()):
        out.append(f"- {model} at {row.get('timestamp')}: {json.dumps(row['rate_limit'])}")
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument(
        "--log", type=Path, default=None, help="default: <data-dir>/logs/llm_calls.jsonl"
    )
    parser.add_argument("--since", default=None, help="ISO date or time; earlier lines are skipped")
    parser.add_argument("--out", type=Path, default=None, help="write the report here too")
    args = parser.parse_args(argv)
    log_path = args.log or args.data_dir / "logs" / "llm_calls.jsonl"
    report = build_report(args.data_dir, log_path, args.since)
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    print(report)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(report, encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
