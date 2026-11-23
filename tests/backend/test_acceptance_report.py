"""FND-06 (a missing value reads "Not recorded", never 0), DIS-04 (every page yields a unit or is
listed with a reason), DSV-23 (a reviewer figure only after a reviewer has read a sample), spec 09
section 4.1 (every number traces to the data); change request 2026-11-24, acceptance
evidence report.

The report reads a hand-made synthetic data folder: three pages, a few units, one run result. It
never reads the real `data/`. Planted document text must not reach the report (non-negotiable 9)."""

import importlib
import json
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts" / "eval"
PLANTED = "PLANTED-DOCUMENT-WORDS"


@pytest.fixture(scope="module")
def report() -> ModuleType:
    sys.path.insert(0, str(SCRIPTS))
    try:
        return importlib.import_module("acceptance_report")
    finally:
        sys.path.remove(str(SCRIPTS))


def _write(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def _unit(unit_id: str, page: str, **changes: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "id": unit_id,
        "source_id": "S1",
        "page": page,
        "location": f"p. {page}",
        "basis": "Stated",
        "confidence": "High",
        "provenance": "Automated",
        "verification": "verified",
        "review": "not_reviewed",
        "excerpt": PLANTED,
        "links": [],
    }
    base.update(changes)
    return base


def _initiative(data: Path, name: str, *, reference: bool = False, listed: bool = True) -> Path:
    folder = data / "initiatives" / name
    _write(
        folder / "initiative.json",
        {
            "id": name,
            "name": "Synthetic",
            "reference": reference,
            "synthetic": False,
            "created_at": "2026-11-24T00:00:00Z",
        },
    )
    _write(folder / "records" / "sources.json", {"sources": [{"id": "S1"}]})
    _write(
        folder / "records" / "pages.json",
        {
            "pages": {
                "S1": [
                    {"page_no": 1, "kind": "text"},
                    {"page_no": 2, "kind": "text"},
                    {"page_no": 3, "kind": "text"},
                ]
            }
        },
    )
    _write(folder / "units" / "evidence_unit.json", [_unit("EU-0001", "1"), _unit("EU-0002", "2")])
    locations = [{"source_id": "S1", "location": "p. 3", "reason": PLANTED}] if listed else []
    _write(
        folder / "runs" / "run-0001" / "result.json",
        {"sections": {"no_content_locations": locations}},
    )
    _write(
        folder / "runs" / "run-0001" / "run.json",
        {
            "run_id": "run-0001",
            "mode": "live",
            "pipeline": "P-03",
            "status": "completed",
            "counts": {"proposed": 4, "verified": 3, "rejected": 1},
            "rejections": [{"unit": "u1", "verifier": "page_in_call", "reason": PLANTED}],
        },
    )
    return folder


@pytest.fixture
def quick_spec(report: ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
    spec = {
        "requirements": 10,
        "named_by_a_test": 9,
        "untested": ["ZZZ-36"],
        "test_files_read": 3,
        "reasons": {"ZZZ-36": "listed with a reason"},
    }
    monkeypatch.setattr(report, "spec_test_coverage", lambda: spec)


def test_the_status_words_follow_the_rule(report: ModuleType) -> None:
    status = report.status_for
    assert status(100.0, 100.0, 0, 0) == "Met"
    assert status(99.4, 100.0, 1, 1) == "Partly"
    assert status(99.4, 100.0, 1, 0) == "Not met"
    assert status(None, 90.0, 0, 0) == "Not recorded"


def test_a_percentage_is_cut_never_rounded_up(report: ModuleType) -> None:
    assert report.floor_pct(2499, 2500) == 99.9
    assert report.fraction(2499, 2500) == "2499 of 2500 (99.9%)"
    assert report.fraction(0, 0) == "Not recorded"


def test_a_listed_page_counts_and_an_unlisted_page_is_named(
    report: ModuleType, tmp_path: Path
) -> None:
    listed = _initiative(tmp_path / "a", "ini-00000001")
    row = report.source_coverage_row(listed, report.load_units(listed))
    assert row.result == "3 of 3 (100.0%)" and row.status == "Met"
    unlisted = _initiative(tmp_path / "b", "ini-00000002", listed=False)
    row = report.source_coverage_row(unlisted, report.load_units(unlisted))
    assert row.result == "2 of 3 (66.6%)" and row.status == "Not met"
    assert row.shortfall == ["S1/p3: no unit and no reason on record"]


def test_a_unit_without_a_field_is_listed_and_the_row_is_partly(
    report: ModuleType, tmp_path: Path
) -> None:
    folder = _initiative(tmp_path, "ini-00000001")
    broken = _unit("EU-0003", "2")
    del broken["provenance"]
    _write(folder / "units" / "evidence_unit.json", [_unit("EU-0001", "1"), broken])
    row = report.transparency_row(report.load_units(folder))
    assert row.result == "1 of 2 (50.0%)"
    assert row.status == "Partly"
    assert "EU-0003" in row.shortfall[0] and "provenance (1)" in row.shortfall[0]


def test_the_three_accuracy_rows_stay_not_recorded_without_a_reviewer(
    report: ModuleType, tmp_path: Path
) -> None:
    folder = _initiative(tmp_path, "ini-00000001")
    units = report.load_units(folder)
    runs = report.load_runs(folder)
    rows = [
        report.sample_accuracy_row(units, runs),
        report.requirement_precision_row(units, runs),
        report.fitgap_row(units, folder, runs),
    ]
    for row in rows:
        assert row.result == "Not recorded" and row.status == "Not recorded"
    assert "SCRIPT CHECK, NOT ACCURACY" in rows[0].measures[-1]
    assert "3 of 4" in rows[0].measures[-1]


def test_a_requirement_is_sourced_only_when_its_link_resolves(
    report: ModuleType, tmp_path: Path
) -> None:
    folder = _initiative(tmp_path, "ini-00000001")
    requirements = [
        _unit("REQ-001", "1", links=[{"id": "EU-0001", "kind": "rule"}]),
        _unit("REQ-002", "1", links=[{"id": "NOT-THERE", "kind": "rule"}]),
    ]
    _write(folder / "units" / "requirement.json", requirements)
    row = report.requirement_precision_row(report.load_units(folder), report.load_runs(folder))
    assert row.measures[0].endswith("1 of 2 (50.0%)")
    assert row.shortfall == ["REQ-002: no source, location or link to a stored unit"]


def test_the_reference_initiative_is_listed_and_not_scored(
    report: ModuleType, tmp_path: Path, quick_spec: None
) -> None:
    _initiative(tmp_path, "ini-00000001", reference=True)
    _initiative(tmp_path, "ini-00000002")
    out = tmp_path / "out"
    old = sys.argv
    sys.argv = ["acceptance_report.py", "--data-dir", str(tmp_path), "--out-dir", str(out)]
    try:
        assert report.main() == 0
    finally:
        sys.argv = old
    text = (out / "acceptance-report.md").read_text(encoding="utf-8")
    assert "ini-00000001`: Reference run" in text
    assert "## ini-00000002: Synthetic (Live" in text
    assert "## ini-00000001:" not in text


def test_no_document_text_reaches_any_file_the_report_writes(
    report: ModuleType, tmp_path: Path, quick_spec: None
) -> None:
    _initiative(tmp_path, "ini-00000002")
    out = tmp_path / "out"
    old = sys.argv
    sys.argv = ["acceptance_report.py", "--data-dir", str(tmp_path), "--out-dir", str(out)]
    try:
        assert report.main() == 0
    finally:
        sys.argv = old
    written = [p for p in out.rglob("*") if p.is_file()]
    assert len(written) >= 8  # report, manifest, six evidence files
    for path in written:
        assert PLANTED not in path.read_text(encoding="utf-8"), path.name


def test_the_manifest_names_the_files_it_read_with_their_hashes(
    report: ModuleType, tmp_path: Path, quick_spec: None
) -> None:
    folder = _initiative(tmp_path, "ini-00000002")
    out = tmp_path / "out"
    old = sys.argv
    sys.argv = ["acceptance_report.py", "--data-dir", str(tmp_path), "--out-dir", str(out)]
    try:
        assert report.main() == 0
    finally:
        sys.argv = old
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    hashes = {entry["file"].rsplit("/", 1)[-1]: entry["sha256"] for entry in manifest["files_read"]}
    assert hashes["evidence_unit.json"] == report.sha256_of(folder / "units" / "evidence_unit.json")
    assert manifest["tests_run"] is None
