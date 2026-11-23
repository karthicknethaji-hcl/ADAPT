"""What the stages of the analysis share (M5 plan sections 3 and 5).

`Environment` is a read-only snapshot taken when the run starts: the sources, their page inventory,
the confirmed baseline map and the stores. `Work` is what one run hands from one stage to the next.
A run is driven by one thread, so `Work` is not shared.

Small decisions taken here, each [P] (a proposal, not agreed):
- [P] The sources, the inventory and the baseline are read ONCE, when the run is started. A source
  added or a role changed while the run is going does not change it; the next start sees it.
- [P] The baseline is the highest version record Frame wrote (frozen when it was confirmed), not the
  working map: a draft version opened for change after Discover started is not the baseline.
- [P] `kept` is what the run stored and verified: pages transcribed, units, the stages, lanes,
  steps and flows assembled, placements, and open items. It is the number `keep_result` is given,
  and it never exceeds the verified count (the run context refuses it).
"""

import hashlib
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Final

from pydantic import JsonValue

from ai.runs import RunContext
from ai.runs.models import RunFailed
from discover import approve
from discover.assemble import creator
from discover.locks import initiative_lock
from discover.models import PageRecord, SourceRecord
from discover.prefetch import Prefetch
from discover.stores import DiscoverStore, LaneRecord, StageRecord
from frame.models import CapabilityNode
from frame.store import MapStore
from repository.interface import Repository
from repository.models import Unit

PIPELINE_ID: Final = "P-03"

PROMPT_PAGE: Final = "p02.transcribe_page"
PROMPT_UNITS: Final = "p03.extract_evidence_units"
PROMPT_STAGES: Final = "p03.propose_stages_and_lanes"
PROMPT_STEPS: Final = "p03.extract_steps"
PROMPT_LINK: Final = "p06.map_units_to_capabilities"
PROMPT_ITEMS: Final = "p07.derive_open_items"

STAGE_READING: Final = "Reading the documents"
STAGE_EXTRACTING: Final = "Extracting steps and roles"
STAGE_BUILDING: Final = "Building the process map"
STAGE_LINKING: Final = "Linking steps to the capability map"
STAGE_FINDING: Final = "Finding gaps and unknowns"

# Output limits of each prompt, in tokens. Operational values, not measured [U]; a reply cut off at
# the limit does not parse and is asked again like any other failed reply.
MAX_TOKENS_PAGE: Final = 8000
MAX_TOKENS_UNITS: Final = 16000
MAX_TOKENS_STAGES: Final = 16000
MAX_TOKENS_STEPS: Final = 32000
# The links are asked in parts (23 Nov 2026): one call over about 1,700 units wanted more than the
# 32,000 tokens a reply may have (a placement costs roughly 80 tokens), and that failure cannot be
# retried. A part of this many units is about 10,000 tokens; a part that is still cut off is split
# in two by the batch engine, down to the floor.
MAX_TOKENS_LINK_BATCH: Final = 16000
LINK_BATCH_UNITS: Final = 120
LINK_FLOOR: Final = 8
MAX_TOKENS_ITEMS: Final = 16000
# A reply cut off at its limit is asked again with twice the room, up to this many tokens (22 Nov
# 2026): the stages, steps, links, open items and page transcriptions grow with the document, so no
# one value is right for every file. Below the 64,000 output limit that current models allow, and
# about two minutes at the speed seen, inside the timeouts in .env.
MAX_TOKENS_CEILING: Final = 32000

# The later stages send ALL the units in one call and are not split in this version (plan 3b). A set
# whose text is longer than this fails the run with a named reason. An operational value, not
# measured [U] and not tuned.
ALL_UNITS_MAX_INPUT_CHARS: Final = 400_000

NOT_PROVIDED: Final = "Not provided"


@dataclass(frozen=True)
class Baseline:
    """The confirmed capability map the links are made against (R9)."""

    version: str
    nodes: tuple[CapabilityNode, ...]


def version_key(version: str) -> tuple[int, ...]:
    """0.10 sorts after 0.9."""
    return tuple(int(part) if part.isdecimal() else 0 for part in version.split("."))


def confirmed_baseline(maps: MapStore, initiative_id: str) -> Baseline | None:
    """The newest confirmed version of the map, or None when Frame has confirmed none."""
    versions = maps.read_versions(initiative_id)
    if not versions:
        return None
    latest = max(versions, key=lambda record: version_key(record.version))
    return Baseline(latest.version, tuple(latest.nodes))


