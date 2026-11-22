"""Dev-only: start the Discover analysis of ONE initiative again, from its uploaded files.

Why: a page inventory is made when a file is added, so a change to the rule that decides which pages
are read from an image (22 Nov 2026) does not reach a file that was added before it. This script
makes the inventory again with the current rule and clears what the analysis made from the old one
(the page text, the evidence units, the stages, lanes, steps and flows, the open items, the
approval and the run bookkeeping). The sources, their roles, the uploaded files, the Frame records
and the run folders are kept.

Every file it replaces or removes is first copied to `backup-<UTC time>/` inside the initiative's
own folder, which is under `data/` (BASF material stays there). Nothing is deleted without a copy.

Stop the backend first: it must not be writing to the initiative while this runs. Usage, from the
repository root:

    .venv\\Scripts\\python.exe scripts\\dev\\reset_discover_analysis.py --initiative ini-xxxxxxxx

It refuses the reference initiative and any folder that is not a data folder's initiative.
"""

import argparse
import json
import shutil
import sys
from datetime import UTC, datetime
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "backend"))

from discover.models import PagesFile  # noqa: E402
from discover.pdf_pages import inventory_pages  # noqa: E402

REFERENCE_ID = "ini-00000001"
CLEARED_RECORDS = (
    "discover_state.json",
    "discover_versions.json",
    "lanes.json",
    "stages.json",
    "open_items.json",
    "page_text.json",
    "pages.json",
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--initiative", required=True)
    parser.add_argument("--data-dir", default=str(REPO / "data"))
    args = parser.parse_args()
    if args.initiative == REFERENCE_ID:
        print("The reference initiative is not analysed again. Nothing was changed.")
        return 1
    folder = Path(args.data_dir) / "initiatives" / args.initiative
    sources_file = folder / "records" / "sources.json"
    if not sources_file.is_file():
        print(f"{folder} holds no sources record. Nothing was changed.")
        return 1

    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    backup = folder / f"backup-{stamp}"
    to_back_up = [folder / "records" / name for name in CLEARED_RECORDS]
    to_back_up += sorted((folder / "units").glob("*.json"))
    for path in to_back_up:
        if path.is_file():
            target = backup / path.relative_to(folder)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
    print(f"Backed up to {backup}")

    sources = json.loads(sources_file.read_text(encoding="utf-8"))["sources"]
    pages: dict[str, list[dict[str, object]]] = {}
    for source in sources:
        data = (folder / "uploads" / source["stored_name"]).read_bytes()
        records = inventory_pages(data)
        pages[source["id"]] = [record.model_dump(mode="json") for record in records]
        vision = [r.page_no for r in records if r.kind == "no_text"]
        print(f"{source['id']}: {len(records)} pages; to be read from the image: {vision}")

    for path in to_back_up:
        if path.is_file():
            path.unlink()
    (folder / "records" / "pages.json").write_text(
        json.dumps(PagesFile.model_validate({"pages": pages}).model_dump(mode="json"), indent=2),
        encoding="utf-8",
    )
    print("The analysis of this initiative starts again at the next Start or Retry.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
