"""The acceptance evidence report (M9 addition, report only; change request 2026-11-24).

Six criteria, each with a BASF target, a Result, a Status and the proof the result was counted from.
The targets are copied from the table Nethaji pasted in chat on 24 Nov 2026 [F]; no spec states
them. Every figure is counted here from stored files; nothing is typed in, nothing is estimated and
no model is called. A figure the proof cannot support reads "Not recorded", never 0 or a dash.

What is read: initiative records and units, run records, the call log, the prompts' test files, the
spec and test files. What is written: counts, IDs, page keys and file names. Never document text.

Status (assumption A5 of the change request, none of it a band BASF gave):
  Met           at or above the target.
  Partly        below the target, and every shortfall is listed by ID with a reason.
  Not met       below the target, with a shortfall that has no listed reason.
  Not recorded  the proof does not exist yet (for example no reviewer has read a sample).

Usage (repo root):
  .venv\\Scripts\\python.exe scripts\\eval\\acceptance_report.py [--data-dir DIR] [--out-dir DIR]
      [--docs-copy FILE] [--run-tests]
With --run-tests the verifier, planted-fault and ledger tests are run once and their summary line is
kept in the manifest as proof they passed on this commit. Nothing is changed in the data folder.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import acceptance_checks  # noqa: E402
import coverage_report  # noqa: E402
from acceptance_checks import safety_critical  # noqa: E402

from app import config  # noqa: E402
from app.config import ConfigError, configured_data_dir  # noqa: E402

NOT_RECORDED = "Not recorded"

# The BASF table, as Nethaji pasted it [F]: row key, name, target as printed, target as a number.
TARGETS: tuple[tuple[str, str, str, float | None], ...] = (
    ("source_coverage", "Source coverage", "100% covered or listed", 100.0),
    ("sample_accuracy", "Sample accuracy", ">=90%; 100% safety-critical", 90.0),
    ("requirement_precision", "Requirement precision", ">=90% accurate, sourced", 90.0),
    ("fitgap_quality", "Fit-gap quality", ">=90% reviewer agreement", 90.0),
    ("traceability", "Traceability", "100% Must-Haves to tests", 100.0),
    ("transparency", "Transparency", "100% flagged", 100.0),
)

# The six fields every unit carries (non-negotiable 2); each is accepted under these stored names.
UNIT_FIELDS: dict[str, tuple[str, ...]] = {
    "source ID": ("source_id", "sources"),
    "location": ("location",),
    "basis": ("basis",),
    "confidence": ("confidence",),
    "provenance": ("provenance",),
    "verification status": ("verification",),
}

# Evidence files and folders for each row, repo-relative, glob allowed. Only those that exist are
# printed, so a reference never points at nothing.
ROW_EVIDENCE: dict[str, tuple[str, ...]] = {
    "source_coverage": (
        "docs/checks/M5-synthetic-evaluation.md",
        "docs/checks/M9-rehearsal-record.md",
        "tests/backend/test_*coverage*.py",
        "backend/ai/verifiers/coverage.py",
    ),
    "sample_accuracy": (
        "docs/checks/M5-synthetic-evaluation.md",
        "tests/backend/test_verifiers_*.py",
        "tests/backend/test_eval_discover_synthetic.py",
        "data/reports/rules-prompt-compare-*.json",
        "data/reports/m5-r4-coverage.json",
    ),
    "requirement_precision": (
        "prompts/p10.draft_requirements/v*/tests/*.json",
        "tests/backend/test_design*.py",
        "tests/backend/test_verifiers_*.py",
    ),
    "fitgap_quality": (
        "prompts/p10.classify_fit_gap/v*/tests/*.json",
        "tests/backend/test_design*.py",
        "backend/ai/verifiers/design_fitgap.py",
    ),
    "traceability": (
        "docs/checks/M9-requirements-coverage.md",
        "scripts/eval/coverage_report.py",
        "docs/specs/*.md",
    ),
    "transparency": (
        "docs/checks/M9-rehearsal-record.md",
        "data/reports/trace-ledger-latest.json",
        "tests/backend/test_trace_ledger.py",
    ),
}

TEST_FILES_FOR_PROOF = (
    "tests/backend/test_trace_ledger.py",
    "tests/backend/test_eval_discover_synthetic.py",
)
TEST_GLOBS_FOR_PROOF = ("tests/backend/test_verifiers_*.py",)


@dataclass
class Row:
    key: str
    name: str
    target_text: str
    target_pct: float | None
    result: str = NOT_RECORDED
    status: str = NOT_RECORDED
    basis: str = ""
    measures: list[str] = field(default_factory=list)
    shortfall: list[str] = field(default_factory=list)
    detail: dict[str, Any] = field(default_factory=dict)
    evidence: list[str] = field(default_factory=list)


# --- small helpers -----------------------------------------------------------------------------


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rel(path: Path) -> str:
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def floor_pct(numerator: int, denominator: int) -> float | None:
    """A percentage cut (never rounded up) to one decimal, so 99.96 never prints as 100.0."""
    if denominator <= 0:
        return None
    return int(1000 * numerator / denominator) / 10


def fraction(numerator: int, denominator: int) -> str:
    share = floor_pct(numerator, denominator)
    if share is None:
        return NOT_RECORDED
    return f"{numerator} of {denominator} ({share:.1f}%)"


def status_for(
    share: float | None, target: float | None, shortfall_total: int, shortfall_listed: int
) -> str:
    """A5 of the change request: Met, Partly, Not met, Not recorded."""
    if share is None or target is None:
        return NOT_RECORDED
    if share >= target:
        return "Met"
    if shortfall_total > 0 and shortfall_listed == shortfall_total:
        return "Partly"
    return "Not met"


def write_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(text, encoding="utf-8", newline="\n")
    temp.replace(path)


def existing(patterns: tuple[str, ...], collapse_over: int | None = None) -> list[str]:
    """Repo-relative files that exist. A pattern that matches more than `collapse_over` files is
    printed once with its count; the manifest keeps the full list."""
    found: set[str] = set()
    for pattern in patterns:
        matches = sorted(rel(p) for p in ROOT.glob(pattern) if p.is_file())
        if collapse_over is not None and len(matches) > collapse_over:
            found.add(f"{pattern} ({len(matches)} files)")
        else:
            found.update(matches)
    return sorted(found)


# --- reading one initiative --------------------------------------------------------------------


def load_units(folder: Path) -> dict[str, list[dict[str, Any]]]:
    units: dict[str, list[dict[str, Any]]] = {}
    for path in sorted((folder / "units").glob("*.json")):
        raw = read_json(path)
        if isinstance(raw, list) and all(isinstance(item, dict) for item in raw):
            units[path.stem] = raw
    return units


def load_runs(folder: Path) -> list[dict[str, Any]]:
    return [read_json(p) for p in sorted((folder / "runs").glob("run-*/run.json"))]


def optional_json(path: Path) -> Any:
    return read_json(path) if path.is_file() else None


def newest_with_requirements(data_dir: Path) -> str | None:
    """The newest live initiative that has requirements: the run with a meaningful record set."""
    best: tuple[str, str] | None = None
    for folder in (data_dir / "initiatives").glob("ini-*"):
        found = classify(folder)
        if found is None or found[0] != "live":
            continue
        raw = optional_json(folder / "units" / "requirement.json")
        if isinstance(raw, list) and raw:
            stamp = str(found[1].get("created_at", ""))
            if best is None or stamp > best[0]:
                best = (stamp, folder.name)
    return best[1] if best else None


def classify(folder: Path) -> tuple[str, dict[str, Any]] | None:
    meta = optional_json(folder / "initiative.json")
    if not isinstance(meta, dict):
        return None
    if meta.get("reference"):
        return "reference", meta
    if meta.get("synthetic"):
        return "synthetic", meta
    return "live", meta


def has_value(unit: dict[str, Any], names: tuple[str, ...]) -> bool:
    for name in names:
        value = unit.get(name)
        if isinstance(value, str) and value.strip():
            return True
        if isinstance(value, list) and value:
            return True
    return False


# --- the six rows ------------------------------------------------------------------------------


def run_checks(
    runs: list[dict[str, Any]], pipelines: tuple[str, ...] | None = None
) -> dict[str, Any]:
    """What the verifiers said, summed from the run records (AIS-08). Script checks only."""
    chosen = [
        r
        for r in runs
        if r.get("mode") == "live" and (pipelines is None or r.get("pipeline") in pipelines)
    ]
    counts = {
        k: sum((r.get("counts") or {}).get(k) or 0 for r in chosen)
        for k in (
            "proposed",
            "verified",
            "rejected",
        )
    }
    rules = Counter(rej.get("verifier", "?") for r in chosen for rej in r.get("rejections", []))
    return {
        "runs": len(chosen),
        "run_ids": [r["run_id"] for r in chosen],
        **counts,
        "rejections_by_verifier": dict(sorted(rules.items())),
    }


def _find_key(node: Any, name: str) -> list[Any]:
    found: list[Any] = []
    if isinstance(node, dict):
        for key, value in node.items():
            if key == name and isinstance(value, list):
                found.extend(value)
            else:
                found.extend(_find_key(value, name))
    elif isinstance(node, list):
        for item in node:
            found.extend(_find_key(item, name))
    return found


def listed_pages(folder: Path) -> dict[tuple[str, str], str]:
    """Pages that gave no unit and say why: the `no_content_locations` a run stored (the list the
    coverage verifier is given, `coverage_pages_accounted`), and a page the reading stage marked
    as having no process content. Only the run and the page are kept, never the reason's words."""
    listed: dict[tuple[str, str], str] = {}
    for path in sorted((folder / "runs").glob("run-*/result.json")):
        for item in _find_key(read_json(path), "no_content_locations"):
            match = re.fullmatch(r"p\.\s*(\d+)", str(item.get("location", "")).strip())
            if match and str(item.get("reason", "")).strip() and item.get("source_id"):
                listed.setdefault(
                    (item["source_id"], match.group(1)), f"reason stored by {path.parent.name}"
                )
    pages = (optional_json(folder / "records" / "page_text.json") or {}).get("pages", {})
    for source, by_page in pages.items():
        for number, page in by_page.items():
            if page.get("no_process_content"):
                listed.setdefault((source, str(number)), "read stage: no process content")
    return listed


