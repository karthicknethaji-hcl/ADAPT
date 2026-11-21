"""The live-AI guard for Discover (M5 plan section 2, R1).

Every Discover AI call is refused on an initiative that holds a source which is not known to be
synthetic. A source is synthetic only if its SHA-256 is in the committed allow-list
(`tests/fixtures/synthetic_sources.json`: the hashes of the committed synthetic PDFs). One
non-synthetic source among synthetic ones refuses the whole set. An initiative with no sources sends
nothing and is allowed.

The switch `LIVE_AI_ON_NON_SYNTHETIC_DATA` records NO clearance: it says only that Nethaji chose to
send real pages after decision D1 was recorded. Nothing here says "cleared". Local ingest, page
inventory and images never go through this guard; only a call to the Anthropic API does.
"""

import json
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from app.config import REPO_ROOT
from discover.errors import AllowListUnreadable

DEFAULT_ALLOW_LIST_PATH: Final = REPO_ROOT / "tests" / "fixtures" / "synthetic_sources.json"

# Exact texts (M5 plan R1). The UI never names the switch.
OFF_REASON: Final = "Live AI is off: data-handling clearance not recorded"
ON_NOTICE: Final = "Live AI is on. Source pages and text are sent to the Anthropic API."


@dataclass(frozen=True)
class LiveAiDecision:
    """`reason` is set when the call is refused; `notice` when real pages go out because the switch
    is on. Both are None when only synthetic files, or none, are involved. The run record stores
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
    """May a Discover AI call be made for an initiative whose sources have these hashes?"""
    allow_list = load_allow_list(allow_list_path)
    non_synthetic = sum(1 for sha256 in source_hashes if not is_synthetic(sha256, allow_list))
    if non_synthetic == 0:
        return LiveAiDecision(True, None, None, 0, switch_on)
    if switch_on:
        return LiveAiDecision(True, None, ON_NOTICE, non_synthetic, True)
    return LiveAiDecision(False, OFF_REASON, None, non_synthetic, False)
