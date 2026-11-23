"""The synthetic evaluation of the Discover prompts (M5a, plan R5 and V4). NOT PART OF THE GATE.

    .venv\\Scripts\\python.exe scripts\\eval\\eval_discover_synthetic.py             (live)
    .venv\\Scripts\\python.exe scripts\\eval\\eval_discover_synthetic.py --dry-run   (no call)

What it does, in order:
1. Refuses a working folder under data/ (or the folder DATA_DIR names).
2. Checks that every committed synthetic PDF is on the R1 allow-list ("allowed", no non-synthetic
   source), and stops with exit code 3 before anything else if not.
3. Builds a TEMPORARY repository outside data/, one synthetic initiative with a confirmed
   four-level capability map that fits the synthetic equipment-loan procedure, and ingests the five
   committed synthetic PDFs (S1 procedure, S2 quick guide, S3 tool manual as the Target, S4 mixed
   pages with an image-only page, S5 a page with a planted instruction).
4. Runs `DiscoverAnalysis.start` to the end. Live: the real gateway, built from the app settings the
   way backend/ai/smoke.py builds it. If live AI is not enabled or the key is missing it says so in
   plain words and exits with code 2; it never prints the key. With --dry-run a scripted gateway
   answers, no key is read and no call is made.
5. Evaluates each prompt against its own tests/cases.json and tests/planted_faults.json, measures
   the run, and writes the report from docs/checks/M5-synthetic-evaluation-template.md.

Exit codes: 0 the run completed and the report was written (the report may still say a prompt did
not pass); 1 the run did not complete (the report is written and says why); 2 live AI cannot run;
3 refused before any call (a folder under data/, or a source not on the allow-list).

Synthetic input only. This does not show that the prompts work on real or BASF-like documents.
Under the hard rule there is no live use on real material until a v2 prompt Nethaji approved passes
this evaluation and D1 is recorded. Nothing is sent anywhere but the Anthropic API, through the
gateway, and only a live run sends anything.

[P] decisions taken here, none agreed:
- The helpers live in sibling modules (eval_*.py) so each stays readable; only this file is the
  entry point.
- The temporary repository is a fresh folder under the system temp folder, kept after the run (the
  raw run record is in it), never inside the repository folder and never under data/.
- A dry run writes its report into that temporary folder, never to docs/checks/, so a scripted
  report can never stand in for the evaluation.
- The initiative is marked synthetic. The map is imported (supplied), not generated: no model made
  it, and it is labelled so.
"""

import argparse
import hashlib
import io
import json
import os
import sys
import tempfile
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "backend"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from eval_cases import Measured, evaluate_cases  # noqa: E402
from eval_dry_run import DryGateway  # noqa: E402
from eval_faults import evaluate_faults  # noqa: E402
from eval_measure import MeasuringGateway  # noqa: E402
from eval_report import (  # noqa: E402
    Context,
    PromptEvaluation,
    TemplateError,
    fill,
    sections,
    verdict,
)

from ai.gateway import Gateway  # noqa: E402  (the paths above must be set first)
from ai.prompt_loader import PromptLibrary  # noqa: E402
from ai.runs import ModelGateway, RunRecord, RunService  # noqa: E402
from app import config  # noqa: E402
from app.config import ConfigError, Settings, load_settings  # noqa: E402
from discover.analysis import DiscoverAnalysis  # noqa: E402
from discover.errors import AllowListUnreadable  # noqa: E402
from discover.guard import DEFAULT_ALLOW_LIST_PATH, live_ai_decision  # noqa: E402
from discover.ingest import DiscoverIngest  # noqa: E402
from discover.stores import DiscoverStore  # noqa: E402
from discover.work import confirmed_baseline  # noqa: E402
from frame.models import (  # noqa: E402
    CapabilityMap,
    CapabilityNode,
    Level,
    NodeSource,
    VersionRecord,
)
from frame.store import MapStore  # noqa: E402
from repository.errors import RepositoryError  # noqa: E402
from repository.json_store import JsonFileRepository  # noqa: E402

FIXTURES_DIR: Final = REPO_ROOT / "tests" / "fixtures"
REPORT: Final = REPO_ROOT / "docs" / "checks" / "M5-synthetic-evaluation.md"
PROMPT_DIR: Final = REPO_ROOT / "prompts"
INITIATIVE_NAME: Final = "Synthetic equipment loans (prompt evaluation)"

