"""Make a synthetic initiative at, or above, the size of the BASF reference data, and many small
ones for Home, so the product can be measured at scale (M9, spec 09 section 4.1; spec 05 "Scale").

DEVELOPMENT ONLY, like `seed_synthetic_initiatives.py`: it is outside the app, the gate and both
builds. Two behaviours are tested in the gate: it refuses to write into the app's data folder
(data/, the folder DATA_DIR names, or the folder the app's .env names), and every initiative it
writes is flagged synthetic and never reference, so the app badges it Synthetic. Nothing here is
BASF text: every name is "Synthetic ..." and every quote is made up. The counts at scale 1 are the
sizes of the reference data (spec 10 section 4) and of the live rules run (568 rules), used as a
ruler and not as content.

    .venv\\Scripts\\python.exe scripts\\dev\\seed_scale_initiative.py --target C:\temp\bs-scale ^
        --scale 3 --home 200

`--scale` multiplies the sizes (1 to 10). `--home` adds that many small initiatives for the Home
list. To look at the result, start the app with DATA_DIR set to the folder (never data/).
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "backend"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from seed_synthetic_initiatives import (  # noqa: E402
    INDUSTRIES,
    SeedRefused,
    check_target,
    protected_folders,
)

from app.config import ENV_FILE, ConfigError, configured_data_dir  # noqa: E402
from repository.clock import Clock, utc_now  # noqa: E402
from repository.json_store import JsonFileRepository  # noqa: E402
from repository.models import Unit  # noqa: E402

# The sizes at scale 1: the reference data (spec 10 section 4) and the rules run of 22 Nov.
STEPS = 90
ROLES = 24
ROWS = 111
RULES = 568
EVIDENCE = 336
REQUIREMENTS = 100
CLARIFICATIONS = 55
OPEN_ITEMS = 49
LETTERS = ("R", "A", "C", "I")
MAX_SCALE = 10
MAX_HOME = 500


def _unit(unit_id: str, kind: str, label: str, **extra: Any) -> Unit:
    base: dict[str, Any] = {
        "id": unit_id,
        "kind": kind,
        "label": label,
        "source_id": "S1",
        "location": "p. 1",
        "excerpt": label,
        "basis": "Stated",
        "confidence": "High",
        "provenance": "Manual",
        "verification": "proposed",
        "review": "not_reviewed",
        "phase": "discover",
        "version": 1,
        "links": [],
        "flags": [],
        "created_by": "local",
        "origin": "manual",
        "reviewed_by": None,
        "reviewed_at": None,
        "history": [],
    }
    base.update(extra)
    return Unit.from_json(base)


def sizes(scale: int) -> dict[str, int]:
    return {
        "steps": STEPS * scale,
        "roles": ROLES * scale,
        "rows": ROWS * scale,
        "rules": RULES * scale,
        "evidence": EVIDENCE * scale,
        "requirements": REQUIREMENTS * scale,
        "clarifications": CLARIFICATIONS * scale,
        "open_items": OPEN_ITEMS * scale,
    }


def seed_scale(target: Path, scale: int, home: int, clock: Clock = utc_now) -> dict[str, Any]:
    """Write one large synthetic initiative and `home` small ones. Returns what was written."""
    count = sizes(scale)
    repository = JsonFileRepository(target, clock=clock)
    record = repository.create_initiative("Synthetic scale initiative")
    repository.update_initiative(
        record.id,
        lambda r: r.model_copy(update={"synthetic": True, "industry": INDUSTRIES[0]}),
    )
    initiative_id = record.id

    roles = [
        _unit(
            f"RL-{n:03d}",
            "role",
            f"Synthetic role {n}",
            tier="core" if n % 3 else "supporting",
            variants=[],
            aliases=[],
            qualification=[],
            absent_items=[],
            possible_duplicates=[],
            tier_units=[],
            unit_ids=[],
        )
        for n in range(1, count["roles"] + 1)
    ]
    steps = [
        _unit(
            f"ST-{n:03d}",
            "process_step",
            f"Synthetic step {n}",
            lane=f"Synthetic role {n % count['roles'] + 1}",
            lane_id=None,
            stage=None,
            stage_id=None,
            position="placed",
            variant=None,
            is_control=False,
            control_unit_id=None,
            unit_ids=[],
        )
        for n in range(1, count["steps"] + 1)
    ]
    rows = [
        {
            "id": f"RC-ST-{n:03d}",
            "kind": "step",
            "label": f"Synthetic step {n}",
            "pt": None,
            "question_hint": f"Who carries out synthetic step {n}?",
            "row_note": None,
            "step": f"ST-{n:03d}",
        }
        for n in range(1, count["rows"] + 1)
    ]
    cells = []
    for n in range(1, count["rows"] + 1):
        for offset, letter in enumerate(LETTERS[: 1 + n % 3]):  # one to three letters per row
            role = (n * 7 + offset * 5) % count["roles"] + 1
            cells.append(
                _unit(
                    f"RC-ST-{n:03d}.RL-{role:03d}.{letter}",
                    "raci_cell",
                    f"Synthetic cell {n}",
                    row_id=f"RC-ST-{n:03d}",
                    role_id=f"RL-{role:03d}",
                    letter=letter,
                    verb=None,
                    trigger_kind="lane",
                    trigger_unit_id=None,
                    variant=None,
                )
            )
    rules = [
        _unit(
            f"BR-{n:04d}-01",
            "rule",
            f"Synthetic rule {n}: a synthetic person must complete synthetic step {n % 90 + 1}.",
            rule_type="qualification or competence" if n % 2 else "precondition",
            must_have={
                "criteria": [],
                "reason": "Synthetic.",
                "status": "proposed",
                "trigger_words": [],
                "value": "Unsure",
            },
            actors=[],
            actors_not_stated=True,
            condition=None,
            variants=[],
            other_reason=None,
            split_group=None,
            legal_reference=False,
        )
        for n in range(1, count["rules"] + 1)
    ]
    evidence = [
        _unit(
            f"EU-S1-{n:04d}",
            "evidence_unit",
            f"Synthetic statement {n}.",
            mode="vision" if n % 7 == 0 else "text",
            page=n % 100 + 1,
            statement_kind="statement",
            subject=None,
            placement="body",
            legal_reference=False,
        )
        for n in range(1, count["evidence"] + 1)
    ]
    requirements = [
        _unit(
            f"REQ-{n:04d}",
            "requirement",
            f"Synthetic requirement {n}",
            description=f"Synthetic requirement {n} in words.",
            must_have=None,
            sources=[],
            fit_gap=None,
            edited=False,
            added_at="2026-11-23T00:00:00.000Z",
            phase="design",
        )
        for n in range(1, count["requirements"] + 1)
    ]
    clarifications = [
        _unit(
            f"Q-{n:03d}",
            "clarification",
            f"Synthetic question {n}?",
            namespace="Q" if n % 3 else "OQ",
            blocking=False,
            priority="Medium",
            source_text=None,
            status="open",
            added_at="2026-11-23T00:00:00.000Z",
        )
        for n in range(1, count["clarifications"] + 1)
    ]
    open_items = [
        _unit(
            f"OI-{n:03d}",
            "open_item",
            f"Synthetic open item {n}.",
            open_type="Difference" if n % 2 else "Not Supplied",
        )
        for n in range(1, count["open_items"] + 1)
    ]
    for kind_units in (
        roles,
        steps,
        cells,
        rules,
        evidence,
        requirements,
        clarifications,
        open_items,
    ):
        repository.replace_units(initiative_id, kind_units[0].kind, kind_units)
    repository.write_records(initiative_id, "raci_rows", rows)
    repository.write_records(
        initiative_id,
        "sources",
        {
            "last_number": 1,
            "sources": [
                {
                    "added_at": "2026-11-23T00:00:00.000Z",
                    "file_name": "Synthetic source.pdf",
                    "id": "S1",
                    "pages": 100,
                    "role": "As-Is",
                    "sha256": "0" * 64,
                    "size_bytes": 1,
                    "stored_name": "S1_Synthetic_source.pdf",
                    "synthetic": True,
                }
            ],
        },
    )

    small = []
    for number in range(1, home + 1):
        extra = repository.create_initiative(f"Synthetic home initiative {number}")
        repository.update_initiative(
            extra.id,
            lambda r, n=number: r.model_copy(
                update={"synthetic": True, "industry": INDUSTRIES[n % len(INDUSTRIES)]}
            ),
        )
        small.append(extra.id)
    return {"initiative_id": initiative_id, "counts": {**count, "cells": len(cells)}, "home": small}


def main(argv: Sequence[str] | None = None, *, env_file: Path | None = ENV_FILE) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument(
        "--target", required=True, type=Path, help="a separate folder to write into"
    )
    parser.add_argument("--scale", type=int, default=1, help=f"1 to {MAX_SCALE} (default 1)")
    parser.add_argument(
        "--home", type=int, default=0, help=f"extra small initiatives, 0 to {MAX_HOME}"
    )
    arguments = parser.parse_args(argv)
    if not 1 <= arguments.scale <= MAX_SCALE or not 0 <= arguments.home <= MAX_HOME:
        print(f"--scale must be 1 to {MAX_SCALE} and --home 0 to {MAX_HOME}.", file=sys.stderr)
        return 2
    try:
        try:
            real = configured_data_dir(env_file, honour_override=False)
        except ConfigError as problem:
            raise SeedRefused(
                f"Refused: the app's data folder could not be worked out ({problem}). "
                "Nothing was written."
            ) from None
        target = check_target(arguments.target, [*protected_folders(), real])
    except SeedRefused as refusal:
        print(refusal, file=sys.stderr)
        return 2
    made = seed_scale(target, arguments.scale, arguments.home)
    print(f"Wrote {made['initiative_id']} and {len(made['home'])} small initiatives to {target}.")
    print(f"Counts: {made['counts']}")
    print(f"To look at them, start the app with DATA_DIR={target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
