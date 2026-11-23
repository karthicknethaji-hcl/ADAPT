"""The rehearsal of Path A, the live walkthrough (M9; spec 00 section 9). NOT PART OF THE GATE.

    .venv\\Scripts\\python.exe scripts\\eval\\rehearse_path_a.py --data C:\\temp\\bs-rh --offline
    .venv\\Scripts\\python.exe scripts\\eval\\rehearse_path_a.py --data C:\\temp\\bs-rh --live

It runs the walkthrough in the order of spec 00 section 9 against the real app, in this process, on
a folder you name (never the app's data folder: it refuses data/, DATA_DIR and the folder the app's
.env names, and says so):
  1. create an initiative, generate the capability map, confirm the baseline;
  2. add synthetic documents and run the as-is analysis, then the roles, rules and RACI extraction;
  3. choose a target, add a synthetic target document, send two rules to requirements, run the
     fit-gap;
  4. Refine with AI on the map: a proposal, then Discard.
Every input is the committed synthetic equipment-loan set (`tests/fixtures`). Nothing is BASF.

`--offline` switches live AI OFF for the run: every model step must then refuse or fail in plain
words, name what was kept, and offer Retry (AIS-13). That is the failure drill. `--live` makes real
calls through the gateway with the settings of `.env` (the key is never printed). It stops making
calls after `--max-failures` runs in a row that did not complete (default 3) and says so; the steps
that do not need a model still run.

It prints, for each step: what was asked, the status, the time, the counts the verifiers made
(proposed, verified, rejected), and the number of calls. It prints no document text and no key.
Exit code: 0 every step ended as expected for the mode, 1 a step did not, 2 refused or cannot run.
"""

from __future__ import annotations

import argparse
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO_ROOT / "backend"), str(REPO_ROOT / "scripts" / "dev"), str(REPO_ROOT)]

from seed_synthetic_initiatives import (  # noqa: E402
    SeedRefused,
    check_target,
    protected_folders,
)
from tests.backend.helpers import loopback_client  # noqa: E402

from app import config  # noqa: E402
from app.config import ConfigError, configured_data_dir, load_settings  # noqa: E402
from app.main import create_app  # noqa: E402

FIXTURES = REPO_ROOT / "tests" / "fixtures"
ORIGIN = {"Origin": "http://localhost:5173"}
TERMINAL = {"completed", "partial", "failed", "cancelled"}
ABOUT = "A synthetic equipment loan procedure, made up for a rehearsal."
RUN_TIMEOUT_SECONDS = 1500


@dataclass
class StepResult:
    name: str
    status: str
    seconds: float
    detail: str = ""
    counts: dict[str, Any] = field(default_factory=dict)
    ok: bool = True


