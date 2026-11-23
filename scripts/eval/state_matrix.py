"""Module-by-state matrix (M9, spec 01 section 5.4): which states of each screen a test names.

For each module (a folder under `frontend/src/screens/`) it counts, in the module's test files, the
mentions of each state of section 5.4: Empty, Loading, Partial, Error, Rejected, Stale, Approved,
and the Reference run or Live badge; and it counts the axe checks (`expectNoAxeViolations`).
States are matched by plain words, so a count is evidence that a test is aimed at a state, not that
the state is fully covered. A zero means no test text names it, and a person must say whether the
state exists for that module: the notes in NOT_APPLICABLE. Report only: it changes nothing.

Usage (from the repo root):
  .venv\\Scripts\\python.exe scripts\\eval\\state_matrix.py [--out FILE]
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCREENS = ROOT / "frontend" / "src" / "screens"
MODULES = [
    "Home",
    "Initiative",
    "Frame",
    "Discover",
    "Design",
    "Overview",
    "Deliverables",
    "Decide and Deliver",
]
FOLDERS = {"Decide and Deliver": ["Decide", "Deliver"]}

STATES: dict[str, re.Pattern[str]] = {
    "Empty": re.compile(
        r"\b(empty|nothing|no \w+ yet|none yet|not yet|no match|no initiatives)", re.I
    ),
    "Loading": re.compile(r"\b(loading|waiting|preparing|running|stage|progress)", re.I),
    "Partial": re.compile(
        r"\b(partial|partly|stopped|incomplete|kept|not evaluated|needs:|not created)", re.I
    ),
    "Error": re.compile(r"\b(error|fail|retry|refus|could not|unreadable|cannot)", re.I),
    "Rejected": re.compile(r"\breject", re.I),
    "Stale": re.compile(r"\b(stale|out of date|dependent)", re.I),
    "Approved": re.compile(r"\b(approv|frozen|baseline|confirm)", re.I),
    "Badge": re.compile(r"(reference run|\blive\b|synthetic)", re.I),
}

# Written by hand, each checked against the screen code or the spec when written (M9, 23 Nov 2026).
STUB = "a stub screen: it holds no units and starts no run"
NOT_APPLICABLE = {
    ("Decide and Deliver", "Rejected"): STUB,
    ("Decide and Deliver", "Stale"): STUB,
    ("Decide and Deliver", "Partial"): STUB,
    ("Decide and Deliver", "Approved"): STUB,
    ("Decide and Deliver", "Loading"): STUB,
    ("Decide and Deliver", "Error"): "a stub screen: it reads the initiative like every screen",
    ("Home", "Rejected"): "Home holds initiatives, not units",
    ("Home", "Stale"): "Home holds initiatives, not units",
    ("Home", "Partial"): "an initiative that could not be fully loaded is its partial state",
    ("Initiative", "Rejected"): "the route holds no units",
    ("Initiative", "Stale"): "the route holds no units",
    ("Initiative", "Approved"): "the route holds no units",
    ("Initiative", "Partial"): "the route only resolves an initiative and opens a screen",
    ("Overview", "Rejected"): "the Overview shows counts and the next action, not units",
    (
        "Overview",
        "Stale",
    ): "the Overview reads each phase's state; staleness shows where it is held",
    ("Deliverables", "Rejected"): "a row is a deliverable, not a unit",
}


def module_files(module: str) -> list[Path]:
    found: list[Path] = []
    for name in FOLDERS.get(module, [module]):
        folder = SCREENS / name
        if folder.is_dir():
            found += sorted(folder.rglob("*.test.ts*"))
    return found


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()
    lines = ["# Module-by-state matrix (M9, generated)\n"]
    lines.append(
        "Spec 01 section 5.4 asks every module to define: Empty, Loading, Partial, Error, "
        "Rejected, Stale, Approved, and the Reference run or Live badge. Each cell is the number "
        "of mentions "
        "of the state, by plain words, in that module's screen tests; **0** means no test text "
        "names it (then it is a gap to fill or to explain). **n/a** is a state the module does not "
        "have, with the reason below. The last columns are the axe checks and the test files. "
        "Words are matched, so a count shows a test is aimed at a state, not that it is covered.\n"
    )
    header = ["Module", *STATES, "axe checks", "Test files"]
    lines.append("| " + " | ".join(header) + " |")
    lines.append("|" + "---|" * len(header))
    gaps: list[str] = []
    for module in MODULES:
        files = module_files(module)
        texts = [f.read_text(encoding="utf-8") for f in files]
        axe = sum(text.count("expectNoAxeViolations(") for text in texts)
        cells = []
        for state, pattern in STATES.items():
            count = sum(len(pattern.findall(text)) for text in texts)
            if count:
                cells.append(str(count))
            elif (module, state) in NOT_APPLICABLE:
                cells.append("n/a")
            else:
                cells.append("**0**")
                gaps.append(f"{module} / {state}")
        lines.append(f"| {module} | " + " | ".join(cells) + f" | {axe} | {len(files)} |")
    lines.append("\n**n/a**, with the reason:\n")
    for (module, state), why in NOT_APPLICABLE.items():
        lines.append(f"- {module} / {state}: {why}")
    lines.append("\n**Cells with no test text naming the state and no note:** ")
    lines.append(", ".join(gaps) if gaps else "none.")
    report = "\n".join(lines) + "\n"
    sys.stdout.write(report)
    if args.out:
        args.out.write_text(report, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
