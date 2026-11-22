"""The rehearsal of the roles, rules and RACI extraction on the SWIFT PTW reference material (M6b;
the M6 amendments of 22 Nov 2026). NOT PART OF THE GATE.

    .venv/Scripts/python.exe scripts/eval/rehearse_extraction.py

What it does, in order:
1. Reads the reference initiative in the app's data folder, read only: its As-Is evidence units
   (the sources 1A, CW, HW and CS of spec 10), its process steps, and its recorded roles, rules,
   RACI letters and rows (the register).
2. Copies the units and steps into a SCRATCH repository of its own, inside `data/rehearsal/` (the
   material is BASF's, so it stays under `data/`, which is gitignored). The reference data itself
   is never written to.
3. Runs the same three stages the product runs (p08.extract_roles, p08.extract_rules,
   p08.assign_raci) on the scratch initiative, through the real gateway. It sends the As-Is units
   of the reference material to the Anthropic API, which Nethaji approved on 22 Nov 2026.
4. Compares what the run stored with the register and prints the report: COUNTS and IDS only.
   No document text is printed or written to the report. The run's own record stays in the scratch
   folder under `data/`.

A criterion "met" is a count that agrees with the register. It is not a validation. The criteria are
proposals, printed beside each result (backend/discover/rehearsal.py).

Exit codes: 0 the run ended and the report was printed (a criterion may still be not met); 1 the run
did not complete; 2 live AI cannot run; 3 refused before any call (a scratch folder outside
data/rehearsal, or no reference data).
"""

import argparse
import hashlib
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "backend"))

from ai.gateway import Gateway  # noqa: E402
from ai.prompt_loader import PromptLibrary  # noqa: E402
from ai.runs import RunService  # noqa: E402
from app import config  # noqa: E402
from app.config import ConfigError, load_settings  # noqa: E402
from discover.extract_pipeline import build_extract_pipeline  # noqa: E402
from discover.extract_work import STAGE_NAMES  # noqa: E402
from discover.models import SourceRecord  # noqa: E402
from discover.rehearsal import live_from, register_from, rehearse, report  # noqa: E402
from discover.source_roles import REFERENCE_SOURCE_ROLES  # noqa: E402
from discover.stores import KIND_EVIDENCE, KIND_STEP, DiscoverStore  # noqa: E402
from discover.work import Baseline, Environment  # noqa: E402
from loaders.reference_manifest import INITIATIVE_ID  # noqa: E402
from repository.json_store import JsonFileRepository  # noqa: E402
from repository.models import Unit  # noqa: E402

MAX_WAIT_SECONDS = 3600
SCRATCH_PARENT = Path("data") / "rehearsal"


def _scratch_folder(chosen: str | None) -> Path:
    parent = (REPO / SCRATCH_PARENT).resolve()
    folder = (
        Path(chosen).resolve() if chosen else parent / datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    )
    if parent not in folder.parents:
        raise SystemExit(3)
    return folder


def _sources(units: list[Unit]) -> tuple[SourceRecord, ...]:
    found = sorted({unit.source_id for unit in units if unit.source_id})
    return tuple(
        SourceRecord(
            id=source,
            file_name=source,
            stored_name=source,
            sha256=hashlib.sha256(source.encode("utf-8")).hexdigest(),
            role=REFERENCE_SOURCE_ROLES.get(source, "Reference"),  # type: ignore[arg-type]
            pages=1,
            size_bytes=1,
            added_at="2026-11-22T00:00:00.000Z",
            synthetic=False,
        )
        for source in found
    )


def _units_not_accounted(folder: Path, initiative: str, run_id: str) -> int:
    path = folder / "initiatives" / initiative / "runs" / run_id / "result.json"
    data: Any = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    section = data.get("rules") if isinstance(data, dict) else None
    listed = section.get("units_not_accounted") if isinstance(section, dict) else None
    return len(listed) if isinstance(listed, list) else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0] if __doc__ else "")
    parser.add_argument("--scratch", help="a folder inside data/rehearsal")
    args = parser.parse_args()
    folder = _scratch_folder(args.scratch)
    try:
        settings = load_settings(config.ENV_FILE)
    except ConfigError as error:
        print(f"Live AI cannot run: {error}")
        return 2
    if not settings.live_ai_enabled:
        print("Live AI is not enabled (LIVE_AI_ENABLED). Nothing was sent.")
        return 2
    source = JsonFileRepository(settings.data_dir)
    try:
        everything = source.list_units(INITIATIVE_ID, KIND_EVIDENCE)
        steps = source.list_units(INITIATIVE_ID, KIND_STEP)
    except Exception as error:  # the reference data is not loaded; say so, plainly
        print(f"The reference data could not be read ({type(error).__name__}). Nothing was sent.")
        return 3
    units = [u for u in everything if REFERENCE_SOURCE_ROLES.get(u.source_id) == "As-Is"]
    register = register_from(
        source.list_units(INITIATIVE_ID, "role"),
        source.list_units(INITIATIVE_ID, "rule"),
        source.list_units(INITIATIVE_ID, "raci_cell"),
        source.read_records(INITIATIVE_ID, "raci_rows"),
    )
    print(f"Units given: {len(units)}; steps given: {len(steps)}; scratch: inside data/rehearsal")

    repository = JsonFileRepository(folder)
    initiative = repository.create_initiative("Rehearsal").id
    store = DiscoverStore(repository)
    repository.replace_units(initiative, KIND_EVIDENCE, units)
    repository.replace_units(initiative, KIND_STEP, steps)
    store.mark_complete(initiative, "assembled")
    env = Environment(
        repository=repository,
        store=store,
        initiative_id=initiative,
        sources=_sources(units),
        inventory={},
        baseline=Baseline("0", ()),
        non_synthetic_sources=len({u.source_id for u in units}),
        switch_on=True,
    )
    library = PromptLibrary(settings.prompt_dir)
    gateway = Gateway(settings)
    runs = RunService(
        repository,
        library,
        gateway,
        live_ai_enabled=True,
        live_ai_on_reference_data=True,
    )
    started = runs.start(initiative, build_extract_pipeline(env))
    begun = time.monotonic()
    while not runs.wait(initiative, started.run_id, 10.0):
        if time.monotonic() - begun > MAX_WAIT_SECONDS:
            print("The run did not end in an hour. It was left running.")
            return 1
    run = runs.get(initiative, started.run_id)
    print(f"Run {run.status}; stages: {', '.join(f'{s.name}: {s.status}' for s in run.stages)}")
    print(
        f"Counts: proposed {run.counts.proposed}, verified {run.counts.verified}, "
        f"rejected {run.counts.rejected}"
    )
    if run.error is not None:
        print(f"Failed: {run.error.message[:300]}")
    done = [s.name for s in run.stages if s.status == "done"]
    finished = [
        key
        for key, name in zip(("roles", "rules", "raci"), STAGE_NAMES, strict=True)
        if name in done
    ]
    live = live_from(
        repository.list_units(initiative, "role"),
        repository.list_units(initiative, "rule"),
        repository.list_units(initiative, "raci_cell"),
        [step.id for step in steps if step.verification != "rejected"],
        units_not_accounted=_units_not_accounted(folder, initiative, started.run_id),
        stages_finished=finished,
    )
    print()
    print(report(rehearse(register, live)))
    return 0 if run.status == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
