"""Make a folder of prompts in which the NEW extraction versions are the active ones, so they can be
tried in the running app without changing `prompts/registry.json` (CLAUDE.md rule 5a: a new version
goes live only after a live comparison, and that is Nethaji's decision).

    .venv\\Scripts\\python.exe scripts\\dev\\make_candidate_prompts.py --target C:\\some\\folder

It copies `prompts/` to the target and changes four lines of the copy's registry. To try them, set
PROMPT_DIR in `.env` to the target and restart the backend; to go back, set it to ./prompts again.
Nothing in the repository changes. The target must not exist yet or must be empty, and must not be
inside the repository's `prompts/` folder.

Which versions: p02.transcribe_page 2, p03.extract_evidence_units 2, p03.propose_stages_and_lanes 3,
p03.extract_steps 3 (23 Nov 2026, the extraction-quality work). A run made this way records those
versions on its run record, so its output is never mistaken for the active registry's.
"""

import argparse
import json
import shutil
import sys
from pathlib import Path
from typing import Final

REPO: Final = Path(__file__).resolve().parents[2]
PROMPTS: Final = REPO / "prompts"
CANDIDATES: Final = {
    "p02.transcribe_page": 2,
    "p03.extract_evidence_units": 2,
    "p03.propose_stages_and_lanes": 3,
    "p03.extract_steps": 3,
}


def make_candidate_prompts(target: Path, versions: dict[str, int] | None = None) -> dict[str, int]:
    """Copy the prompts to `target` and name `versions` active there. Returns what was set.
    Raises ValueError for a target that is not empty or sits inside the prompts folder, and for a
    version that does not exist."""
    chosen = CANDIDATES if versions is None else versions
    target = target.resolve()
    if PROMPTS.resolve() in (target, *target.parents):
        raise ValueError("The target is inside the prompts folder.")
    if target.exists() and any(target.iterdir()):
        raise ValueError("The target folder is not empty.")
    for prompt_id, version in chosen.items():
        if not (PROMPTS / prompt_id / f"v{version}" / "prompt.md").is_file():
            raise ValueError(f"{prompt_id} has no version {version}.")
    shutil.copytree(PROMPTS, target, dirs_exist_ok=True)
    registry = json.loads((target / "registry.json").read_text(encoding="utf-8"))
    registry["active"].update(chosen)
    (target / "registry.json").write_text(json.dumps(registry, indent=2) + "\n", encoding="utf-8")
    return dict(chosen)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--target", required=True, type=Path, help="a new or empty folder")
    args = parser.parse_args()
    try:
        done = make_candidate_prompts(args.target)
    except ValueError as error:
        print(f"Nothing was made. {error}")
        return 2
    for prompt_id, version in done.items():
        print(f"{prompt_id}: version {version} is active in the copy")
    print(f"Set PROMPT_DIR={args.target.resolve()} in .env and restart the backend to try them.")
    print("Set PROMPT_DIR=./prompts again to go back. The repository was not changed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
