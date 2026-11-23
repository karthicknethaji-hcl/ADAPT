"""Make a few clearly synthetic initiatives, so Home can be looked at with more than one.

DEVELOPMENT ONLY. This is not part of the app, the gate or either build (M2 change request, decision
D7 and ruling H). It sits in scripts/dev/, outside backend/ and frontend/, so nothing packages it,
and `scripts/check.ps1` does not run it. Two of its behaviours are tested in the gate, because they
protect real data and the labelling of what Home shows:
  1. it refuses to write into the app's data folder (data/, or the folder DATA_DIR names);
  2. every initiative it writes is flagged synthetic, never reference, so Home badges it Synthetic.

It writes only into a separate folder you name. To look at the result, start the app with DATA_DIR
set to that folder. Nothing here is BASF text: every name is "Synthetic ..." and every quote
is made up.

    .venv\\Scripts\\python.exe scripts\\dev\\seed_synthetic_initiatives.py ^
        --target C:\\temp\\bs-demo-data
"""

import argparse
import os
import sys
from collections.abc import Sequence
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.config import ENV_FILE, ConfigError, configured_data_dir  # noqa: E402  (path is set)
from repository.clock import Clock, utc_now  # noqa: E402
from repository.json_store import JsonFileRepository  # noqa: E402
from repository.models import Unit  # noqa: E402

INDUSTRIES = ("Synthetic industry A", "Synthetic industry B", "Synthetic industry C")
MAX_COUNT = 10


class SeedRefused(Exception):
    """The target is not a place this script may write. Nothing was written."""


def protected_folders(environ: dict[str, str] | None = None) -> list[Path]:
    """The folders that hold real data: the repository's data/, and DATA_DIR if it is set in this
    process's environment. `main` adds the folder the app's .env names (see `main`)."""
    values = os.environ if environ is None else environ
    folders = [REPO_ROOT / "data"]
    configured = values.get("DATA_DIR", "").strip()
    if configured:
        path = Path(configured)
        folders.append(path if path.is_absolute() else REPO_ROOT / path)
    return folders


def check_target(target: Path, protected: Sequence[Path]) -> Path:
    """The resolved target, if it is not a protected folder or inside one. Raises SeedRefused."""
    resolved = target.resolve()
    for folder in protected:
        guarded = folder.resolve()
        if resolved == guarded or resolved.is_relative_to(guarded):
            raise SeedRefused(
                f"Refused: {resolved} is the app's data folder or inside it. This script writes "
                "only to a separate folder. Nothing was written."
            )
    return resolved


def _unit(unit_id: str, kind: str, text: str) -> Unit:
    return Unit.from_json(
        {
            "id": unit_id,
            "kind": kind,
            "label": text,
            "source_id": "SYN",
            "location": "Synthetic page 1",
            "excerpt": text,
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
    )


def seed(target: Path, count: int, clock: Clock = utc_now) -> list[str]:
    """Write `count` synthetic initiatives into `target` and return their ids. The first has
    nothing; the second has a map; the third also has evidence and an open item. None is the
    reference initiative."""
    repository = JsonFileRepository(target, clock=clock)
    ids: list[str] = []
    for number in range(1, count + 1):
        record = repository.create_initiative(f"Synthetic initiative {number}")
        industry = INDUSTRIES[(number - 1) % len(INDUSTRIES)]
        repository.update_initiative(
            record.id,
            lambda r, industry=industry: r.model_copy(
                update={"synthetic": True, "industry": industry}
            ),
        )
        if number >= 2:
            repository.write_records(
                record.id,
                "capability_nodes",
                [{"id": "1", "lv": 1, "p": None, "name": "Synthetic capability"}],
            )
        if number >= 3:
            repository.put_unit(
                record.id, _unit("SYN-EU-1", "evidence_unit", "A synthetic statement.")
            )
            repository.put_unit(record.id, _unit("SYN-OI-1", "open_item", "A synthetic open item."))
        ids.append(record.id)
    return ids


def main(argv: Sequence[str] | None = None, *, env_file: Path | None = ENV_FILE) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument(
        "--target", required=True, type=Path, help="a separate folder to write into"
    )
    parser.add_argument(
        "--count", type=int, default=3, help=f"how many, 1 to {MAX_COUNT} (default 3)"
    )
    arguments = parser.parse_args(argv)
    if not 1 <= arguments.count <= MAX_COUNT:
        print(f"--count must be from 1 to {MAX_COUNT}.", file=sys.stderr)
        return 2
    try:
        # DATA_DIR is normally set in .env, where protected_folders() does not look; ask the app's
        # own configuration, so the folder the app really uses is refused however it is set. If that
        # cannot be worked out, refuse: a guess could write into real data.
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
    ids = seed(target, arguments.count)
    print(f"Wrote {len(ids)} synthetic initiatives to {target}: {', '.join(ids)}")
    print(f"To look at them, start the app with DATA_DIR={target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