def source_coverage_row(folder: Path, units: dict[str, list[dict[str, Any]]]) -> Row:
    row = Row(*TARGETS[0])
    pages: dict[str, list[dict[str, Any]]] = {}
    for name in ("pages.json", "target_pages.json"):
        raw = optional_json(folder / "records" / name)
        if isinstance(raw, dict):
            pages.update(raw.get("pages", {}))
    with_unit = {
        (u["source_id"], str(u["page"]))
        for kind in ("evidence_unit", "target_unit")
        for u in units.get(kind, [])
        if u.get("source_id") and u.get("page") is not None
    }
    reasons = listed_pages(folder)
    total = covered = listed = 0
    per_source: dict[str, dict[str, Any]] = {}
    for source in sorted(pages):
        counts = Counter(p.get("kind") for p in pages[source])
        gap: list[str] = []
        got_unit = got_listed = 0
        for page in pages[source]:
            key = (source, str(page["page_no"]))
            if key in with_unit:
                got_unit += 1
            elif page.get("kind") == "unreadable" or key in reasons:
                got_listed += 1
            else:
                gap.append(f"{source}/p{page['page_no']}")
        per_source[source] = {
            "pages": len(pages[source]),
            "by_kind": dict(sorted(counts.items())),
            "with_unit": got_unit,
            "listed_with_reason": got_listed,
            "no_unit_no_reason": gap,
        }
        total += len(pages[source])
        covered += got_unit
        listed += got_listed
        row.shortfall.extend(f"{g}: no unit and no reason on record" for g in gap)
    accounted = covered + listed
    row.detail = {"per_source": per_source, "pages": total, "with_unit": covered, "listed": listed}
    if total:
        share = floor_pct(accounted, total)
        row.result = fraction(accounted, total)
        row.status = status_for(share, row.target_pct, len(row.shortfall), 0)
        row.basis = (
            "Pages with at least one stored unit, or listed with a reason in a run result or by "
            "the reading stage, over all pages of all sources and target documents (A1). A page "
            "with neither is named below; it may be blank, but the record does not say so."
        )
        row.measures.append(f"Pages with a unit: {covered}; listed with a reason: {listed}")
    return row