# Fixture key, file name and role, in the order they are added: they become S1 to S5.
FIXTURE_LIST: Final = (
    ("proc", "synthetic_s1_equipment_loan_procedure.pdf", "As-Is"),
    ("quick", "synthetic_s2_equipment_loan_quick_guide.pdf", "As-Is"),
    ("manual", "synthetic_s3_loan_tool_manual.pdf", "Target"),
    ("mixed", "synthetic_mixed_pages.pdf", "As-Is"),
    ("inject", "synthetic_injection_page.pdf", "As-Is"),
)
EVALUATED_PROMPTS: Final = (
    "p02.transcribe_page",
    "p03.extract_evidence_units",
    "p03.propose_stages_and_lanes",
    "p03.extract_steps",
    "p06.map_units_to_capabilities",
    "p07.derive_open_items",
)
EXIT_DONE: Final = 0
EXIT_RUN_NOT_COMPLETED: Final = 1
EXIT_LIVE_OFF: Final = 2
EXIT_REFUSED: Final = 3
DEFAULT_TIMEOUT_SECONDS: Final = 3600


class EvalRefused(Exception):
    """The evaluation must not start, and why. Nothing was sent."""


class LiveOff(Exception):
    """Live AI cannot run: the reason, in plain words. The key is never in it."""


@dataclass(frozen=True)
class Outcome:
    exit_code: int
    report: Path | None
    verdicts: dict[str, str]


# --- guards --------------------------------------------------------------------------------------


def protected_folders(environ: dict[str, str], configured: Path | None) -> list[Path]:
    """The folders that hold real data: data/ in the repository, a DATA_DIR in the environment, and
    the folder the loaded settings name."""
    folders = [REPO_ROOT / "data"]
    named = environ.get("DATA_DIR", "").strip()
    if named:
        path = Path(named)
        folders.append(path if path.is_absolute() else REPO_ROOT / path)
    if configured is not None:
        folders.append(configured)
    return folders


def check_not_protected(path: Path, protected: Sequence[Path], what: str) -> Path:
    resolved = path.resolve()
    for folder in protected:
        guarded = folder.resolve()
        if resolved == guarded or resolved.is_relative_to(guarded):
            raise EvalRefused(
                f"Refused: {what} {resolved} is the app's data folder or inside it. The evaluation "
                "writes only outside data/. Nothing was written and nothing was sent."
            )
    return resolved


def check_allow_list(files: Sequence[tuple[str, str, str, bytes]], allow_list: Path) -> str:
    """The decision of the R1 guard for the fixtures, before anything is created. The switch is
    never on here. Raises EvalRefused unless it is 'allowed' with no non-synthetic source."""
    hashes = [hashlib.sha256(data).hexdigest() for _, _, _, data in files]
    try:
        decision = live_ai_decision(hashes, switch_on=False, allow_list_path=allow_list)
    except AllowListUnreadable as error:
        raise EvalRefused(
            f"Aborted before any call: {error} Nothing was created and nothing was sent."
        ) from None
    if not decision.allowed or decision.non_synthetic_count:
        raise EvalRefused(
            f"Aborted before any call: {decision.non_synthetic_count} of {len(hashes)} fixture "
            "file(s) are not on the synthetic allow-list "
            f"({decision.reason or 'not allowed'}). Nothing was created and nothing was sent."
        )
    return f"allowed, 0 of {len(hashes)} sources not on the allow-list"


def read_fixtures(directory: Path) -> list[tuple[str, str, str, bytes]]:
    found = []
    for key, name, role in FIXTURE_LIST:
        path = directory / name
        if not path.is_file():
            raise EvalRefused(
                f"Aborted: the committed fixture {name} is missing. Nothing was sent."
            )
        found.append((key, name, role, path.read_bytes()))
    return found


def live_settings(loader: Callable[[], Settings]) -> Settings:
    """The app settings for a live run. Raises LiveOff, in plain words, if live AI cannot run."""
    try:
        settings = loader()
    except ConfigError as error:
        raise LiveOff(f"The settings cannot be used: {error} No call was made.") from None
    if not settings.live_ai_enabled:
        raise LiveOff(
            "Live AI is not enabled in the settings (LIVE_AI_ENABLED is not true). "
            "No call was made. Use --dry-run to check the script without one."
        )
    if settings.anthropic_api_key is None:
        raise LiveOff(
            "No API key is set in the settings (ANTHROPIC_API_KEY). No call was made. "
            "Use --dry-run to check the script without one."
        )
    return settings


# --- the synthetic initiative -------------------------------------------------------------

