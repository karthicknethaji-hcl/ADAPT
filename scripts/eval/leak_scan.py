"""Confidentiality scan of a diff (M9; CLAUDE.md non-negotiable 9, data-and-security rule).

BASF material lives only in `engagements/` and `data/`. This reads the distinct text values (12
characters or more) the REFERENCE initiative stores, and the names of the files in `engagements/`,
and counts how many of them appear in each file a branch changed. Values that the base commit
already holds anywhere in its tracked text files (product wording, spec text) are left out, so a
hit means "BASF text that was not in the repository before this branch".

It prints COUNTS and FILE PATHS only, never a value. Exit code 1 when any file has a hit.

    .venv/Scripts/python.exe scripts/eval/leak_scan.py [--base e7c8ab0] [--data-dir DIR]
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app import config  # noqa: E402
from app.config import ConfigError, configured_data_dir  # noqa: E402

MIN_LENGTH = 12
MAX_LENGTH = 400
TEXT_SUFFIXES = {
    ".py",
    ".ts",
    ".tsx",
    ".md",
    ".json",
    ".css",
    ".mjs",
    ".ps1",
    ".html",
    ".txt",
    ".toml",
}


def _git(*args: str) -> str:
    done = subprocess.run(
        ["git", *args], cwd=ROOT, capture_output=True, check=True, text=True, encoding="utf-8"
    )
    return done.stdout


def _strings(value: object, found: set[str]) -> None:
    if isinstance(value, str):
        text = value.strip()
        if MIN_LENGTH <= len(text) <= MAX_LENGTH:
            found.add(text.lower())
    elif isinstance(value, list):
        for item in value:
            _strings(item, found)
    elif isinstance(value, dict):
        for item in value.values():
            _strings(item, found)


def reference_values(data_dir: Path) -> set[str]:
    found: set[str] = set()
    folder = data_dir / "initiatives" / "ini-00000001"
    for path in list(folder.glob("units/*.json")) + list(folder.glob("records/*.json")):
        try:
            _strings(json.loads(path.read_text(encoding="utf-8")), found)
        except OSError, ValueError:
            continue
    for path in (ROOT / "engagements").rglob("*"):
        if path.is_file() and len(path.stem) >= MIN_LENGTH:
            found.add(path.stem.lower())
    return found


def base_text(base: str) -> str:
    parts: list[str] = []
    for name in _git("ls-tree", "-r", "--name-only", base).splitlines():
        if Path(name).suffix.lower() in TEXT_SUFFIXES:
            try:
                parts.append(_git("show", f"{base}:{name}").lower())
            except subprocess.CalledProcessError:
                continue
    return "\n".join(parts)


def changed_files(base: str) -> list[Path]:
    names = set(_git("diff", "--name-only", f"{base}..HEAD").splitlines())
    names |= set(_git("diff", "--name-only").splitlines())
    names |= set(_git("ls-files", "--others", "--exclude-standard").splitlines())
    return [ROOT / n for n in sorted(names) if (ROOT / n).is_file()]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="e7c8ab0")
    parser.add_argument("--data-dir", type=Path, default=None)
    arguments = parser.parse_args()
    try:
        data_dir = arguments.data_dir or configured_data_dir(config.ENV_FILE, honour_override=False)
    except ConfigError as problem:
        sys.stderr.write(f"Cannot work out the data folder: {problem}\n")
        return 2
    values = reference_values(data_dir)
    known = base_text(arguments.base)
    secret = {v for v in values if v not in known}
    sys.stdout.write(
        f"Values read from the reference data: {len(values)}; "
        f"not already in the base commit: {len(secret)}.\n"
    )
    files = changed_files(arguments.base)
    hits = 0
    for path in files:
        if path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        text = path.read_text(encoding="utf-8", errors="replace").lower()
        count = sum(1 for value in secret if value in text)
        if count:
            hits += 1
            sys.stdout.write(f"HIT  {count:>4}  {path.relative_to(ROOT).as_posix()}\n")
    sys.stdout.write(f"Files scanned: {len(files)}; files with a hit: {hits}.\n")
    return 1 if hits else 0


if __name__ == "__main__":
    raise SystemExit(main())