AUTO = " (automated check)"
# The checks of `requirement_chain` that belong to the requirement itself; any other prefix is a
# fit-gap verifier.
REQUIREMENT_PREFIXES = ("trace", "quote", "needed", "statement_words_trace_to_rules", "fit-gap")


def reviewer_sample_size(floor: float = 0.9, confidence: float = 0.95) -> int:
    """Lines a reviewer must read, with none disagreeing, to show agreement of at least `floor` at
    `confidence` (the zero-failure rule: the smallest n with floor ** n <= 1 - confidence)."""
    n = 1
    while floor**n > 1 - confidence:
        n += 1
    return n


def sample_accuracy_row(
    units: dict[str, list[dict[str, Any]]],
    runs: list[dict[str, Any]],
    ground: dict[str, Any] | None = None,
) -> Row:
    """Quotes found on their cited pages, by the product's own quote verifier, re-run on the stored
    page text. Requirement units are left out: they repeat their rule's quote and are scored in
    Requirement precision."""
    row = Row(*TARGETS[1])
    states: Counter[str] = Counter()
    for kind_units in units.values():
        states.update(str(u.get("review", "not_reviewed")) for u in kind_units)
    total = sum(states.values())
    reviewed = total - states.get("not_reviewed", 0)
    safety = safety_critical(units.get("rule", []))
    checks = run_checks(runs)
    kinds = {k: v for k, v in (ground or {}).get("by_kind", {}).items() if k != "requirement"}
    checked = sum(v["checked"] for v in kinds.values())
    grounded = sum(v["grounded"] for v in kinds.values())
    status_by_id = (ground or {}).get("unit_status", {})
    safety_ok = [i for i in safety if status_by_id.get(i) in ("exact", "by_words")]
    row.basis = (
        "Each stored quote is looked for on the page it cites, with the product's own quote "
        "verifier, on the page text the product kept. It shows a quote is not invented, not that "
        "it was read correctly; no reviewer has read a sample, so no reviewed accuracy exists."
    )
    if checked:
        share = floor_pct(grounded, checked)
        unproven = sorted(i for v in kinds.values() for i in v["unproven_ids"])
        row.result = (
            f"{fraction(grounded, checked)}; safety-critical {len(safety_ok)} of {len(safety)}"
        )
        met = share is not None and share >= (row.target_pct or 0) and len(safety_ok) == len(safety)
        row.status = ("Met" if met else status_for(0.0, 100.0, len(unproven), len(unproven))) + AUTO
        row.shortfall = [
            f"{kind} {i}: quote not proven on its cited page"
            for kind, v in sorted(kinds.items())
            for i in v["unproven_ids"]
        ]
        image_checked = sum(v["checked_by_page_mode"].get("vision", 0) for v in kinds.values())
        pending = sum(
            1
            for kind_units in units.values()
            for u in kind_units
            if u.get("verification") == "vision_spot_check_pending"
        )
        rejected = sum(v["rejected_by_verifiers"] for v in kinds.values())
        row.measures += [
            "Per kind, quotes proven of checked: "
            + ", ".join(f"{k} {v['grounded']}/{v['checked']}" for k, v in sorted(kinds.items())),
            f"Units the product's verifiers had already rejected, left out: {rejected}",
            f"Checked on image-read pages: {image_checked}. There the quote matches the model's "
            f"transcription of the image, not the image itself; {pending} units still await the "
            "image spot check",
        ]
        row.detail["by_kind"] = kinds
        row.detail["unproven_ids"] = unproven
    row.measures += [
        f"Units a person has reviewed: {fraction(reviewed, total)}; states: "
        + ", ".join(f"{k} {v}" for k, v in sorted(states.items())),
        f"Safety-critical rule units (A2): {len(safety)}; quotes proven: {len(safety_ok)}",
        f"SCRIPT CHECK AT GENERATION: the verifiers passed {checks['verified']} of "
        f"{checks['proposed']} proposed units across {checks['runs']} live runs and rejected "
        f"{checks['rejected']}. These totals add every live run, earlier prompt versions and "
        "retries included",
    ]
    row.detail.update(
        {
            "review_states": dict(sorted(states.items())),
            "safety_critical_rules": safety,
            "safety_critical_quote_proven": safety_ok,
            "verifier_run_checks": checks,
            "reviewer_sample_needed": reviewer_sample_size(),
        }
    )
    return row


