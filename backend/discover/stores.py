"""Where Discover keeps what the analysis made (M5 plan section 5; spec 05 DIS-05, DIS-06, DIS-08).

Units, one kind per file, through the repository: `units/evidence_unit.json`,
`units/process_step.json`, `units/process_flow.json`. Structural records, `records/<name>.json`:

- `page_text`       the serialised text of every page the analysis read, line by line with the
                    kind of each line, the serialiser version, the regions p02 could not read
                    and its notes, and whether a page is Not Read, with the reason.
- `stages`, `lanes` the stages and lanes the model proposed and the scripts checked; a rejected
                    one is kept, listed, and never used.
- `open_items`      the model-proposed Not Supplied and Difference items that passed their
                    checks. Not Read and Outside the Map are NEVER stored: they are derived on
                    read.
- `discover_versions` the version records of the approved Process Map baseline, and the label of
                    the draft that is open after an approval (M5b, R6, DIS-37). One file, so a
                    record and the state flip it makes are one atomic write.
- `discover_state`  who acknowledged the unread pages and when, the run ids, the map version the
                    links were made against, the extraction calls and how each ended (what a
                    Retry needs), and which of the later stages are complete.

Every write is one atomic repository write. Every stored live unit carries the six unit fields
with a real value ("Not recorded" is refused by the Unit model for a live unit, never written).

Small decisions taken here, each [P] (a proposal, not agreed):
- [P] The page text is its own record (`page_text`), not an addition to `pages.json`: the inventory
  record (written by ingest, `extra="forbid"`) is left as it is.
- [P] The reference initiative holds files of the same names in the reference's own shapes. They are
  never read through this module: loaded data is not analysed again (REF-09), and a read-time
  adapter shows it.
- [P] Page numbers are JSON keys, so they are text ("6") in `page_text` and numbers everywhere else.
- [P] Read-modify-write of a records file happens under the initiative's one shared lock
  (`discover.locks`), the same lock the services and the run's writes take, so a person's
  acknowledgement, a Refine apply and a run cannot lose each other's write (M5 review, finding 3).
"""

from collections.abc import Callable, Mapping, Sequence
from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue, TypeAdapter, ValidationError

from discover.locks import initiative_lock
from discover.models import PageRecord
from repository.clock import Clock, utc_now
from repository.errors import RecordNotFound, RecordUnreadable
from repository.interface import Repository
from repository.models import Unit

PAGE_TEXT_FILE: Final = "page_text"
STATE_FILE: Final = "discover_state"
STAGES_FILE: Final = "stages"
LANES_FILE: Final = "lanes"
OPEN_ITEMS_FILE: Final = "open_items"
VERSIONS_FILE: Final = "discover_versions"

KIND_EVIDENCE: Final = "evidence_unit"
KIND_STEP: Final = "process_step"
KIND_FLOW: Final = "process_flow"

SCHEMA_VERSION: Final = 1
#: The reasons a page is Not Read. The same words the derived Not Read items use.
REASON_UNREADABLE: Final = "The page could not be read."
REASON_FAILED: Final = "Extraction failed after retries."
#: A page longer than one extraction request may carry (P03_MAX_PAGE_CHARS). It is never cut.
REASON_TOO_LONG: Final = "The page is longer than one request can carry."
ACTOR: Final = "local"

PageStatus = Literal["read", "not_read"]
PageMode = Literal["text", "vision"]
CallStatus = Literal["done", "failed", "cancelled"]
StageKey = Literal["assembled", "linked", "items", "roles", "rules", "raci"]