CAPABILITIES: Final[tuple[tuple[str, Level, str, str | None], ...]] = (
    ("1", 1, "Equipment loans", None),
    ("1.1", 2, "Loan request and approval", "1"),
    ("1.1.1", 3, "Loan request", "1.1"),
    ("1.1.1.1", 4, "Submit a loan request", "1.1.1"),
    ("1.1.1.2", 4, "Record item, dates and project code", "1.1.1"),
    ("1.1.2", 3, "Loan approval", "1.1"),
    ("1.1.2.1", 4, "Department head approval", "1.1.2"),
    ("1.1.2.2", 4, "Finance partner approval", "1.1.2"),
    ("1.2", 2, "Item issue and return", "1"),
    ("1.2.1", 3, "Item issue", "1.2"),
    ("1.2.1.1", 4, "Condition check and form LF-1", "1.2.1"),
    ("1.2.1.2", 4, "Hand over the item", "1.2.1"),
    ("1.2.2", 3, "Item return", "1.2"),
    ("1.2.2.1", 4, "Return within the end date", "1.2.2"),
    ("1.2.2.2", 4, "Damage inspection and report", "1.2.2"),
)


def synthetic_nodes() -> list[CapabilityNode]:
    """A small four-level map for the synthetic procedure. Supplied (nobody generated it), so its
    nodes carry no reason and no verification."""
    return [
        CapabilityNode(
            id=node_id,
            level=level,
            name=name,
            parent_id=parent,
            why=None,
            status="confirmed",
            origin="supplied",
            basis="Stated",
            provenance="Manual",
            verification="Not recorded",
            source=NodeSource(kind="file", ref="synthetic evaluation script"),
        )
        for node_id, level, name, parent in CAPABILITIES
    ]


def confirm_baseline(maps: MapStore, initiative_id: str, version: str = "0.1") -> None:
    nodes = synthetic_nodes()
    maps.write_map(
        initiative_id,
        CapabilityMap(version=version, state="confirmed", mode="imported", nodes=nodes),
    )
    counts = {str(level): sum(1 for n in nodes if n.level == level) for level in (1, 2, 3, 4)}
    maps.append_version(
        initiative_id,
        VersionRecord(
            version=version,
            date=datetime.now(UTC).strftime("%Y-%m-%d"),
            counts=counts,
            sources_used=["The synthetic evaluation script"],
            mode="imported",
            rules_applied=[],
            checks_run=[],
            changes_since_generation=0,
            confirmed_by="local",
            confirmed_at=datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
            input_change_impact=[],
            nodes=nodes,
        ),
    )


@dataclass
class Rig:
    repository: JsonFileRepository
    initiative_id: str
    runs: RunService
    analysis: DiscoverAnalysis
    ingest: DiscoverIngest
    store: DiscoverStore
    maps: MapStore
    measuring: MeasuringGateway
    source_ids: dict[str, str]


def build_rig(
    workdir: Path,
    gateway: ModelGateway,
    files: Sequence[tuple[str, str, str, bytes]],
    allow_list: Path,
    *,
    live_ai_enabled: bool,
) -> Rig:
    repository = JsonFileRepository(workdir / "repository")
    initiative_id = repository.create_initiative(INITIATIVE_NAME).id
    repository.update_initiative(
        initiative_id, lambda record: record.model_copy(update={"synthetic": True})
    )
    maps = MapStore(repository)
    confirm_baseline(maps, initiative_id)
    ingest = DiscoverIngest(repository, allow_list_path=allow_list)
    source_ids: dict[str, str] = {}
    for key, name, role, data in files:
        record = ingest.add_source(initiative_id, name, data)
        ingest.set_role(initiative_id, record.id, role)
        source_ids[key] = record.id
    measuring = MeasuringGateway(gateway)
    runs = RunService(
        repository,
        PromptLibrary(PROMPT_DIR),
        measuring,
        live_ai_enabled=live_ai_enabled,
        live_ai_on_reference_data=False,
    )
    measuring.bind(runs)
    analysis = DiscoverAnalysis(
        repository,
        runs,
        live_ai_on_non_synthetic_data=False,  # never on: a non-synthetic source stops the run
        ingest=ingest,
        allow_list_path=allow_list,
    )
    return Rig(
        repository,
        initiative_id,
        runs,
        analysis,
        ingest,
        DiscoverStore(repository),
        maps,
        measuring,
        source_ids,
    )


