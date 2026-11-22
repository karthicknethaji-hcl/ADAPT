"""The live-AI decision for Discover (M5 plan section 2, R1; changed on 22 Nov 2026).

R1 refused every Discover AI call on an initiative that held a source not known to be synthetic. On
22 Nov 2026 Nethaji ended that: the use of the BASF material is approved, so no file is refused for
being what it is. The decision is now always "allowed". What stays is a fact for the run record:
how many sources are not on the committed list of synthetic files (the SHA-256 hashes in
`tests/fixtures/synthetic_sources.json`), and the value of the `LIVE_AI_ON_NON_SYNTHETIC_DATA`
setting. Neither stops anything, and nothing here says "cleared". Only a call to the Anthropic API
sends pages out; local ingest, page inventory and images never do.
"""

import json
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from app.config import REPO_ROOT
from discover.errors import AllowListUnreadable

DEFAULT_ALLOW_LIST_PATH: Final = REPO_ROOT / "tests" / "fixtures" / "synthetic_sources.json"


@dataclass(frozen=True)
class LiveAiDecision:
    """`reason` and `notice` are kept for the view and are always None now. The run record stores
    `non_synthetic_count` and `switch_on`."""

    allowed: bool
    reason: str | None
    notice: str | None
    non_synthetic_count: int
    switch_on: bool


def load_allow_list(path: Path = DEFAULT_ALLOW_LIST_PATH) -> frozenset[str]:
    """The lowercase SHA-256 hashes of the synthetic files. A missing file is an empty list (no file
    counts as synthetic). A file that exists but does not have the form
    `{"sha256": {"<file name>": "<hash>"}}` raises AllowListUnreadable, so a damaged list is never
    mistaken for a deliberate empty one."""
    if not path.is_file():
        return frozenset()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except OSError, ValueError:
        raise AllowListUnreadable from None
    hashes = raw.get("sha256") if isinstance(raw, dict) else None
    if not isinstance(hashes, dict) or not all(
        isinstance(value, str) and value for value in hashes.values()
    ):
        raise AllowListUnreadable
    return frozenset(value.strip().lower() for value in hashes.values())


def is_synthetic(sha256: str, allow_list: frozenset[str]) -> bool:
    return sha256.strip().lower() in allow_list


def live_ai_decision(
    source_hashes: Iterable[str],
    *,
    switch_on: bool,
    allow_list_path: Path = DEFAULT_ALLOW_LIST_PATH,
) -> LiveAiDecision:
    """May a Discover AI call be made for an initiative whose sources have these hashes?

    Always yes. Nethaji's instruction of 22 Nov 2026: no file is refused for being what it is,
    because the use of the BASF material is approved. The count of sources that are not on the
    synthetic list is still worked out and stored on the run record, as a fact about the run, never
    as a reason to refuse. A damaged list counts as an empty one here; it stops nothing."""
    try:
        allow_list = load_allow_list(allow_list_path)
    except AllowListUnreadable:
        allow_list = frozenset()
    non_synthetic = sum(1 for sha256 in source_hashes if not is_synthetic(sha256, allow_list))
    return LiveAiDecision(True, None, None, non_synthetic, switch_on)