class _Stored(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


# --- the page text --------------------------------------------------------------------------------


class StoredLine(_Stored):
    text: str
    #: The block kind the line came from, or "text" for a line of a text layer.
    kind: str


class StoredRegion(_Stored):
    description: str
    reason: str


class StoredPage(_Stored):
    """One page the analysis read. `lines` is the text the model is shown and a quote is checked
    against. A page that is Not Read has a `reason`; a text page whose extraction failed keeps its
    lines, and a page that could not be read from its image has none."""

    page_no: int = Field(ge=1)
    #: How the page was read, or None for a page that could not be read at all.
    mode: PageMode | None
    status: PageStatus
    reason: str | None = None
    lines: list[StoredLine] = Field(default_factory=list)
    serialiser_version: str
    #: How many regions p02 could not read ("partly read: n regions"). Their text is not in `lines`.
    partly_read_regions: int = Field(default=0, ge=0)
    unreadable_regions: list[StoredRegion] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    overall_confidence: Literal["High", "Medium", "Low"] | None = None
    #: A page read from an image waits for a person's check; a text page has no such state.
    verification: Literal["vision_spot_check_pending", "verified_by_human"] | None = None
    #: p02 said the page has nothing to transcribe (a title, a divider, a blank page).
    no_process_content: bool = False
    created_by: str | None = None
    run_id: str | None = None

    @property
    def text(self) -> str:
        return "\n".join(line.text for line in self.lines)


class PageTextFile(_Stored):
    schema_version: int = SCHEMA_VERSION
    pages: dict[str, dict[str, StoredPage]] = Field(default_factory=dict)

    def page(self, source_id: str, page_no: int) -> StoredPage | None:
        return self.pages.get(source_id, {}).get(str(page_no))

    def ordered(self, source_id: str) -> list[StoredPage]:
        """The pages of a source in page order. The file is written with sorted keys, which sorts
        "10" before "2", so a reader orders by the page number, never by the key."""
        return sorted(self.pages.get(source_id, {}).values(), key=lambda page: page.page_no)


# --- the state ------------------------------------------------------------------------------------


class Acknowledgement(_Stored):
    """A person acknowledged the pages that cannot be read (DIS-06): who, when, and which pages."""

    by: str
    at: str
    pages: dict[str, list[int]]


class CallRecord(_Stored):
    """An extraction call (p03.extract_evidence_units) and how it ended. A Retry runs again only
    the calls that did not end `done`."""

    call_id: str
    source_id: str
    pages: list[int]
    status: CallStatus
    reason: str | None = None
    run_id: str


class DiscoverState(_Stored):
    schema_version: int = SCHEMA_VERSION
    unread_acknowledged: Acknowledgement | None = None
    run_ids: list[str] = Field(default_factory=list)
    #: The capability map version the stored links were made against (R9), or None before linking.
    map_version: str | None = None
    calls: list[CallRecord] = Field(default_factory=list)
    #: Which later stages are complete, and the units they were made from.
    completed: list[StageKey] = Field(default_factory=list)
    inputs_fingerprint: str | None = None


# --- stages, lanes, open items --------------------------------------------------------------------


class StageRecord(_Stored):
    id: str
    temp_id: str
    name: str
    name_origin: Literal["source wording", "HCLTech label"]
    basis: Literal["Stated", "Inferred"]
    confidence: Literal["High", "Medium", "Low"]
    why: str
    unit_ids: list[str]
    verification: Literal["verified", "rejected"]
    #: Why a rejected stage was rejected: rule names and positions, never document text.
    reasons: list[str] = Field(default_factory=list)
    provenance: Literal["Automated"] = "Automated"
    origin: Literal["live"] = "live"
    created_by: str
    run_id: str


class LaneRecord(_Stored):
    id: str
    temp_id: str
    name: str
    #: A lane belongs to one master process in this version, so no variant is named (plan 3b).
    variant: str | None = None
    unit_ids: list[str]
    #: Other names the source gives the same role (p03.propose_stages_and_lanes version 3).
    aliases: list[str] = Field(default_factory=list)
    #: The lane name is exact words from a cited unit (verified by script), so its basis is Stated;
    #: the prompt returns no confidence for a lane, so it is "Not recorded" (non-negotiable 1).
    basis: Literal["Stated"] = "Stated"
    confidence: Literal["Not recorded"] = "Not recorded"
    verification: Literal["verified", "rejected"]
    reasons: list[str] = Field(default_factory=list)
    provenance: Literal["Automated"] = "Automated"
    origin: Literal["live"] = "live"
    created_by: str
    run_id: str


class DisputeRecord(_Stored):
    topic: str
    unit_ids: list[str]


class StagesFile(_Stored):
    schema_version: int = SCHEMA_VERSION
    stages: list[StageRecord]
    disputes: list[DisputeRecord] = Field(default_factory=list)


class LanesFile(_Stored):
    schema_version: int = SCHEMA_VERSION
    lanes: list[LaneRecord]


class CitedUnit(_Stored):
    unit_id: str
    source_id: str
    location: str


class ItemEdit(_Stored):
    """A person changed a Not Supplied item's disposition (FND-11, DIS-07): who, when, from what to
    what, and the reason they gave. The model's own proposal stays on the item as it was."""

    at: str
    actor: str
    from_disposition: str | None
    to_disposition: Literal["Needed", "Decide"]
    reason: str


class OpenItemRecord(_Stored):
    """A model-proposed open item that passed its checks. Only Not Supplied and Difference are
    stored (DIS-42). A Difference is never resolved here, and its precedence is labelled "precedence
    not provided" because no issue or precedence rank is collected in this version (plan V6)."""

    id: str
    kind: Literal["Not Supplied", "Difference"]
    status: Literal["open"] = "open"
    #: Not Supplied: the document's name as the unit writes it. Difference: the topic.
    name: str
    cited: list[CitedUnit]
    why: str | None = None
    #: Not Supplied. The model's proposal, kept as proposed; a reviewer edits it later.
    disposition_proposal: Literal["Needed", "Decide"] | None = None
    disposition: Literal["Needed", "Decide"] | None = None
    #: A person's changes to the disposition, oldest first, each with its reason (M5b).
    edits: list[ItemEdit] = Field(default_factory=list)
    unit_a: str | None = None
    unit_b: str | None = None
    what_differs: str | None = None
    current_per_precedence: Literal["none"] | None = None
    #: "precedence not provided" on every stored Difference (V6).
    precedence: str | None = None
    precedence_note: str | None = None
    severity_proposal: Literal["High", "Medium", "Low"] | None = None
    severity_criteria: str | None = None
    interpretation: str | None = None
    basis: Literal["Inferred"] = "Inferred"
    #: Automated until a person changes the disposition; then Edited (M5 review, finding 10).
    provenance: Literal["Automated", "Edited"] = "Automated"
    origin: Literal["live"] = "live"
    created_by: str
    run_id: str


class OpenItemsFile(_Stored):
    schema_version: int = SCHEMA_VERSION
    items: list[OpenItemRecord]


# --- the version records of the approved baseline ------------------------------------------------

NOT_RECORDED: Final = "Not recorded"
#: A count that was not recorded says so; it is never 0 (non-negotiable 1).
Count = int | Literal["Not recorded"]


class VersionCounts(_Stored):
    sources: Count
    pages: Count
    units: Count
    steps: Count
    flows: Count
    stages: Count
    lanes: Count


class DiscoverVersionRecord(_Stored):
    """The version record of an approved Process Map baseline (DIS-37, as FRM-18 for Frame)."""

    version: str
    date: str
    status: Literal["approved"] = "approved"
    confirmed_by: str
    confirmed_at: str
    mode: Literal["reference", "live"]
    #: The capability map version the links were made against, or "Not recorded".
    map_version: str
    sources_used: list[str]
    counts: VersionCounts
    frozen: list[str]
    not_built: list[str]
    checks_run: list[str]


class VersionsFile(_Stored):
    schema_version: int = SCHEMA_VERSION
    versions: list[DiscoverVersionRecord] = Field(default_factory=list)
    #: The label of the draft opened after an approval, until the next approval; else None.
    draft: str | None = None


# --- not read, as the derived items need it -------------------------------------------------------


class NotReadPages(_Stored):
    """Pages that are Not Read, by source: `unreadable` (the file or the image could not be read)
    and `failed` (extraction failed after retries). Computed from the stored records and nothing is
    stored; the derived open items take these two maps."""

    unreadable: dict[str, list[int]]
    failed: dict[str, list[int]]
    #: Pages longer than one request can carry; their own reason is kept (finding 6).
    too_long: dict[str, list[int]] = Field(default_factory=dict)


_PAGES: Final = TypeAdapter(PageTextFile)
_STATE: Final = TypeAdapter(DiscoverState)
_STAGES: Final = TypeAdapter(StagesFile)
_LANES: Final = TypeAdapter(LanesFile)
_ITEMS: Final = TypeAdapter(OpenItemsFile)
_VERSIONS: Final = TypeAdapter(VersionsFile)


class DiscoverStore:
    def __init__(self, repository: Repository, *, clock: Clock = utc_now) -> None:
        self._repository = repository
        self._clock = clock

    # --- plumbing ---------------------------------------------------------------------------------

    def _raw(self, initiative_id: str, name: str) -> JsonValue | None:
        """A records file as stored, or None when there is none yet. A missing initiative raises
        RecordNotFound."""
        try:
            return self._repository.read_records(initiative_id, name)
        except RecordNotFound as error:
            if error.what == "initiative":
                raise
            return None

    @staticmethod
    def _parse[T](initiative_id: str, name: str, adapter: TypeAdapter[T], raw: JsonValue) -> T:
        try:
            return adapter.validate_python(raw)
        except ValidationError:
            raise RecordUnreadable(
                f"{initiative_id}/records/{name}.json",
                "its content does not fit the expected shape",
            ) from None

    def _read[T](self, initiative_id: str, name: str, adapter: TypeAdapter[T], empty: T) -> T:
        """A records file, or `empty` when there is none yet. A file that exists and does not fit
        its shape raises RecordUnreadable and is left as it was."""
        raw = self._raw(initiative_id, name)
        return empty if raw is None else self._parse(initiative_id, name, adapter, raw)

    def _write[T](self, initiative_id: str, name: str, adapter: TypeAdapter[T], value: T) -> None:
        data: JsonValue = adapter.dump_python(value, mode="json")
        self._repository.write_records(initiative_id, name, data)

    # --- page text --------------------------------------------------------------------------------

    def read_page_text(self, initiative_id: str) -> PageTextFile:
        return self._read(initiative_id, PAGE_TEXT_FILE, _PAGES, PageTextFile())

    def put_pages(self, initiative_id: str, source_id: str, pages: Sequence[StoredPage]) -> None:
        """Add or replace pages of one source, in one write."""
        with initiative_lock(initiative_id):
            current = self.read_page_text(initiative_id)
            merged = dict(current.pages.get(source_id, {}))
            for page in pages:
                merged[str(page.page_no)] = page
            self._write(
                initiative_id,
                PAGE_TEXT_FILE,
                _PAGES,
                PageTextFile(pages={**current.pages, source_id: merged}),
            )

    # --- state ------------------------------------------------------------------------------------

    def read_state(self, initiative_id: str) -> DiscoverState:
        return self._read(initiative_id, STATE_FILE, _STATE, DiscoverState())

    def update_state(
        self, initiative_id: str, change: Callable[[DiscoverState], DiscoverState]
    ) -> DiscoverState:
        """Read the state, apply `change`, write it. `change` is pure and quick."""
        with initiative_lock(initiative_id):
            updated = change(self.read_state(initiative_id))
            self._write(initiative_id, STATE_FILE, _STATE, updated)
            return updated

    def acknowledge_unread(self, initiative_id: str, pages: Mapping[str, Sequence[int]]) -> None:
        """Record that the person acknowledged these unread pages (DIS-06): who ("local"), when."""
        record = Acknowledgement(
            by=ACTOR,
            at=self._clock(),
            pages={source: sorted(set(numbers)) for source, numbers in sorted(pages.items())},
        )
        self.update_state(
            initiative_id, lambda state: state.model_copy(update={"unread_acknowledged": record})
        )

    def record_run(self, initiative_id: str, run_id: str) -> None:
        def change(state: DiscoverState) -> DiscoverState:
            if run_id in state.run_ids:
                return state
            return state.model_copy(update={"run_ids": [*state.run_ids, run_id]})

        self.update_state(initiative_id, change)

    def record_calls(self, initiative_id: str, calls: Sequence[CallRecord]) -> None:
        """Add or replace extraction calls by id, keeping the order they were first recorded."""

        def change(state: DiscoverState) -> DiscoverState:
            by_id = {call.call_id: call for call in state.calls}
            for call in calls:
                by_id[call.call_id] = call
            return state.model_copy(update={"calls": list(by_id.values())})

        self.update_state(initiative_id, change)

    def mark_complete(
        self,
        initiative_id: str,
        stage: StageKey,
        *,
        fingerprint: str | None = None,
        map_version: str | None = None,
    ) -> None:
        def change(state: DiscoverState) -> DiscoverState:
            done = state.completed if stage in state.completed else [*state.completed, stage]
            updates: dict[str, object] = {"completed": done}
            if fingerprint is not None:
                updates["inputs_fingerprint"] = fingerprint
            if map_version is not None:
                updates["map_version"] = map_version
            return state.model_copy(update=updates)

        self.update_state(initiative_id, change)

    # --- stages, lanes, items ---------------------------------------------------------------------

    def read_stages(self, initiative_id: str) -> StagesFile | None:
        raw = self._raw(initiative_id, STAGES_FILE)
        return None if raw is None else self._parse(initiative_id, STAGES_FILE, _STAGES, raw)

    def write_stages(self, initiative_id: str, stages: StagesFile) -> None:
        self._write(initiative_id, STAGES_FILE, _STAGES, stages)

    def read_lanes(self, initiative_id: str) -> LanesFile | None:
        raw = self._raw(initiative_id, LANES_FILE)
        return None if raw is None else self._parse(initiative_id, LANES_FILE, _LANES, raw)

    def write_lanes(self, initiative_id: str, lanes: LanesFile) -> None:
        self._write(initiative_id, LANES_FILE, _LANES, lanes)

    def read_open_items(self, initiative_id: str) -> OpenItemsFile:
        return self._read(initiative_id, OPEN_ITEMS_FILE, _ITEMS, OpenItemsFile(items=[]))

    def write_open_items(self, initiative_id: str, items: OpenItemsFile) -> None:
        self._write(initiative_id, OPEN_ITEMS_FILE, _ITEMS, items)

    # --- version records --------------------------------------------------------------------------

    def read_versions(self, initiative_id: str) -> VersionsFile:
        return self._read(initiative_id, VERSIONS_FILE, _VERSIONS, VersionsFile())

    def write_versions(self, initiative_id: str, versions: VersionsFile) -> None:
        """One atomic write: the records and the open draft change together or not at all."""
        self._write(initiative_id, VERSIONS_FILE, _VERSIONS, versions)

    # --- units ------------------------------------------------------------------------------------

    def units(self, initiative_id: str, kind: str) -> list[Unit]:
        return self._repository.list_units(initiative_id, kind)

    def replace_units(self, initiative_id: str, kind: str, units: Sequence[Unit]) -> None:
        self._repository.replace_units(initiative_id, kind, units)

    # --- not read ---------------------------------------------------------------------------------

    def not_read_pages(
        self, initiative_id: str, inventory: Mapping[str, Sequence[PageRecord]]
    ) -> NotReadPages:
        """The pages that are Not Read. A page the inventory could not load or draw is unreadable;
        so is a page vision said it could not read. A page whose extraction failed after retries is
        failed. A page that reads on a Retry is no longer listed."""
        stored = self.read_page_text(initiative_id)
        unreadable: dict[str, set[int]] = {}
        failed: dict[str, set[int]] = {}
        too_long: dict[str, set[int]] = {}
        for source_id, pages in inventory.items():
            for record in pages:
                if record.kind == "unreadable":
                    unreadable.setdefault(source_id, set()).add(record.page_no)
        for source_id, by_page in stored.pages.items():
            for page in by_page.values():
                if page.status != "not_read":
                    continue
                bucket = (
                    failed
                    if page.reason == REASON_FAILED
                    else too_long
                    if page.reason == REASON_TOO_LONG
                    else unreadable
                )
                bucket.setdefault(source_id, set()).add(page.page_no)
        return NotReadPages(
            unreadable={source: sorted(numbers) for source, numbers in sorted(unreadable.items())},
            failed={source: sorted(numbers) for source, numbers in sorted(failed.items())},
            too_long={source: sorted(numbers) for source, numbers in sorted(too_long.items())},
        )


__all__ = [
    "ACTOR",
    "KIND_EVIDENCE",
    "KIND_FLOW",
    "KIND_STEP",
    "REASON_FAILED",
    "REASON_TOO_LONG",
    "REASON_UNREADABLE",
    "Acknowledgement",
    "CallRecord",
    "VERSIONS_FILE",
    "CitedUnit",
    "DiscoverState",
    "DiscoverVersionRecord",
    "DiscoverStore",
    "DisputeRecord",
    "ItemEdit",
    "LaneRecord",
    "LanesFile",
    "NotReadPages",
    "OpenItemRecord",
    "OpenItemsFile",
    "PageTextFile",
    "StageRecord",
    "StagesFile",
    "StoredLine",
    "StoredPage",
    "StoredRegion",
    "VersionCounts",
    "VersionsFile",
]