def run_to_end(rig: Rig, timeout: float, write: Callable[[str], None]) -> RunRecord:
    """Start the analysis and wait for it. A start refused (anything the guard or the checks say) is
    an EvalRefused with its words. After the timeout the run is cancelled and the report says so."""
    unread = rig.analysis.unread_pages(rig.initiative_id)
    if unread:
        rig.analysis.acknowledge_unread(rig.initiative_id)
        write(f"Unread pages acknowledged: {unread}")
    reason = rig.analysis.refusal(rig.initiative_id)
    if reason is not None:
        raise EvalRefused(f"Aborted before any call: {reason}")
    started = rig.analysis.start(rig.initiative_id)
    write(f"Run {started.run_id} started.")
    began = time.monotonic()
    shown = ""
    while not rig.runs.wait(rig.initiative_id, started.run_id, 2.0):
        current = rig.runs.get(rig.initiative_id, started.run_id)
        line = ", ".join(f"{s.name}: {s.status}" for s in current.stages)
        if line != shown:
            write(line)
            shown = line
        if time.monotonic() - began > timeout:
            write("The time limit passed; asking the run to stop.")
            rig.runs.cancel(rig.initiative_id, started.run_id)
            rig.runs.wait(rig.initiative_id, started.run_id, 120.0)
            break
    rig.measuring.finish()
    return rig.runs.get(rig.initiative_id, started.run_id)


# --- measuring and evaluating ---------------------------------------------------------------------


def _run_file(rig: Rig, run_id: str, name: str) -> Any:
    try:
        return rig.repository.read_run_file(rig.initiative_id, run_id, name)
    except RepositoryError:
        return None


def measure(rig: Rig, run: RunRecord) -> Measured:
    initiative_id = rig.initiative_id
    result = _run_file(rig, run.run_id, "result")
    requests = _run_file(rig, run.run_id, "request")
    baseline = confirmed_baseline(rig.maps, initiative_id)
    items = rig.store.read_open_items(initiative_id).items
    return Measured(
        sources=tuple(rig.ingest.list_sources(initiative_id)),
        source_ids=rig.source_ids,
        pages=rig.store.read_page_text(initiative_id),
        units=tuple(rig.store.units(initiative_id, "evidence_unit")),
        steps=tuple(rig.store.units(initiative_id, "process_step")),
        flows=tuple(rig.store.units(initiative_id, "process_flow")),
        stages=rig.store.read_stages(initiative_id),
        lanes=rig.store.read_lanes(initiative_id),
        items=tuple(items),
        run=run,
        result=result if isinstance(result, dict) else {},
        requests=tuple(requests) if isinstance(requests, list) else (),
        calls=tuple(rig.measuring.calls),
        baseline=() if baseline is None else baseline.nodes,
    )


def active_version(root: Path, prompt_id: str) -> int:
    # The prompts folder is PROMPT_DIR (a test points it at a pinned copy); `root` is the
    # repository, for the template, the backend modules and the shared fixtures.
    registry = json.loads((PROMPT_DIR / "registry.json").read_text(encoding="utf-8"))
    return int(registry["active"][prompt_id])


def evaluate_prompts(root: Path, m: Measured) -> list[PromptEvaluation]:
    evaluations = []
    for prompt_id in EVALUATED_PROMPTS:
        version = active_version(root, prompt_id)
        folder = PROMPT_DIR / prompt_id / f"v{version}"
        document = json.loads((folder / "tests" / "cases.json").read_text(encoding="utf-8"))
        faults = evaluate_faults(root, prompt_id, folder)
        evaluations.append(
            PromptEvaluation(
                prompt_id,
                version,
                tuple(evaluate_cases(m, prompt_id, document)),
                None if faults is None else tuple(faults),
            )
        )
    return evaluations


def run_record_path(workdir: Path, initiative_id: str, run_id: str) -> Path:
    return workdir / "repository" / "initiatives" / initiative_id / "runs" / run_id / "run.json"


# --- the whole evaluation -----------------------------------------------------------------