def requirement_precision_row(
    units: dict[str, list[dict[str, Any]]],
    runs: list[dict[str, Any]],
    chain: dict[str, Any] | None = None,
) -> Row:
    """A requirement passes when it is traced to a stored rule and its evidence, the rule's quote is
    on its cited page, the restated statement adds no number or name, and its fit-gap line passes
    the fit-gap verifiers. See `acceptance_checks.requirement_chain`."""
    row = Row(*TARGETS[2])
    requirements = units.get("requirement", [])
    provenance = Counter(str(r.get("provenance")) for r in requirements)
    checks = run_checks(runs, ("P-10",))
    row.basis = (
        "A requirement passes only if every stored check holds, from its source page to its "
        "fit-gap line (spec 06, DSV-21 and DSV-22 verifiers, re-run on stored data). It shows the "
        "requirement is sourced and consistent with its rule and the target, not that a reviewer "
        "agrees with the wording."
    )
    if chain and chain["requirements"]:
        total, passed = chain["requirements"], chain["passed_every_check"]
        share = floor_pct(passed, total)
        failed = chain["failed"]
        row.result = fraction(passed, total)
        row.status = status_for(share, row.target_pct, len(failed), len(failed)) + AUTO
        if total < reviewer_sample_size():
            # Too few to read as a rate: even with no failure, fewer than this many cannot show
            # 90% at 95% confidence. The counts stay; the status does not claim a result.
            row.result = (
                f"Not recorded ({passed} of {total} requirements passed; too few for a rate)"
            )
            row.status = NOT_RECORDED
        row.shortfall = [f"{rid}: {'; '.join(why)}" for rid, why in failed.items()]
        by_check = Counter(w.split(":")[0] for why in failed.values() for w in why)
        fit_gap_failures = sum(
            1
            for why in failed.values()
            if any(w.split(":")[0] not in REQUIREMENT_PREFIXES for w in why)
        )
        row.measures += [
            f"Requirements that passed every check: {fraction(passed, total)}",
            "Failures by check: "
            + (", ".join(f"{k} {v}" for k, v in sorted(by_check.items())) or "none"),
            f"Fit-gap lines failing a fit-gap verifier: {fit_gap_failures} of {total}",
            "Alignment with the process map, not part of the pass: "
            + fraction(chain["on_a_page_with_a_process_step"], total)
            + " have their rule on a page that a process step also stands on. A rule on a page "
            "with no step (a definition, a form) is not wrong, so this is shown, not scored",
            "Dispositions: "
            + ", ".join(f"{k} {v}" for k, v in chain["dispositions"].items())
            + ". Not Evidenced means the target is silent: such a line cites nothing and carries "
            "a question, so it passes by that rule; only the other lines make a claim about the "
            "target",
        ]
        row.detail["chain"] = chain
    row.measures += [
        "Provenance of the requirements: "
        + (", ".join(f"{k} {v}" for k, v in sorted(provenance.items())) or "none stored"),
        f"SCRIPT CHECK AT GENERATION: verifiers on the P-10 runs passed {checks['verified']} of "
        f"{checks['proposed']} proposed and rejected {checks['rejected']}",
    ]
    row.detail.update({"requirements": len(requirements), "p10_checks": checks})
    return row


def fitgap_row(
    units: dict[str, list[dict[str, Any]]],
    folder: Path,
    runs: list[dict[str, Any]],
    chain: dict[str, Any] | None = None,
) -> Row:
    row = Row(*TARGETS[3])
    lines = [r for r in units.get("requirement", []) if (r.get("fit_gap") or {}).get("disposition")]
    dispositions = Counter(r["fit_gap"]["disposition"] for r in lines)
    verification = Counter(str(r["fit_gap"].get("verification")) for r in lines)
    state = optional_json(folder / "records" / "design_state.json") or {}
    sample = state.get("sample") or {}
    sample_ids = list(sample.get("line_ids", []))
    read_by_person = [r["id"] for r in lines if r["id"] in set(sample_ids) and r.get("reviewed_by")]
    checks = run_checks(runs, ("P-10",))
    needed = reviewer_sample_size()
    row.basis = (
        "Reviewer agreement is shown only after a reviewer has read the selected sample (DSV-23). "
        "None has, so it reads Not recorded."
    )
    row.measures = [
        f"Fit-gap lines with a recorded disposition: {len(lines)}"
        + "".join(f"; {k} {v}" for k, v in sorted(dispositions.items())),
        f"Sample selected for a reviewer: {len(sample_ids)} lines; read by a person: "
        f"{len(read_by_person)}",
        "Script verification of the lines: "
        + (", ".join(f"{k} {v}" for k, v in sorted(verification.items())) or "none stored"),
        f"To show agreement of at least 90% at 95% confidence, a reviewer needs to read {needed} "
        "lines with none disagreeing (zero-failure rule)"
        + ("; the sample selected is larger than that" if len(sample_ids) >= needed else ""),
    ]
    row.detail = {
        "lines": len(lines),
        "dispositions": dict(sorted(dispositions.items())),
        "sample_line_ids": sample_ids,
        "sample_rule_recorded": bool(sample.get("rule")),
        "read_by_person": read_by_person,
        "p10_checks": checks,
        "reviewer_sample_needed": needed,
    }
    return row


def spec_test_coverage() -> dict[str, Any]:
    """The coverage report's own measure, counted again from the spec and test files."""
    requirements, _stories = coverage_report.spec_ids()
    files = coverage_report.test_files()
    range_re = re.compile(r"\b([A-Z]{3})-(\d+)\s+(?:to|-|–)\s+(?:[A-Z]{3}-)?(\d+)\b")
    expanded: dict[Path, set[str]] = {}
    for path, text in files.items():
        names: set[str] = set()
        for match in range_re.finditer(text):
            low, high = int(match.group(2)), int(match.group(3))
            if 0 < high - low <= 60:
                names.update(f"{match.group(1)}-{n:02d}" for n in range(low, high + 1))
        expanded[path] = names
    untested: list[str] = []
    for req_id in requirements:
        patterns = [
            re.compile(rf"\b{re.escape(form)}\b") for form in coverage_report.numeric_forms(req_id)
        ]
        named = any(
            any(p.search(text) for p in patterns) or req_id in expanded[path]
            for path, text in files.items()
        )
        if not named:
            untested.append(req_id)
    return {
        "requirements": len(requirements),
        "named_by_a_test": len(requirements) - len(untested),
        "untested": sorted(untested),
        "test_files_read": len(files),
        "reasons": {
            i: coverage_report.REASONS[i] for i in untested if i in coverage_report.REASONS
        },
    }


