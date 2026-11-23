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


def test_the_accuracy_rows_stay_not_recorded_when_there_is_nothing_to_check(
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
    assert "SCRIPT CHECK AT GENERATION" in rows[0].measures[-1]
    assert "3 of 4" in rows[0].measures[-1]


def _checked_world() -> tuple[dict[str, list[dict[str, Any]]], dict[Any, str], dict[Any, str]]:
    """Source page S1 p1 and target page T1 p1; a safety-critical rule whose quote is on the page,
    a rule whose quote is not, a requirement for each, and a fit-gap line citing the target."""
    texts = {
        ("S1", "1"): "The operator must sign the permit before work starts today.",
        ("T1", "1"): "The tool cannot attach damage reports to a loan record.",
    }
    modes = {("S1", "1"): "text", ("T1", "1"): "text"}
    quote = "must sign the permit before work starts"
    rule_ok = _unit(
        "BR-1",
        "1",
        excerpt=quote,
        label="Sign permit",
        unit_ids=["EU-1"],
        actors=[],
        must_have={"criteria": ["safety_critical"]},
    )
    rule_bad = _unit(
        "BR-2",
        "1",
        excerpt="a sentence that is nowhere on this page",
        unit_ids=["EU-1"],
        actors=[],
        must_have={"criteria": []},
    )
    rejected = _unit(
        "EU-9", "1", excerpt="also nowhere on this page at all", verification="rejected"
    )
    fit = {
        "disposition": "Standard Fit",
        "gap_type": "None",
        "target_unit_ids": ["TU-1"],
        "trigger_words": ["damage reports"],
        "question_to_ask": None,
        "search_partial": False,
    }
    statement = "The process requires that the permit is signed before work starts."

    def req(rid: str, rule: str) -> dict[str, Any]:
        return _unit(
            rid,
            "1",
            links=[{"id": rule, "kind": "rule"}],
            needed={"text": statement},
            fit_gap=dict(fit),
        )

    units = {
        "evidence_unit": [_unit("EU-1", "1", excerpt=quote), rejected],
        "rule": [rule_ok, rule_bad],
        "target_unit": [
            _unit(
                "TU-1", "1", source_id="T1", excerpt="cannot attach damage reports to a loan record"
            )
        ],
        "requirement": [req("REQ-1", "BR-1"), req("REQ-2", "BR-2"), req("REQ-3", "BR-MISSING")],
    }
    return units, texts, modes


def test_a_quote_is_proven_only_when_it_is_on_its_cited_page(report: ModuleType) -> None:
    units, texts, modes = _checked_world()
    ground = report.acceptance_checks.grounding(units, texts, modes)
    rules = ground["by_kind"]["rule"]
    assert (rules["checked"], rules["grounded"], rules["not_found"]) == (2, 1, 1)
    assert rules["unproven_ids"] == ["BR-2"]
    evidence = ground["by_kind"]["evidence_unit"]
    assert evidence["rejected_by_verifiers"] == 1 and evidence["checked"] == 1
    assert report.acceptance_checks.safety_critical(units["rule"]) == ["BR-1"]


def test_sample_accuracy_is_an_automated_check_and_lists_what_it_could_not_prove(
    report: ModuleType, tmp_path: Path
) -> None:
    units, texts, modes = _checked_world()
    ground = report.acceptance_checks.grounding(units, texts, modes)
    row = report.sample_accuracy_row(units, [], ground)
    assert "safety-critical 1 of 1" in row.result
    assert row.status == "Partly (automated check)"
    assert any("BR-2" in item for item in row.shortfall)
    assert "not that it was read correctly" in row.basis


def test_a_requirement_passes_only_when_every_stored_check_holds(report: ModuleType) -> None:
    units, texts, modes = _checked_world()
    ground = report.acceptance_checks.grounding(units, texts, modes)
    chain = report.acceptance_checks.requirement_chain(units, ground)
    assert chain["requirements"] == 3 and chain["passed_every_check"] == 1
    assert set(chain["failed"]) == {"REQ-2", "REQ-3"}
    assert any("quote" in why for why in chain["failed"]["REQ-2"])
    assert any("trace" in why for why in chain["failed"]["REQ-3"])


def test_a_handful_of_requirements_is_not_reported_as_a_rate(report: ModuleType) -> None:
    units, texts, modes = _checked_world()
    ground = report.acceptance_checks.grounding(units, texts, modes)
    chain = report.acceptance_checks.requirement_chain(units, ground)
    row = report.requirement_precision_row(units, [], chain)  # 3 requirements, under 29
    assert row.result.startswith("Not recorded (1 of 3 requirements passed")
    assert row.status == "Not recorded"
    assert row.shortfall  # the failures are still listed by ID


def test_only_the_newest_run_with_requirements_is_scored_unless_all_runs_is_given(
    report: ModuleType, tmp_path: Path, quick_spec: None
) -> None:
    older = _initiative(tmp_path, "ini-00000002")
    newer = _initiative(tmp_path, "ini-00000003")
    newer_meta = json.loads((newer / "initiative.json").read_text(encoding="utf-8"))
    newer_meta["created_at"] = "2026-11-25T00:00:00Z"
    _write(newer / "initiative.json", newer_meta)
    _write(newer / "units" / "requirement.json", [_unit("REQ-001", "1")])
    assert older.exists()
    for extra, scored in (
        ([], ["ini-00000003"]),
        (["--all-runs"], ["ini-00000002", "ini-00000003"]),
    ):
        out = tmp_path / ("out" + "".join(extra))
        old = sys.argv
        sys.argv = [
            "acceptance_report.py",
            "--data-dir",
            str(tmp_path),
            "--out-dir",
            str(out),
            *extra,
        ]
        try:
            assert report.main() == 0
        finally:
            sys.argv = old
        text = (out / "acceptance-report.md").read_text(encoding="utf-8")
        for name in ("ini-00000002", "ini-00000003"):
            assert (f"## {name}: " in text) == (name in scored)
        assert (out / "rfp-table-ini-00000003.md").is_file()


def test_the_reviewer_sample_is_the_zero_failure_size(report: ModuleType) -> None:
    assert report.reviewer_sample_size() == 29
    assert report.reviewer_sample_size(0.95, 0.95) == 59


def test_the_rfp_table_has_the_evidence_column_and_no_document_text(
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
    text = (out / "rfp-table-ini-00000002.md").read_text(encoding="utf-8")
    assert (
        "| Criterion | BASF target | Result | Status | How it was measured | Evidence file |"
        in text
    )
    for _key, name, *_rest in report.TARGETS:
        assert f"| {name} |" in text
    assert PLANTED not in text
    assert folder.name in text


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
