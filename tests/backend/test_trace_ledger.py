"""Stories: S-F2 and H2 (counts equal stored data), R1 and R2 (the reference counts), spec 09
section 4.1 (every number on screen traces to the data). The trace ledger counts what is stored,
with no app code between the files and the count. The synthetic tests use a hand-made folder; the
golden test loads the real v0.8 file into a temp folder and compares the ledger with spec 10."""

import importlib
import json
import os
import sys
from pathlib import Path
from types import ModuleType

import pytest

from loaders.reference_loader import ReferenceLoader
from loaders.reference_manifest import FILE_NAME
from tests.backend.helpers import ticking_clock

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = REPO_ROOT / "scripts" / "eval"
DEMO_DIR = REPO_ROOT / "engagements" / "basf-ptw"


@pytest.fixture(scope="module")
def ledger_module() -> ModuleType:
    sys.path.insert(0, str(SCRIPTS))
    try:
        return importlib.import_module("trace_ledger")
    finally:
        sys.path.remove(str(SCRIPTS))


def _write(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def _synthetic_initiative(data: Path, *, reference: bool) -> Path:
    folder = data / "initiatives" / "ini-00000009"
    _write(
        folder / "initiative.json",
        {"id": "ini-00000009", "name": "Synthetic", "reference": reference, "synthetic": True},
    )
    _write(
        folder / "units" / "raci_cell.json",
        [
            {"row_id": "RC-1", "letter": "R", "basis": "Stated"},
            {"row_id": "RC-1", "letter": "A", "basis": "Inferred"},
            {"row_id": "RC-2", "letter": "A", "basis": "Stated"},
            {"row_id": "RC-2", "letter": "A", "basis": "Stated"},
        ],
    )
    _write(
        folder / "records" / "raci_rows.json",
        [
            {"id": "RC-1", "flags": []},
            {"id": "RC-2", "flags": ["joint-A"]},
            {"id": "RC-3", "flags": ["no-A"]},
        ],
    )
    _write(
        folder / "units" / "evidence_unit.json",
        [
            {"id": "E1", "mode": "text", "source_id": "1A"},
            {"id": "E2", "mode": "vision", "source_id": "1C"},
        ],
    )
    return folder


def test_S_F2_the_ledger_counts_stored_units_and_rows_without_the_app(
    tmp_path: Path, ledger_module: ModuleType
) -> None:
    folder = _synthetic_initiative(tmp_path, reference=False)
    derived = ledger_module.initiative_ledger(folder)["derived"]
    assert derived["raci_cells"] == 4 and derived["raci_cells_stated"] == 3
    assert derived["raci_cells_inferred"] == 1
    assert derived["raci_rows"] == 3
    # Counted from the cells, whatever the stored flag says: RC-3 has no A cell; RC-2 has two.
    assert derived["rows_without_an_A_cell"] == 1
    assert derived["rows_with_two_or_more_A_cells"] == 1
    assert derived["rows_joint_a"] == 1 and derived["rows_no_a_with_roles"] == 1
    assert derived["evidence_text"] == 1 and derived["evidence_vision"] == 1


def test_FND06_a_live_initiative_has_no_recorded_as_is_count_not_zero(
    tmp_path: Path, ledger_module: ModuleType
) -> None:
    folder = _synthetic_initiative(tmp_path, reference=False)
    assert ledger_module.initiative_ledger(folder)["derived"]["evidence_as_is"] is None
    reference = _synthetic_initiative(tmp_path / "ref", reference=True)
    # REF-07: a unit from 1C is target content, never as-is.
    assert ledger_module.initiative_ledger(reference)["derived"]["evidence_as_is"] == 1


def test_the_ledger_reads_only_and_a_missing_file_is_not_recorded_not_zero(
    tmp_path: Path, ledger_module: ModuleType
) -> None:
    folder = _synthetic_initiative(tmp_path, reference=False)
    (folder / "records" / "raci_rows.json").write_text("{not json", encoding="utf-8")
    before = sorted(p.name for p in folder.rglob("*"))
    ledger = ledger_module.initiative_ledger(folder)
    assert ledger["record_files"]["raci_rows"] is None  # unreadable: None, never 0
    assert sorted(p.name for p in folder.rglob("*")) == before  # it wrote nothing


def test_the_ledger_flags_a_reference_count_that_differs_from_spec_10(
    tmp_path: Path, ledger_module: ModuleType
) -> None:
    folder = _synthetic_initiative(tmp_path, reference=True)
    differences = ledger_module.check_reference(ledger_module.initiative_ledger(folder))
    assert any(line.startswith("steps: expected 90") for line in differences)
    assert all(line.count(":") == 1 for line in differences)  # a name and counts, nothing else


@pytest.mark.golden
def test_R1_the_ledger_of_the_loaded_real_file_equals_the_spec_10_counts(
    tmp_path: Path, ledger_module: ModuleType
) -> None:
    if not (DEMO_DIR / FILE_NAME).is_file():
        if os.environ.get("GOLDEN_REQUIRED"):
            pytest.fail("GOLDEN_REQUIRED is set and the reference file is absent.")
        pytest.skip("golden: the real reference file is absent")
    data = tmp_path / "data"
    ReferenceLoader(data, DEMO_DIR, clock=ticking_clock()).ensure()
    ledger = ledger_module.build_ledger(data)
    assert ledger["golden_differences"] == []
    (reference,) = ledger["initiatives"]
    assert reference["reference"] is True
    assert reference["derived"]["rows_without_an_A_cell"] == 56