def traceability_row(units: dict[str, list[dict[str, Any]]], spec: dict[str, Any]) -> Row:
    row = Row(*TARGETS[4])
    total, named = spec["requirements"], spec["named_by_a_test"]
    share = floor_pct(named, total)
    row.result = fraction(named, total)
    row.shortfall = [
        f"{i}: {spec['reasons'].get(i, 'no reason on record')}" for i in spec["untested"]
    ]
    listed = sum(1 for i in spec["untested"] if i in spec["reasons"])
    row.status = status_for(share, row.target_pct, len(spec["untested"]), listed)
    row.basis = (
        "Spec requirements named by at least one test file (A3). A test naming an ID shows a test "
        "is aimed at it, not that it is enough. The product keeps no test record to link a "
        "Must-Have to."
    )
    every_id = {u["id"] for kind_units in units.values() for u in kind_units if "id" in u}
    rules = units.get("rule", [])
    musts = [u for u in rules if (u.get("must_have") or {}).get("criteria")]
    confirmed = [u for u in musts if (u.get("must_have") or {}).get("status") != "proposed"]
    requirements = units.get("requirement", [])
    linked = [
        r for r in requirements if any(link.get("id") in every_id for link in r.get("links", []))
    ]
    row.measures = [
        f"Other reading, not used for the Status: rules with a Must-Have criterion proposed: "
        f"{len(musts)}; confirmed by a person: {len(confirmed)}",
        "Requirements linked back to a stored rule unit: "
        f"{fraction(len(linked), len(requirements))}",
    ]
    row.detail = {
        "spec": spec,
        "must_have_rules_proposed": len(musts),
        "must_have_rules_confirmed": len(confirmed),
        "requirements_linked_back": len(linked),
        "requirements": len(requirements),
    }
    return row


def transparency_row(units: dict[str, list[dict[str, Any]]]) -> Row:
    row = Row(*TARGETS[5])
    total = complete = 0
    by_kind: dict[str, dict[str, Any]] = {}
    for kind, kind_units in sorted(units.items()):
        missing: dict[str, list[str]] = {}
        good = 0
        for unit in kind_units:
            lacking = [name for name, keys in UNIT_FIELDS.items() if not has_value(unit, keys)]
            if lacking:
                missing[unit.get("id", "?")] = lacking
            else:
                good += 1
        by_kind[kind] = {"units": len(kind_units), "complete": good, "incomplete": len(missing)}
        total += len(kind_units)
        complete += good
        if missing:
            fields = Counter(f for lacking in missing.values() for f in lacking)
            sample_ids = sorted(missing)[:5]
            row.shortfall.append(
                f"{kind}: {len(missing)} of {len(kind_units)} units lack "
                + ", ".join(f"{f} ({n})" for f, n in sorted(fields.items()))
                + f"; for example {', '.join(sample_ids)}"
            )
    row.result = fraction(complete, total)
    row.status = status_for(
        floor_pct(complete, total), row.target_pct, len(row.shortfall), len(row.shortfall)
    )
    row.basis = (
        "Units carrying all six unit-model fields (A4): source ID, location, basis, confidence, "
        "provenance and verification status."
    )
    row.measures = [
        "Per kind, complete of all: "
        + ", ".join(f"{k} {v['complete']}/{v['units']}" for k, v in by_kind.items())
    ]
    row.detail = {"by_kind": by_kind, "units": total, "complete": complete}
    return row


# --- logs, prompt tests, evidence files --------------------------------------------------------


def call_log_summary(data_dir: Path) -> dict[str, Any]:
    path = data_dir / "logs" / "llm_calls.jsonl"
    if not path.is_file():
        return {"present": False}
    calls = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    stamps = sorted(c["timestamp"] for c in calls if c.get("timestamp"))

    def never_recorded(field_name: str) -> int:
        return sum(1 for c in calls if c.get(field_name) in (None, NOT_RECORDED))

    return {
        "present": True,
        "file": "data/logs/llm_calls.jsonl",
        "sha256": sha256_of(path),
        "calls": len(calls),
        "status": dict(sorted(Counter(c.get("status") for c in calls).items())),
        "error_types": dict(
            sorted(Counter(c["error_type"] for c in calls if c.get("status") == "error").items())
        ),
        "with_request_id": sum(1 for c in calls if c.get("request_id") not in (None, NOT_RECORDED)),
        "with_input_and_output_hash": sum(
            1 for c in calls if c.get("input_hash") and c.get("output_hash")
        ),
        "cost_not_recorded": never_recorded("cost"),
        "training_use_blocked_not_confirmed": never_recorded("training_use_blocked_confirmed"),
        "first": stamps[0] if stamps else None,
        "last": stamps[-1] if stamps else None,
        "prompts": dict(sorted(Counter(c.get("prompt_id") for c in calls).items())),
    }


def prompt_tests() -> list[dict[str, Any]]:
    """Each active prompt's own cases and planted faults. This project has no separate rubric file;
    the expectations in `cases.json` and the mutations in `planted_faults.json` take that place."""
    registry = read_json(ROOT / "prompts" / "registry.json")
    found: list[dict[str, Any]] = []
    for prompt_id, version in sorted(registry.get("active", {}).items()):
        tests = ROOT / "prompts" / prompt_id / f"v{version}" / "tests"
        entry: dict[str, Any] = {"prompt": prompt_id, "version": version}
        cases = optional_json(tests / "cases.json")
        faults = optional_json(tests / "planted_faults.json")
        entry["cases"] = (
            len(cases["cases"]) if isinstance(cases, dict) and "cases" in cases else None
        )
        entry["planted_faults"] = (
            len(faults["faults"]) if isinstance(faults, dict) and "faults" in faults else None
        )
        entry["cases_file"] = (
            rel(tests / "cases.json") if (tests / "cases.json").is_file() else None
        )
        entry["faults_file"] = (
            rel(tests / "planted_faults.json")
            if (tests / "planted_faults.json").is_file()
            else None
        )
        found.append(entry)
    return found