class Rehearsal:
    def __init__(self, data_dir: Path, *, live: bool, max_failures: int) -> None:
        settings = load_settings(config.ENV_FILE)
        self.settings = settings.model_copy(
            update={
                "data_dir": data_dir,
                "llm_call_log": data_dir / "logs" / "llm_calls.jsonl",
                "live_ai_enabled": live and settings.live_ai_enabled,
                "live_ai_on_reference_data": live and settings.live_ai_on_reference_data,
            }
        )
        self.live = live and settings.live_ai_enabled
        self.client = loopback_client(create_app(self.settings, load_reference=False))
        self.results: list[StepResult] = []
        self.max_failures = max_failures
        self.failures_in_a_row = 0
        self.initiative_id = ""

    # --- plumbing -------------------------------------------------------------------------------

    def call(self, method: str, path: str, **kwargs: Any) -> Any:
        headers = {**ORIGIN, **kwargs.pop("headers", {})}
        return self.client.request(method, path, headers=headers, **kwargs)

    def url(self, tail: str) -> str:
        return f"/api/initiatives/{self.initiative_id}/{tail}"

    def wait_for_run(self, run_id: str) -> dict[str, Any]:
        started = time.monotonic()
        while time.monotonic() - started < RUN_TIMEOUT_SECONDS:
            run = self.call("GET", self.url(f"runs/{run_id}")).json()
            if run["status"] in TERMINAL:
                return dict(run)
            time.sleep(2)
        raise TimeoutError(f"run {run_id} did not end in {RUN_TIMEOUT_SECONDS} s")

    def latest_run_id(self) -> str | None:
        listing = self.call("GET", self.url("runs")).json()
        runs = listing.get("runs") or []
        return str(runs[-1]["run_id"]) if runs else None

    def step(self, name: str, action: Callable[[], tuple[str, str, dict[str, Any], bool]]) -> None:
        started = time.monotonic()
        try:
            status, detail, counts, ok = action()
        except Exception as error:  # noqa: BLE001 (a step that raises is reported, not hidden)
            status, detail, counts, ok = "ERROR", f"{type(error).__name__}: {error}", {}, False
        self.results.append(
            StepResult(name, status, round(time.monotonic() - started, 1), detail, counts, ok)
        )

    def model_step(
        self, name: str, start: Callable[[], Any], *, expect_offline_refusal: bool = True
    ) -> bool:
        """Start a model step and follow it to its end. Returns True when it completed live."""
        if self.live and self.failures_in_a_row >= self.max_failures:
            self.results.append(
                StepResult(
                    name,
                    "NOT RUN",
                    0.0,
                    f"{self.max_failures} runs in a row did not "
                    "complete: no more live calls were made",
                    ok=False,
                )
            )
            return False
        outcome: dict[str, bool] = {"completed": False}

        def action() -> tuple[str, str, dict[str, Any], bool]:
            before = self.latest_run_id()
            response = start()
            if response.status_code >= 400:
                text = response.text[:300]
                plain_refusal = any(
                    words in text for words in ("switched off", "Nothing was", "No run was")
                )
                refused_offline = (not self.live) and plain_refusal
                self.failures_in_a_row += 1 if self.live else 0
                return (
                    f"HTTP {response.status_code}",
                    text,
                    {},
                    refused_offline and expect_offline_refusal,
                )
            run_id = None
            body = response.json() if response.content else {}
            if isinstance(body, dict) and "run_id" in body:
                run_id = str(body["run_id"])
            run_id = run_id or (self.latest_run_id() if self.latest_run_id() != before else None)
            if run_id is None:
                return "STARTED", "no run record was made", {}, False
            run = self.wait_for_run(run_id)
            counts = dict(run.get("counts") or {})
            counts["attempts"] = run.get("attempts")
            counts["mode"] = run.get("mode")
            error = run.get("error")
            if run["status"] == "completed":
                self.failures_in_a_row = 0
                outcome["completed"] = True
                return "completed", "", counts, self.live
            self.failures_in_a_row += 1 if self.live else 0
            plain = f"{error.get('message')} Kept: {error.get('kept')}" if error else ""
            offline_ok = (not self.live) and run["status"] == "failed" and bool(error)
            return run["status"], plain[:300], counts, offline_ok

        self.step(name, action)
        return outcome["completed"]

    # --- the walkthrough ------------------------------------------------------------------------

    def run(self) -> None:
        self.step("create an initiative (generate mode)", self.create)
        if not self.initiative_id:
            return
        self.model_step(
            "Frame: generate the capability map",
            lambda: self.call(
                "POST",
                self.url("frame/generate"),
                json={
                    "mode": "generate",
                    "name": "Synthetic rehearsal initiative",
                    "industry": "Manufacturing",
                    "exercise_about": ABOUT,
                    "who_for": ["A synthetic loan desk"],
                    "kpis": [],
                    "extra_context": "",
                },
            ),
        )
        self.step("Frame: confirm the baseline", self.baseline)
        self.step("Discover: add two synthetic documents", self.add_sources)
        self.model_step(
            "Discover: the as-is analysis",
            lambda: self.call("POST", self.url("discover/analyse")),
        )
        self.model_step(
            "Discover: roles, rules and RACI extraction",
            lambda: self.call("POST", self.url("discover/extract")),
        )
        self.step("Design: choose a target and add a synthetic target document", self.target)
        self.step("Design: send two rules to requirements", self.send_rules)
        self.model_step(
            "Design: run the fit-gap",
            lambda: self.call("POST", self.url("design/fitgap/run"), json={}),
        )
        self.refine_tail()

    def refine_tail(self) -> None:
        """Refine with AI on the map. The baseline is frozen, so the next version comes first."""
        self.step("Frame: open the next version of the map", self.next_version)
        self.model_step(
            "Frame: Refine with AI (a proposal)",
            lambda: self.call(
                "POST",
                self.url("frame/refine"),
                json={"message": "Add one synthetic capability about returns.", "scope_ids": []},
            ),
        )
        self.step("Frame: Discard the proposal", self.discard)

    def next_version(self) -> tuple[str, str, dict[str, Any], bool]:
        response = self.call("POST", self.url("frame/versions"))
        if response.status_code < 400:
            return f"HTTP {response.status_code}", "", {}, True
        plain = response.text[:200]
        return f"HTTP {response.status_code}", plain, {}, not self.live

    def discard(self) -> tuple[str, str, dict[str, Any], bool]:
        state = self.call("GET", self.url("frame")).json()
        messages = (state.get("chat") or {}).get("messages") or []
        proposals = [p for m in messages for p in (m.get("proposals") or [])]
        if not proposals:
            return (
                "no proposal",
                "the model made none, so there was nothing to discard",
                {},
                not self.live,
            )
        response = self.call(
            "POST", self.url(f"frame/refine/proposals/{proposals[-1]['id']}/discard")
        )
        return (
            f"HTTP {response.status_code}",
            "",
            {"proposals": len(proposals)},
            response.status_code < 400,
        )

    def create(self) -> tuple[str, str, dict[str, Any], bool]:
        response = self.call(
            "POST",
            "/api/initiatives",
            json={
                "mode": "generate",
                "name": "Synthetic rehearsal initiative",
                "industry": "Manufacturing",
                "exercise_about": ABOUT,
                "who_for": ["A synthetic loan desk"],
                "kpis": [],
                "extra_context": "",
            },
        )
        if response.status_code != 201:
            return f"HTTP {response.status_code}", response.text[:200], {}, False
        self.initiative_id = str(response.json()["id"])
        return "created", self.initiative_id, {}, True

    def baseline(self) -> tuple[str, str, dict[str, Any], bool]:
        response = self.call("POST", self.url("frame/baseline"))
        ok = response.status_code == 200
        if not self.live and not ok:
            return (
                f"HTTP {response.status_code}",
                response.text[:200],
                {},
                True,
            )  # no map to confirm
        return f"HTTP {response.status_code}", "" if ok else response.text[:200], {}, ok

    def add_sources(self) -> tuple[str, str, dict[str, Any], bool]:
        names = [
            "synthetic_s1_equipment_loan_procedure.pdf",
            "synthetic_s2_equipment_loan_quick_guide.pdf",
        ]
        last = None
        for name in names:
            data = (FIXTURES / name).read_bytes()
            last = self.call(
                "POST",
                self.url("discover/sources"),
                params={"name": name},
                content=data,
                headers={"Content-Type": "application/octet-stream"},
            )
            if last.status_code >= 400:
                return f"HTTP {last.status_code}", last.text[:200], {}, False
        assert last is not None
        state = last.json()
        return "added", "", {"sources": len(state.get("sources") or [])}, True

    def target(self) -> tuple[str, str, dict[str, Any], bool]:
        response = self.call(
            "POST",
            self.url("design/target"),
            json={"vendor": "Synthetic Vendor", "product": "Synthetic Loan Tool"},
        )
        if response.status_code >= 400:
            return f"HTTP {response.status_code}", response.text[:200], {}, False
        name = "synthetic_s3_loan_tool_manual.pdf"
        added = self.call(
            "POST",
            self.url("design/documents"),
            params={"name": name},
            content=(FIXTURES / name).read_bytes(),
            headers={"Content-Type": "application/octet-stream"},
        )
        return (
            f"HTTP {added.status_code}",
            "" if added.status_code < 400 else added.text[:200],
            {},
            (added.status_code < 400),
        )

    def send_rules(self) -> tuple[str, str, dict[str, Any], bool]:
        roles = self.call("GET", self.url("discover/roles")).json()
        rules = roles.get("rules") or []
        if not rules:
            return "no rules", "nothing was extracted to send", {}, not self.live
        sent = 0
        for rule in rules[:2]:
            response = self.call("POST", self.url(f"discover/rules/{rule['id']}/requirement"))
            sent += 1 if response.status_code in (200, 201) else 0
        return "sent", "", {"rules_sent": sent}, sent > 0

    # --- the report -----------------------------------------------------------------------------

    def report(self) -> str:
        lines = [
            f"# Rehearsal of Path A ({'live' if self.live else 'offline'}), counts only",
            "",
            "| # | Step | Status | Seconds | Counts | Plain message |",
            "|---|---|---|---|---|---|",
        ]
        for number, result in enumerate(self.results, 1):
            counts = ", ".join(f"{k}: {v}" for k, v in result.counts.items()) or "none"
            mark = "" if result.ok else " **(not as expected)**"
            lines.append(
                f"| {number} | {result.name}{mark} | {result.status} | {result.seconds} | {counts} "
                f"| {result.detail.replace('|', '/') or '-'} |"
            )
        log = self.settings.llm_call_log
        calls = len(log.read_text(encoding="utf-8").splitlines()) if log.is_file() else 0
        lines += ["", f"Calls recorded in the rehearsal call log: {calls}."]
        return "\n".join(lines)


