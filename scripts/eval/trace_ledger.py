"""The trace ledger (M9, spec 09 section 4.1: every number on screen traces to the data).

Counts what is STORED, by reading the JSON files of a data folder directly, with none of the app's
own code between the files and the count. With no --data-dir it reads the folder the app would use,
DATA_DIR_OVERRIDE included, so a screen is never compared with the wrong folder. A screen's number
is then compared with this ledger, by hand in the browser sweep or by a test that reads the API.
It never changes a stored file; the
ledger itself (counts and ids, never document text) goes to `<data folder>/reports/` by default,
which is gitignored.

The reference initiative is also compared with the golden counts of spec 10 section 4 [F: spec 10;
the same counts the golden tests assert]. A count that is not recorded is None, never 0.

Usage (repo root):
  .venv\\Scripts\\python.exe scripts\\eval\\trace_ledger.py [--data-dir DIR] [--out FILE]
Exit code 1 when the reference initiative is present and a golden count differs.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app import config  # noqa: E402
from app.config import ConfigError, configured_data_dir  # noqa: E402

# Spec 10 section 4, as the brief of M9 states them [F].
GOLDEN_REFERENCE: dict[str, int] = {
    "map_nodes_level_1_to_4": 118,
    "evidence_units": 336,
    "evidence_text": 288,
    "evidence_vision": 48,
    "evidence_as_is": 311,
    "steps": 90,
    "roles": 24,
    "raci_rows": 111,
    "raci_cells": 234,
    "rules": 23,
    "differences": 27,
    "clarification_Q": 24,
    "clarification_OQ": 21,
    "clarification_RQ": 10,
    "rows_no_accountable": 56,
    "rows_no_a_with_roles": 49,
    "rows_no_role": 7,
    "rows_joint_a": 3,
}


TARGET_SOURCES = {"1C", "SWIFT"}


def _read(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except OSError, ValueError:
        return None


def _items(raw: Any) -> list[dict[str, Any]] | None:
    """A unit or record file is a list, or an object holding one. Anything else is not recorded."""
    if isinstance(raw, list):
        return [item for item in raw if isinstance(item, dict)]
    if isinstance(raw, dict):
        for key in ("units", "items", "rows", "nodes"):
            inner = raw.get(key)
            if isinstance(inner, list):
                return [item for item in inner if isinstance(item, dict)]
    return None


def _folder_counts(folder: Path) -> dict[str, int | None]:
    counts: dict[str, int | None] = {}
    if not folder.is_dir():
        return counts
    for path in sorted(folder.glob("*.json")):
        items = _items(_read(path))
        counts[path.stem] = None if items is None else len(items)
    return counts


def initiative_ledger(folder: Path) -> dict[str, Any]:
    head = _read(folder / "initiative.json")
    head = head if isinstance(head, dict) else {}
    units = {p.stem: _items(_read(p)) or [] for p in sorted((folder / "units").glob("*.json"))}
    records = {p.stem: _items(_read(p)) for p in sorted((folder / "records").glob("*.json"))}

    evidence = units.get("evidence_unit", [])
    cells = units.get("raci_cell", [])
    rows = records.get("raci_rows") or []
    nodes = records.get("capability_nodes") or []
    clar = units.get("clarification", [])
    cells_with_a: Counter[str] = Counter(
        str(cell.get("row_id")) for cell in cells if cell.get("letter") == "A"
    )
    flags = Counter(flag for row in rows for flag in (row.get("flags") or []))
    ledger: dict[str, Any] = {
        "id": folder.name,
        "name": head.get("name"),
        "reference": head.get("reference") is True,
        "synthetic": head.get("synthetic") is True,
        "unit_files": {kind: len(items) for kind, items in units.items()},
        "record_files": {
            kind: (None if items is None else len(items)) for kind, items in records.items()
        },
        "runs": len([p for p in (folder / "runs").glob("run-*") if p.is_dir()]),
        "derived": {
            "map_nodes_level_1_to_4": sum(1 for n in nodes if int(n.get("lv", 0) or 0) >= 1),
            "evidence_units": len(evidence),
            "evidence_text": sum(1 for u in evidence if u.get("mode") == "text"),
            "evidence_vision": sum(1 for u in evidence if u.get("mode") == "vision"),
            # Reference only (REF-07): units from 1C or SWIFT are target content, never as-is.
            # A live initiative keeps source roles elsewhere: its count is not recorded here.
            "evidence_as_is": (
                sum(1 for u in evidence if u.get("source_id") not in TARGET_SOURCES)
                if head.get("reference") is True
                else None
            ),
            "steps": len(units.get("process_step", [])),
            "roles": len(units.get("role", [])),
            "raci_rows": len(rows),
            "raci_cells": len(cells),
            "raci_cells_stated": sum(1 for c in cells if c.get("basis") == "Stated"),
            "raci_cells_inferred": sum(1 for c in cells if c.get("basis") == "Inferred"),
            "rules": len(units.get("rule", [])),
            "differences": sum(
                1 for u in units.get("open_item", []) if u.get("open_type") == "Difference"
            ),
            "role_conflicts": len(units.get("role_conflict", [])),
            "clarification_Q": sum(1 for c in clar if c.get("namespace") == "Q"),
            "clarification_OQ": sum(1 for c in clar if c.get("namespace") == "OQ"),
            "clarification_RQ": sum(1 for c in clar if c.get("namespace") == "RQ"),
            "rows_no_a_with_roles": flags.get("no-A", 0),
            "rows_no_role": flags.get("no-role", 0),
            "rows_joint_a": flags.get("joint-A", 0),
            "rows_no_accountable": flags.get("no-A", 0) + flags.get("no-role", 0),
            # Independent of the stored flag: rows that no cell makes Accountable.
            "rows_without_an_A_cell": sum(
                1 for row in rows if cells_with_a.get(str(row.get("id")), 0) == 0
            ),
            "rows_with_two_or_more_A_cells": sum(
                1 for row in rows if cells_with_a.get(str(row.get("id")), 0) >= 2
            ),
        },
    }
    return ledger


def check_reference(ledger: dict[str, Any]) -> list[str]:
    """What differs from the golden counts: one line per difference, ids and counts only."""
    failures = []
    derived = ledger["derived"]
    for name, expected in GOLDEN_REFERENCE.items():
        actual = derived.get(name)
        if actual != expected:
            failures.append(f"{name}: expected {expected}, found {actual}")
    return failures


def build_ledger(data_dir: Path) -> dict[str, Any]:
    folders = sorted(p for p in (data_dir / "initiatives").glob("ini-*") if p.is_dir())
    initiatives = [initiative_ledger(folder) for folder in folders]
    problems: list[str] = []
    for item in initiatives:
        if item["reference"]:
            problems += [f"{item['id']}: {line}" for line in check_reference(item)]
    return {
        "made": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "data_dir": data_dir.name,
        "initiatives": initiatives,
        "golden_differences": problems,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=Path, default=None)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()
    try:
        data_dir = args.data_dir or configured_data_dir(config.ENV_FILE)
    except ConfigError as problem:
        sys.stderr.write(f"Cannot work out the data folder: {problem}\n")
        return 2
    ledger = build_ledger(data_dir)
    out = args.out or data_dir / "reports" / f"trace-ledger-{ledger['made'].replace(':', '')}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(ledger, indent=2, sort_keys=True), encoding="utf-8")
    for item in ledger["initiatives"]:
        kind = "reference" if item["reference"] else ("synthetic" if item["synthetic"] else "live")
        sys.stdout.write(f"{item['id']} ({kind}): {json.dumps(item['derived'], sort_keys=True)}\n")
    if ledger["golden_differences"]:
        for line in ledger["golden_differences"]:
            sys.stdout.write(f"GOLDEN DIFFERS  {line}\n")
        return 1
    sys.stdout.write(f"Ledger written to {out.name}; reference golden counts: no difference.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