def run_proof_tests() -> dict[str, Any]:
    targets = [f for f in TEST_FILES_FOR_PROOF if (ROOT / f).is_file()]
    for pattern in TEST_GLOBS_FOR_PROOF:
        targets.extend(rel(p) for p in sorted(ROOT.glob(pattern)))
    command = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *targets]
    done = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=False)
    lines = [line for line in done.stdout.splitlines() if line.strip()]
    summary = next((line for line in reversed(lines) if " passed" in line or " failed" in line), "")
    failed = sorted(
        line.removeprefix("FAILED ").split(" - ")[0].strip()
        for line in lines
        if line.startswith("FAILED ")
    )
    return {
        "command": "python -m pytest -q " + " ".join(targets),
        "exit_code": done.returncode,
        "summary": summary,
        "failed_tests": failed,
        "files": targets,
    }


def file_proof(folder: Path) -> list[dict[str, Any]]:
    proof: list[dict[str, Any]] = []
    for path in sorted(folder.rglob("*.json")):
        if "backup" in path.parts or path.name.endswith(".before-steps-v2"):
            continue
        proof.append({"file": rel(path), "sha256": sha256_of(path), "bytes": path.stat().st_size})
    return proof


# --- writing the report ------------------------------------------------------------------------


def initiative_rows(folder: Path, spec: dict[str, Any]) -> list[Row]:
    units = load_units(folder)
    runs = load_runs(folder)
    texts, modes = acceptance_checks.page_texts(folder)
    ground = acceptance_checks.grounding(units, texts, modes)
    chain = acceptance_checks.requirement_chain(units, ground)
    rows = [
        source_coverage_row(folder, units),
        sample_accuracy_row(units, runs, ground),
        requirement_precision_row(units, runs, chain),
        fitgap_row(units, folder, runs, chain),
        traceability_row(units, spec),
        transparency_row(units),
    ]
    for row in rows:
        row.evidence = [
            f"{rel(folder)}/units and records (counted from the files)",
            f"{rel(folder)}/runs/run-*/run.json ({len(runs)} run records)",
            *existing(ROW_EVIDENCE[row.key], collapse_over=4),
        ]
        row.detail["evidence_files"] = existing(ROW_EVIDENCE[row.key])
    return rows


def table(rows: list[Row]) -> list[str]:
    out = ["| Criterion | BASF target | Result | Status |", "|---|---|---|---|"]
    out += [f"| {r.name} | {r.target_text} | {r.result} | **{r.status}** |" for r in rows]
    return out


# What the RFP table says about how each row was measured, and where its proof is. Paths are
# relative to the initiative folder unless they start with a repo folder name.
RFP_HOW: dict[str, str] = {
    "source_coverage": (
        "Pages with a stored unit, or listed with a reason, over all pages of the sources and the "
        "target document."
    ),
    "sample_accuracy": (
        "Every stored quote looked for on its cited page with the product's quote verifier "
        "(automated check; no reviewer has read a sample). Safety-critical rules held to 100%."
    ),
    "requirement_precision": (
        "Each requirement traced to its rule and evidence, its quote proven on the page, its "
        "restated statement checked for added facts, its fit-gap line re-verified (automated "
        "check; no reviewer has read the wording)."
    ),
    "fitgap_quality": (
        "Reviewer agreement on the selected sample. No reviewer has read it, so no figure exists."
    ),
    "traceability": (
        "Spec requirements named by at least one test file. The product keeps no Must-Have to "
        "test record, so this is the nearest measure."
    ),
    "transparency": (
        "Units carrying source ID, location, basis, confidence, provenance and verification status."
    ),
}
RFP_FILES: dict[str, tuple[str, ...]] = {
    "source_coverage": (
        "records/pages.json",
        "records/target_pages.json",
        "units/evidence_unit.json",
        "units/target_unit.json",
        "runs/run-*/result.json",
        "repo: backend/ai/verifiers/coverage.py",
    ),
    "sample_accuracy": (
        "records/page_text.json",
        "records/target_page_text.json",
        "units/*.json (quote, source, page)",
        "repo: backend/ai/verifiers/text.py",
        "repo: tests/backend/test_verifiers_text.py",
    ),
    "requirement_precision": (
        "units/requirement.json",
        "units/rule.json",
        "units/evidence_unit.json",
        "units/target_unit.json",
        "repo: backend/ai/verifiers/design_requirements.py",
        "repo: backend/ai/verifiers/design_fitgap.py",
    ),
    "fitgap_quality": (
        "units/requirement.json (fit_gap)",
        "records/design_state.json (sample)",
        "repo: prompts/p10.classify_fit_gap/v1/tests/",
    ),
    "traceability": (
        "repo: docs/checks/M9-requirements-coverage.md",
        "repo: scripts/eval/coverage_report.py",
        "repo: docs/specs/",
    ),
    "transparency": (
        "units/*.json",
        "runs/run-*/run.json",
        "logs/llm_calls.jsonl (data folder)",
    ),
}


def rfp_table(
    made: str, commit: str, ini_id: str, meta: dict[str, Any], rows: list[Row], folder: Path
) -> str:
    """The six-row table for the RFP: result, status, how it was measured, and where the proof is,
    with the items that fall short listed beneath it. Counts, IDs and file names only."""
    lines = [
        f"# {meta.get('name', 'unnamed')}: acceptance table ({ini_id})",
        "",
        f"Made {made} (UTC) from commit `{commit}`, from the files the product stored. No model "
        "was called and no figure was estimated or taken from another run. A status marked "
        "automated check means a script re-ran the product's own verifiers on the stored data; "
        "it is not agreement confirmed by a reviewer.",
        "",
        "| Criterion | BASF target | Result | Status | How it was measured | Evidence file |",
        "|---|---|---|---|---|---|",
    ]
    for row in rows:
        files = "<br>".join(
            f"`{f.removeprefix('repo: ')}`"
            if f.startswith("repo: ")
            else f"`{rel(folder)}/{f}`".replace(f"{rel(folder)}/logs/", "data/logs/")
            for f in RFP_FILES[row.key]
        )
        lines.append(
            f"| {row.name} | {row.target_text} | {row.result} | **{row.status}** | "
            f"{RFP_HOW[row.key]} | {files} |"
        )
    lines += ["", "## What the table does and does not show", ""]
    for row in rows:
        lines += [f"**{row.name}.** {row.basis}", ""]
        lines += [f"- {m}" for m in row.measures]
        lines.append("")
    lines += ["## Items that fall short, listed by ID", ""]
    listed = False
    for row in rows:
        if row.shortfall:
            listed = True
            lines += [f"**{row.name}** ({len(row.shortfall)})", ""]
            lines += [f"- {s}" for s in row.shortfall[:40]]
            if len(row.shortfall) > 40:
                lines.append(f"- and {len(row.shortfall) - 40} more in the evidence file")
            lines.append("")
    if not listed:
        lines += ["None.", ""]
    lines += ["## Source documents", ""]
    for name in ("sources.json", "target_sources.json"):
        for source in (optional_json(folder / "records" / name) or {}).get("sources", []):
            lines.append(
                f"- {source.get('id')} ({source.get('role', 'target')}): "
                f"{source.get('file_name')}, {source.get('pages')} pages, "
                f"SHA-256 `{str(source.get('sha256', ''))[:12]}`"
            )
    lines.append("")
    return "\n".join(lines)