def sources_fingerprint(sources: Sequence[SourceRecord]) -> str:
    """What the analysis was made from: each source's id, hash and role. A different set is a
    different analysis, and a second full run is not available (plan 3b)."""
    lines = sorted(f"{source.id}:{source.sha256}:{source.role}" for source in sources)
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Environment:
    repository: Repository
    store: DiscoverStore
    initiative_id: str
    sources: tuple[SourceRecord, ...]
    inventory: dict[str, tuple[PageRecord, ...]]
    baseline: Baseline
    #: How many sources are not known to be synthetic, and whether the switch was on (R1). Stored on
    #: the run so it can be told afterwards what was sent and why it was allowed.
    non_synthetic_sources: int = 0
    switch_on: bool = False
    #: How many calls a batch stage may make at once (EXTRACT_CONCURRENCY). 1 unless the caller
    #: sets it: an environment built by hand, or in a test, makes its calls one at a time.
    concurrency: int = 1
    #: What the user wrote in New Initiative, already written as a prompt input (prompt_inputs.
    #: exercise_input). "Not provided" parts when the initiative has no Frame text.
    exercise: str = ""

    @property
    def roles(self) -> dict[str, str]:
        return {source.id: source.role for source in self.sources}

    @contextmanager
    def writing(self) -> Iterator[None]:
        """Hold the initiative's one shared lock while the run writes what it made, and refuse the
        write when the baseline was frozen in the meantime (M5 review, finding 3). Approval is
        refused while a run is active, so this should never fire; it makes the freeze hold even if
        a bug or a stopped app let it through. Raises RunFailed, not retryable."""
        with initiative_lock(self.initiative_id):
            versions = self.store.read_versions(self.initiative_id)
            if approve.is_frozen(versions):
                raise RunFailed(
                    "baseline_frozen",
                    f"{approve.frozen_sentence(versions)} The analysis wrote nothing more.",
                )
            yield


@dataclass
class Work:
    """The state one run hands from stage to stage."""

    kept_pages: int = 0
    kept_units: int = 0
    kept_assembled: int = 0
    kept_placements: int = 0
    kept_items: int = 0
    #: What the runs before this one kept, when this run carries on from them (a Retry). Counted
    #: in `kept` so the total stays the total; set by the Discover reading stage from the record.
    kept_before: int = 0
    #: Model calls started early (discover/prefetch.py); None when nothing was started early.
    prefetch: Prefetch | None = None
    #: Every evidence unit stored so far, including rejected ones, in stored order.
    units: list[Unit] = field(default_factory=list)
    stage_records: list[StageRecord] = field(default_factory=list)
    lane_records: list[LaneRecord] = field(default_factory=list)
    disputes: list[tuple[str, list[str]]] = field(default_factory=list)
    #: The kinds of work (permit types) the units distinguish, as proposed and checked by the
    #: stages and lanes call: canonical name to the other ways the units write it. Empty when
    #: the documents name none, or the prompt version does not ask.
    variants: dict[str, tuple[str, ...]] = field(default_factory=dict)
    steps: list[Unit] = field(default_factory=list)
    flows: list[Unit] = field(default_factory=list)
    #: The parts of result.json, kept as plain values.
    parameters: dict[str, JsonValue] = field(default_factory=dict)
    calls: list[dict[str, JsonValue]] = field(default_factory=list)
    failed_asks: list[dict[str, JsonValue]] = field(default_factory=list)
    transcribed: list[str] = field(default_factory=list)
    sections: dict[str, JsonValue] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)

    @property
    def kept(self) -> int:
        return (
            self.kept_before
            + self.kept_pages
            + self.kept_units
            + self.kept_assembled
            + self.kept_placements
            + self.kept_items
        )

    def result(self) -> dict[str, JsonValue]:
        """result.json: the parameters, the calls with their page sets and how each ended, the
        asks that were thrown away (by call and temporary id), and what each stage kept."""
        data: dict[str, JsonValue] = {
            "parameters": dict(self.parameters),
            "calls": list(self.calls),
            "pages_transcribed": list(self.transcribed),
            "failed_asks": list(self.failed_asks),
            "kept": {
                "earlier_runs": self.kept_before,
                "pages": self.kept_pages,
                "units": self.kept_units,
                "assembled": self.kept_assembled,
                "placements": self.kept_placements,
                "items": self.kept_items,
            },
            "notes": list(self.notes),
        }
        data.update(self.sections)
        return data

    def keep(self, ctx: RunContext) -> None:
        """Write result.json now, so a later failure or Cancel keeps it."""
        ctx.keep_result(self.result(), units=self.kept)


def created_by(prompt_id: str, version: int) -> str:
    return creator(prompt_id, version)


__all__ = [
    "ALL_UNITS_MAX_INPUT_CHARS",
    "MAX_TOKENS_CEILING",
    "MAX_TOKENS_ITEMS",
    "LINK_BATCH_UNITS",
    "LINK_FLOOR",
    "MAX_TOKENS_LINK_BATCH",
    "MAX_TOKENS_PAGE",
    "MAX_TOKENS_STAGES",
    "MAX_TOKENS_STEPS",
    "MAX_TOKENS_UNITS",
    "NOT_PROVIDED",
    "PIPELINE_ID",
    "PROMPT_ITEMS",
    "PROMPT_LINK",
    "PROMPT_PAGE",
    "PROMPT_STAGES",
    "PROMPT_STEPS",
    "PROMPT_UNITS",
    "STAGE_BUILDING",
    "STAGE_EXTRACTING",
    "STAGE_FINDING",
    "STAGE_LINKING",
    "STAGE_READING",
    "Baseline",
    "Environment",
    "Work",
    "confirmed_baseline",
    "created_by",
    "sources_fingerprint",
    "version_key",
]
