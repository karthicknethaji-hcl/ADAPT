"""Requirements coverage report (M9, report only): which requirement and story IDs a test names.

Reads the IDs from the spec files (the bold `**ABC-01**` of a requirement, the `### D4` heading of a
story) and looks for each ID in the test files, backend and frontend. Counts come from the files,
never from memory. It proves a test NAMES an ID, not that the test is adequate: that is the
reviewers' job. A story ID such as `D4` is matched only as a whole word, so a short ID can match
by accident (proposal [P]); the report says how many files matched so a reader can judge.

Usage (from the repo root):
  .venv\\Scripts\\python.exe scripts\\eval\\coverage_report.py [--out FILE]
Prints a markdown report; with --out it also writes it. IDs, counts and test file names only.
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPECS = sorted((ROOT / "docs" / "specs").glob("[0-1][0-9]_*.md"))
TEST_GLOBS = [
    ("tests/backend", "*.py"),
    ("frontend/src", "*.test.ts"),
    ("frontend/src", "*.test.tsx"),
    ("frontend/scripts", "*.test.mjs"),
]
# Reasons for an ID no test names, each checked by hand when written (M9, 23 Nov 2026).
REASONS = {
    "DIS-36": (
        "Solution Options. The M6 approval moved this screen to Design as 'No, Suggest Options' "
        "(DSV-01 to DSV-04, story V1); `tests/backend/test_design_b.py` and the Design screen "
        "tests cover it under the DSV IDs. Spec 05 still carries the DIS-36 text: listed as drift."
    ),
    "D7": (
        "Story D7 'Solution options' (DIS-36), moved to Design with the same M6 amendment; "
        "covered as story V1."
    ),
}

REQ_RE = re.compile(r"\*\*((?:FND|AIS|HOM|FRM|DIS|DSV|OVW|DLV|DCD|RDM|USR|REF)-\d+)\*\*")
STORY_RE = re.compile(r"^###\s+((?:S-F|A|H|F|D|V|O|L|U|R)\d+)\b", re.M)


def spec_ids() -> tuple[dict[str, str], dict[str, str]]:
    reqs: dict[str, str] = {}
    stories: dict[str, str] = {}
    for spec in SPECS:
        text = spec.read_text(encoding="utf-8")
        for match in REQ_RE.finditer(text):
            reqs.setdefault(match.group(1), spec.name)
        for match in STORY_RE.finditer(text):
            stories.setdefault(match.group(1), spec.name)
    return reqs, stories


def test_files() -> dict[Path, str]:
    found: dict[Path, str] = {}
    for base, pattern in TEST_GLOBS:
        for path in (ROOT / base).rglob(pattern):
            if "node_modules" in path.parts:
                continue
            found[path] = path.read_text(encoding="utf-8", errors="replace")
    return found


def numeric_forms(req_id: str) -> list[str]:
    """`DIS-04` is also written `DIS-4` and in ranges `DIS-04 to 19`; match the exact ID only."""
    prefix, number = req_id.split("-")
    return [f"{prefix}-{number}", f"{prefix}-{int(number)}"]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()
    reqs, stories = spec_ids()
    files = test_files()

    range_re = re.compile(r"\b([A-Z]{3})-(\d+)\s+(?:to|-|–)\s+(?:[A-Z]{3}-)?(\d+)\b")
    ranges: dict[Path, set[str]] = {}
    for path, text in files.items():
        expanded: set[str] = set()
        for match in range_re.finditer(text):
            low, high = int(match.group(2)), int(match.group(3))
            if 0 < high - low <= 60:
                expanded.update(f"{match.group(1)}-{n:02d}" for n in range(low, high + 1))
        ranges[path] = expanded

    def hits(patterns: list[re.Pattern[str]], req_id: str | None = None) -> list[str]:
        out = []
        for path, text in files.items():
            if any(pattern.search(text) for pattern in patterns) or (
                req_id is not None and req_id in ranges[path]
            ):
                out.append(path.relative_to(ROOT).as_posix())
        return sorted(out)

    lines: list[str] = []
    by_spec: dict[str, list[tuple[str, list[str]]]] = defaultdict(list)
    for req_id in sorted(reqs, key=lambda i: (i.split("-")[0], int(i.split("-")[1]))):
        patterns = [re.compile(rf"\b{re.escape(form)}\b") for form in numeric_forms(req_id)]
        by_spec[reqs[req_id]].append((req_id, hits(patterns, req_id)))
    untested_reqs = [r for rows in by_spec.values() for r, h in rows if not h]
    tested_reqs = sum(1 for rows in by_spec.values() for _, h in rows if h)

    story_rows = []
    for story_id in sorted(
        stories, key=lambda i: (re.sub(r"\d+", "", i), int(re.sub(r"\D", "", i)))
    ):
        pattern = re.compile(rf"(?<![A-Za-z0-9-]){re.escape(story_id)}(?![A-Za-z0-9])")
        story_rows.append((story_id, stories[story_id], hits([pattern])))
    untested_stories = [s for s, _, h in story_rows if not h]

    lines.append("# Requirements coverage report (M9, generated)\n")
    lines.append(
        f"Counts from the files: **{len(reqs)} requirements** and **{len(stories)} stories** in "
        f"{len(SPECS)} spec files; **{len(files)} test files** read. A requirement counts as "
        "covered when a test file names its ID. That shows a test is aimed at it, not that the "
        "test is enough. A short story ID (D4, H1) is matched as a whole word and can match by "
        "accident, and a range such as `DLV-05 to DLV-09` in a test file counts for every ID in "
        "it [P].\n"
    )
    lines.append(
        f"- Requirements named by at least one test file: **{tested_reqs} of {len(reqs)}**\n"
        f"- Requirements no test file names: **{len(untested_reqs)}**\n"
        f"- Stories named by at least one test file: **{len(stories) - len(untested_stories)} of "
        f"{len(stories)}**; none: **{len(untested_stories)}**\n"
    )
    lines.append("## Requirements with no test naming them\n")
    lines.append(", ".join(untested_reqs) if untested_reqs else "None.")
    lines.append("\n## Stories with no test naming them\n")
    lines.append(", ".join(untested_stories) if untested_stories else "None.")
    notes = [
        f"- **{key}**: {why}"
        for key, why in REASONS.items()
        if key in untested_reqs + untested_stories
    ]
    if notes:
        lines.append(
            "\n## Why an ID has no test naming it (written by hand, checked against the files)\n"
        )
        lines.extend(notes)
    lines.append("\n## Requirements, by spec\n")
    for spec_name, rows in sorted(by_spec.items()):
        lines.append(f"### {spec_name}\n")
        lines.append("| ID | Test files naming it | Example files |")
        lines.append("|---|---|---|")
        for req_id, found in rows:
            example = "; ".join(found[:2]) if found else "**Not tested (no test names it)**"
            lines.append(f"| {req_id} | {len(found)} | {example} |")
        lines.append("")
    lines.append("## Stories\n")
    lines.append("| Story | Spec | Test files naming it | Example files |")
    lines.append("|---|---|---|---|")
    for story_id, spec_name, found in story_rows:
        example = "; ".join(found[:2]) if found else "**Not tested (no test names it)**"
        lines.append(f"| {story_id} | {spec_name} | {len(found)} | {example} |")
    report = "\n".join(lines) + "\n"
    sys.stdout.write(report)
    if args.out:
        args.out.write_text(report, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