def main(argv: list[str] | None = None, *, env_file: Path | None = config.ENV_FILE) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("--data", required=True, type=Path, help="a separate folder to work in")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--live", action="store_true")
    group.add_argument("--offline", action="store_true")
    parser.add_argument("--max-failures", type=int, default=3)
    parser.add_argument(
        "--resume",
        default=None,
        help="an initiative already in the folder: run only the Refine tail on it",
    )
    parser.add_argument("--report", type=Path, default=None)
    arguments = parser.parse_args(argv)
    try:
        real = configured_data_dir(env_file, honour_override=False)
        target = check_target(arguments.data, [*protected_folders(), real])
    except (SeedRefused, ConfigError) as refusal:
        print(refusal, file=sys.stderr)
        return 2
    try:
        rehearsal = Rehearsal(target, live=arguments.live, max_failures=arguments.max_failures)
    except ConfigError as problem:
        print(f"Cannot run: {problem}", file=sys.stderr)
        return 2
    if arguments.live and not rehearsal.live:
        print("Live AI is switched off in the settings, so no call can be made.", file=sys.stderr)
        return 2
    if arguments.resume:
        rehearsal.initiative_id = arguments.resume
        rehearsal.refine_tail()
    else:
        rehearsal.run()
    report = rehearsal.report()
    print(report)
    if arguments.report:
        arguments.report.write_text(report + "\n", encoding="utf-8")
    return 0 if all(result.ok for result in rehearsal.results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
