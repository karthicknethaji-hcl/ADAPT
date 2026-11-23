"""A copy of the prompts folder in which the extraction prompts are the versions that were active
before 23 Nov 2026 (p02.transcribe_page 1, p03.extract_evidence_units 1,
p03.propose_stages_and_lanes 2, p03.extract_steps 2, and p08.extract_rules 2, which was
replaced by 3 on 23 Nov 2026 evening).

Many tests run the pipeline with scripted replies written in the shape of those versions. They keep
doing so, which also keeps the code's support for an older prompt version tested (an input a version
does not declare is not offered to it). The new versions are tested on their own, through
`test_discover_candidate_prompts.py` and `test_discover_steps_per_kind.py`, and the real registry is
pinned by `test_prompt_registry.py`. The copy is made once per test process and removed at its end.
"""

import atexit
import json
import shutil
import tempfile
from pathlib import Path
from typing import Final

REAL_PROMPTS: Final = Path(__file__).resolve().parents[2] / "prompts"
BEFORE_23_NOV: Final = {
    "p02.transcribe_page": 1,
    "p03.extract_evidence_units": 1,
    "p03.propose_stages_and_lanes": 2,
    "p03.extract_steps": 2,
    "p08.extract_rules": 2,  # v3 (23 Nov 2026) has no four fields the scripted v2 replies carry
}


def _make() -> Path:
    root = Path(tempfile.mkdtemp(prefix="legacy_prompts_"))
    atexit.register(shutil.rmtree, root, True)
    folder = root / "prompts"
    shutil.copytree(REAL_PROMPTS, folder)
    registry = json.loads((folder / "registry.json").read_text(encoding="utf-8"))
    registry["active"].update(BEFORE_23_NOV)
    (folder / "registry.json").write_text(json.dumps(registry), encoding="utf-8")
    return folder


LEGACY_PROMPT_DIR: Final = _make()