def markdown(
    made: str,
    data_dir: Path,
    scored: list[tuple[str, dict[str, Any], list[Row]]],
    others: list[tuple[str, str]],
    log: dict[str, Any],
    prompts: list[dict[str, Any]],
    tests: dict[str, Any] | None,
    commit: str,
) -> str:
    lines = [
        "# A.D.A.P.T. acceptance evidence report",
        "",
        f"Made {made} (UTC) from commit `{commit}`. Counts, IDs, page keys and file names only; no "
        "document text. Nothing here was estimated and no model was called to make it. The targets "
        "are the six rows of the BASF table Nethaji pasted on 24 Nov 2026; they are the only "
        "targets used. Status rules and the assumptions behind each row are in "
        "`docs/change-requests/2026-11-24-acceptance-evidence-report.md`.",
        "",
        "**Read this first.** Sample accuracy and Requirement precision are automated checks: "
        "a script re-ran the product's own verifiers on the stored data. They show that content "
        "is sourced and consistent, not that a reviewer agrees with it, and their status says "
        "so. Fit-gap quality needs a reviewer to read the selected sample and reads Not "
        "recorded until then.",
        "",
    ]
    if len(scored) > 1:
        names = [f"{meta.get('name', 'unnamed')} (`{i}`)" for i, meta, _ in scored]
        lines += [
            "## Initiatives scored at a glance",
            "",
            "Newest first. Each is a separate analysis of the same documents. A column with no "
            "requirements has not been taken through Design. A column with fewer than "
            f"{reviewer_sample_size()} requirements reads Not recorded, because that few cannot "
            "be read as a rate.",
            "",
            "| Criterion | BASF target | " + " | ".join(names) + " |",
            "|---|---|" + "---|" * len(names),
        ]
        for index, (_key, name, target_text, _pct) in enumerate(TARGETS):
            cells = [f"{rows[index].result} **{rows[index].status}**" for _i, _m, rows in scored]
            lines.append(f"| {name} | {target_text} | " + " | ".join(cells) + " |")
        lines.append("")
    for ini_id, meta, rows in scored:
        lines += [
            f"## {ini_id}: {meta.get('name', 'unnamed')} "
            f"(Live, created {meta.get('created_at', '')[:10]})",
            "",
            *table(rows),
            "",
        ]
        for row in rows:
            lines += [f"### {row.name}: {row.result} ({row.status})", "", row.basis, ""]
            lines += [f"- {m}" for m in row.measures]
            if row.shortfall:
                lines += ["", "Shortfall, listed:"]
                lines += [f"- {s}" for s in row.shortfall[:25]]
                if len(row.shortfall) > 25:
                    lines.append(f"- and {len(row.shortfall) - 25} more in the evidence file")
            lines += ["", "Evidence:"]
            for item in row.evidence:
                path, _, note = item.partition(" (")
                lines.append(f"- `{path}`" + (f" ({note}" if note else ""))
            lines.append("")
    if others:
        lines += ["## Initiatives not scored", ""]
        lines += [f"- `{i}`: {why}" for i, why in others]
        lines.append("")
    lines += ["## The call log", ""]
    if log.get("present"):
        lines += [
            f"`{log['file']}`: **{log['calls']} calls**, {log['first']} to {log['last']}; "
            f"status {log['status']}; errors by type {log['error_types']}.",
            f"{log['with_input_and_output_hash']} calls carry an input and an output hash; "
            f"{log['with_request_id']} carry the API request ID. SHA-256 `{log['sha256'][:16]}` "
            "(full hash in the manifest).",
            f"**Observation:** cost is Not recorded on {log['cost_not_recorded']} calls and the "
            f"training-use confirmation is Not recorded on "
            f"{log['training_use_blocked_not_confirmed']} calls. Spec 02 section 4.5 lists both "
            "fields; the report does not count them as passed.",
        ]
    else:
        lines.append(f"No call log under `{rel(data_dir)}/logs`: {NOT_RECORDED}.")
    lines += [
        "",
        "## Prompt tests: the rubric equivalents",
        "",
        "This project has no separate rubric file. Each prompt's expected checks are in "
        "`tests/cases.json` and the faults a verifier must catch are in "
        "`tests/planted_faults.json`. "
        "Active versions per `prompts/registry.json`.",
        "",
        "| Prompt | Version | Cases | Planted faults | Files |",
        "|---|---|---|---|---|",
    ]
    for p in prompts:
        files = ", ".join(f"`{f}`" for f in (p["cases_file"], p["faults_file"]) if f) or "none"
        cases = NOT_RECORDED if p["cases"] is None else p["cases"]
        faults = NOT_RECORDED if p["planted_faults"] is None else p["planted_faults"]
        lines.append(f"| {p['prompt']} | v{p['version']} | {cases} | {faults} | {files} |")
    lines += ["", "## Existing evaluations and checks", ""]
    for path in existing(
        (
            "docs/checks/M5-synthetic-evaluation.md",
            "docs/checks/M9-requirements-coverage.md",
            "docs/checks/M9-rehearsal-record.md",
            "docs/checks/M9-scale-check.md",
            "docs/checks/M9-accessibility-check.md",
            "docs/checks/M9-state-matrix.md",
            "data/reports/trace-ledger-latest.json",
        )
    ):
        lines.append(f"- `{path}`")
    lines += [
        "",
        "The M5 evaluation is on synthetic documents and says in its own text that nothing in it "
        "is validated; it shows how the verifiers behaved, not how accurate the model is.",
        "",
        "## Tests run for this report",
        "",
    ]
    if tests:
        lines += [
            f"`{tests['command'][:160]}{'...' if len(tests['command']) > 160 else ''}`",
            f"Exit code {tests['exit_code']}: **{tests['summary'] or NOT_RECORDED}**.",
        ]
        if tests["failed_tests"]:
            lines += ["", "**Failed, and not hidden:**"]
            lines += [f"- `{name}`" for name in tests["failed_tests"]]
            lines += [
                "",
                "The failing test does not import this report's files. Its cause is not "
                "investigated here; run it alone on a clean checkout to see whether it fails "
                "without any local change.",
            ]
    else:
        lines.append("Not run for this report (use --run-tests). " + NOT_RECORDED + ".")
    lines += [
        "",
        "## Open items for Nethaji",
        "",
        "1. Confirm or correct assumptions A1 to A6 in the change request.",
        "2. Name the random sample and the reviewer for Sample accuracy, Requirement precision "
        "and Fit-gap quality, and who signs the sheet. Until then those rows stay Not recorded.",
        "3. Say what BASF means by a test in 'Must-Haves to tests'.",
        "",
    ]
    return "\n".join(lines)