def run_evaluation(
    *,
    dry: bool,
    workdir: Path,
    report: Path,
    gateway: ModelGateway,
    files: Sequence[tuple[str, str, str, bytes]],
    decision: str,
    allow_list: Path,
    timeout: float,
    write: Callable[[str], None],
    root: Path = REPO_ROOT,
) -> Outcome:
    """Build, run, measure, evaluate and write the report. The caller has checked the folders and
    the allow-list decision (`decision` is its words)."""
    workdir.mkdir(parents=True, exist_ok=True)
    rig = build_rig(workdir, gateway, files, allow_list, live_ai_enabled=True)
    run = run_to_end(rig, timeout, write)
    write(f"Run ended: {run.status}.")
    m = measure(rig, run)
    evaluations = evaluate_prompts(root, m)
    ctx = Context(
        dry=dry,
        date=datetime.now(UTC).strftime("%Y-%m-%d"),
        workdir=str(workdir),
        run_record_path=str(run_record_path(workdir, rig.initiative_id, run.run_id)),
        report_path=str(report),
        allow_list_decision=decision,
    )
    try:
        text = fill(template_text(root), sections(ctx, m, evaluations))
    except TemplateError as error:
        raise EvalRefused(f"The report template does not match the report: {error}") from None
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(text, encoding="utf-8")
    verdicts = {ev.prompt_id: verdict(ev) for ev in evaluations}
    code = EXIT_DONE if run.status == "completed" else EXIT_RUN_NOT_COMPLETED
    return Outcome(code, report, verdicts)


def template_text(root: Path) -> str:
    return (root / "docs" / "checks" / "M5-synthetic-evaluation-template.md").read_text(
        encoding="utf-8"
    )


# --- the command line ---------------------------------------------------------------------


def parse(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Synthetic evaluation of the Discover prompts (not part of the gate)."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="use a scripted gateway: no key is read and no call is made",
    )
    parser.add_argument(
        "--workdir",
        type=Path,
        help="a new or empty folder for the temporary repository (default: a new temp folder)",
    )
    parser.add_argument(
        "--report",
        type=Path,
        help="where to write the report (live default: docs/checks/M5-synthetic-evaluation.md; "
        "dry run default: inside the temporary folder)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT_SECONDS,
        help="seconds to wait for the run before asking it to stop (default 3600)",
    )
    return parser.parse_args(argv)


def main(
    argv: Sequence[str] | None = None,
    *,
    settings_loader: Callable[[], Settings] | None = None,
    gateway_factory: Callable[[Settings], ModelGateway] | None = None,
    allow_list: Path = DEFAULT_ALLOW_LIST_PATH,
    fixtures: Path = FIXTURES_DIR,
    out: Callable[[str], None] = print,
) -> int:
    """The command. `settings_loader`, `gateway_factory`, `allow_list` and `fixtures` are test
    seams; the defaults are the app's settings, the real gateway and the committed files."""
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = parse(argv)
    out("A.D.A.P.T.: synthetic evaluation of the Discover prompts (not part of the gate)")
    out("Synthetic input only. This does not show that the prompts work on real documents.")
    gateway: ModelGateway
    settings: Settings | None = None
    try:
        if args.dry_run:
            gateway = DryGateway()
            out("DRY RUN: scripted replies, no model is called, no key is read.")
        else:
            settings = live_settings(settings_loader or (lambda: load_settings(config.ENV_FILE)))
            gateway = (gateway_factory or Gateway)(settings)
            out(
                "Live run: the Anthropic API is called through the gateway. The key is never shown."
            )
        protected = protected_folders(
            dict(os.environ), None if settings is None else settings.data_dir
        )
        files = read_fixtures(fixtures)
        decision = check_allow_list(files, allow_list)
        out(f"Allow-list decision before any call: {decision}.")
        if args.workdir is not None:
            workdir = check_not_protected(args.workdir, protected, "the working folder")
            if workdir.exists() and any(workdir.iterdir()):
                raise EvalRefused(f"Refused: the working folder {workdir} is not empty.")
        else:
            workdir = check_not_protected(
                Path(tempfile.mkdtemp(prefix="blueprint-eval-")), protected, "the working folder"
            )
        default_report = workdir / "M5-synthetic-evaluation-DRY-RUN.md" if args.dry_run else REPORT
        report = check_not_protected(args.report or default_report, protected, "the report")
        if args.dry_run and report == REPORT.resolve():
            raise EvalRefused(
                "Refused: a dry run does not write docs/checks/M5-synthetic-evaluation.md, so a "
                "scripted report cannot stand in for the evaluation. Nothing was written."
            )
        outcome = run_evaluation(
            dry=args.dry_run,
            workdir=workdir,
            report=report,
            gateway=gateway,
            files=files,
            decision=decision,
            allow_list=allow_list,
            timeout=args.timeout,
            write=out,
        )
    except LiveOff as error:
        out(str(error))
        return EXIT_LIVE_OFF
    except EvalRefused as error:
        out(str(error))
        return EXIT_REFUSED
    out(f"Report written: {outcome.report}")
    for prompt_id, result in outcome.verdicts.items():
        out(f"  {prompt_id}: {result}")
    return outcome.exit_code


if __name__ == "__main__":
    raise SystemExit(main())