def git_commit() -> str:
    done = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    return done.stdout.strip() or NOT_RECORDED


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=Path, default=None)
    parser.add_argument("--out-dir", type=Path, default=None)
    parser.add_argument("--docs-copy", type=Path, default=None)
    parser.add_argument("--run-tests", action="store_true")
    parser.add_argument(
        "--initiative",
        default=None,
        help="initiative id to report on; default is the newest live initiative that has "
        "requirements (the one with a meaningful set of records)",
    )
    parser.add_argument(
        "--all-runs", action="store_true", help="score every live initiative, not only one"
    )
    args = parser.parse_args()
    try:
        data_dir = args.data_dir or configured_data_dir(config.ENV_FILE)
    except ConfigError as problem:
        sys.stderr.write(f"Cannot work out the data folder: {problem}\n")
        return 2
    now = datetime.now(UTC)
    made = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    out_dir = args.out_dir or data_dir / "reports" / f"acceptance-{made.replace(':', '')}"
    spec = spec_test_coverage()
    scored: list[tuple[str, dict[str, Any], list[Row]]] = []
    others: list[tuple[str, str]] = []
    proof: list[dict[str, Any]] = []
    focus = None if args.all_runs else args.initiative or newest_with_requirements(data_dir)
    for folder in sorted((data_dir / "initiatives").glob("ini-*")):
        found = classify(folder)
        if found is None:
            continue
        kind, meta = found
        if kind == "reference":
            others.append(
                (folder.name, "Reference run: replayed content, not the product's output (A6).")
            )
        elif kind == "synthetic":
            others.append((folder.name, "Synthetic: made for tests, not a result."))
        elif not (folder / "records" / "pages.json").is_file():
            others.append((folder.name, "No page inventory, so there is nothing to count."))
        elif focus is not None and folder.name != focus:
            others.append((folder.name, "An earlier or smaller run, not scored here (--all-runs)."))
        else:
            scored.append((folder.name, meta, initiative_rows(folder, spec)))
            proof.extend(file_proof(folder))
    scored.sort(key=lambda item: str(item[1].get("created_at", "")), reverse=True)
    log = call_log_summary(data_dir)
    prompts = prompt_tests()
    tests = run_proof_tests() if args.run_tests else None
    text = markdown(made, data_dir, scored, others, log, prompts, tests, git_commit())
    write_atomic(out_dir / "acceptance-report.md", text)
    for ini_id, _meta, rows in scored:
        for row in rows:
            write_atomic(
                out_dir / "evidence" / f"{ini_id}-{row.key}.json",
                json.dumps(
                    {
                        "initiative": ini_id,
                        "row": row.name,
                        "target": row.target_text,
                        "result": row.result,
                        "status": row.status,
                        "basis": row.basis,
                        "measures": row.measures,
                        "shortfall": row.shortfall,
                        "detail": row.detail,
                        "evidence": row.evidence,
                    },
                    indent=2,
                    sort_keys=True,
                ),
            )
    manifest = {
        "made": made,
        "commit": git_commit(),
        "command": "scripts/eval/acceptance_report.py " + " ".join(sys.argv[1:]),
        "data_dir": rel(data_dir),
        "call_log": log,
        "prompt_tests": prompts,
        "tests_run": tests,
        "files_read": proof,
    }
    write_atomic(out_dir / "manifest.json", json.dumps(manifest, indent=2, sort_keys=True))
    if scored:
        chosen = scored[0]
        folder = data_dir / "initiatives" / chosen[0]
        write_atomic(
            out_dir / f"rfp-table-{chosen[0]}.md",
            rfp_table(made, git_commit(), chosen[0], chosen[1], chosen[2], folder),
        )
        sys.stdout.write(f"RFP table for {chosen[0]} written to {out_dir}\n")
    if args.docs_copy:
        write_atomic(args.docs_copy, text)
    for ini_id, _meta, rows in scored:
        for row in rows:
            sys.stdout.write(f"{ini_id}  {row.name}: {row.result}  [{row.status}]\n")
    sys.stdout.write(f"Report written to {out_dir}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
