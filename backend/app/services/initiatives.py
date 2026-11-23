"""The initiatives Home shows: list, rename, delete (spec 03 HOM-03 to HOM-13; M2 change request).

Home reads one derived file, the index (spec 03 section 6), so it does not open every initiative's
units on every load. The index is a CACHE: the initiative files stay the source of truth, an entry
is used only while its updated_at AND the repository's change marker both equal the initiative's
own, and a missing, unreadable or stale index is simply rebuilt. Every write by the app moves
updated_at (the repository touches it); the marker also moves when a file is edited by hand, so a
damaged file shows as unreadable at once instead of being hidden behind a cached entry.

The reference initiative cannot be renamed or deleted (HOM-12). The check runs inside the change
that writes, under the initiative's lock, so nothing can slip between the check and the write.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Final

from pydantic import BaseModel, ConfigDict, JsonValue, ValidationError

from app.schemas import HomeEntry, LoadSummary, UnreadableEntry
from app.services import progress
from app.services.origin import has_live_content
from deliverables.facts import read_facts
from deliverables.rows import ready_count
from design.store import DesignStore
from discover import approve as discover_approve
from discover.stores import DiscoverStore
from frame.store import MapStore
from repository.errors import RecordNotFound, RecordUnreadable, RepositoryError, WriteFailed
from repository.interface import Repository, UnreadableInitiative
from repository.models import InitiativeRecord

logger = logging.getLogger(__name__)

INDEX_NAME: Final = "home_index"
# 2: has_map. 3: marker. 4: capabilities. 5: Frame. 6: Discover. 7: M8. 8: M9, one open-item total.
INDEX_VERSION: Final = 8
MAX_NAME_CHARS: Final = 120

PROTECTED_MESSAGE: Final = (
    "{name} is the reference initiative, the fallback for the demo. It cannot be renamed or "
    "deleted. Nothing was changed."
)


BUSY_MESSAGE: Final = (
    "{name} has a run in progress. Cancel it or wait for it to end, then delete the initiative. "
    "Nothing was deleted."
)


class InitiativeBusy(Exception):
    """An initiative with a run in progress was asked to be deleted. Nothing was deleted."""


class InitiativeProtected(Exception):
    """The reference initiative was asked to be renamed or deleted. Nothing was changed."""


class NameRefused(Exception):
    """A name was refused. The message says why and that the name was not changed."""


@dataclass(frozen=True)
class Listing:
    entries: list[HomeEntry]
    unreadable: list[UnreadableEntry]


class _IndexRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    updated_at: str
    marker: str
    entry: HomeEntry


class _IndexFile(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    version: int
    entries: dict[str, _IndexRecord]


class InitiativeService:
    def __init__(
        self,
        repository: Repository,
        *,
        is_busy: Callable[[str], bool] | None = None,
        computed_open_items: Callable[[str], int | None] | None = None,
        stored_open_items: Callable[[str], int | None] | None = None,
        open_item_total: Callable[[str], int | None] | None = None,
    ) -> None:
        self._repository = repository
        # The computed open-item count of an initiative (Not Read plus Outside the Map), or None
        # while it has not been computed (M5 plan R12). Discover answers it; with none given the
        # count stays "Not recorded".
        self._computed_open_items = computed_open_items
        # The stored open items of an analysed live initiative (Not Supplied and Difference items
        # in its own file, not units), or None when it has none stored (M5 end-to-end check, O3).
        # With none given, the recorded count is the open_item units alone.
        self._stored_open_items = stored_open_items
        # The ONE open-item count (M9): when given, Home shows it, the same number the Overview, the
        # Deliverables list and the Gaps and Questions tab show; the recorded and computed counts
        # above are then not used. None from it is "Not recorded" (FND-06).
        self._open_item_total = open_item_total
        # Whether an initiative has a run in progress (M3). Asked before a delete, so a run is not
        # left writing into a folder that was removed under it.
        self._is_busy = is_busy

    # --- listing ------------------------------------------------------------------------------

    def listing(self) -> Listing:
        """Every initiative, in id order. One that cannot be read is listed apart and never hides
        the others (spec 03 section 5.4, Partial). Raises DataFolderUnreadable."""
        loads = self._repository.list_initiatives()
        cached = self._read_index()
        entries: list[HomeEntry] = []
        unreadable: list[UnreadableEntry] = []
        fresh: dict[str, _IndexRecord] = {}
        for load in loads:
            if isinstance(load, UnreadableInitiative):
                unreadable.append(
                    UnreadableEntry(folder=load.folder, path=load.path, reason=load.reason)
                )
                continue
            record = load.record
            try:
                marker = self._repository.change_marker(record.id)
            except RecordNotFound:
                continue  # deleted while the list was being built: it is gone, so it is not listed
            except RecordUnreadable as error:
                unreadable.append(
                    UnreadableEntry(folder=record.id, path=error.path, reason=error.reason)
                )
                continue
            known = cached.get(record.id)
            if known is not None and (known.updated_at, known.marker) == (
                record.updated_at,
                marker,
            ):
                entry: HomeEntry | None = known.entry
            else:
                entry = self._build_or_note(record, unreadable)
            if entry is None:
                continue
            entries.append(entry)
            fresh[record.id] = _IndexRecord(
                updated_at=record.updated_at, marker=marker, entry=entry
            )
        if fresh != cached:
            self._write_index(fresh)
        return Listing(entries, unreadable)

    def known_entry(self, initiative_id: str) -> HomeEntry:
        """One initiative from the Home index when nothing of it has changed since the entry was
        built (the same test the listing makes: updated_at and the change marker), else rebuilt and
        remembered. For a screen that needs the entry beside other heavy reads (M9: the Overview
        rebuilt it, and the open-item count with it, on every read). Raises as `entry` does."""
        record = self._repository.get_initiative(initiative_id)
        marker = self._repository.change_marker(initiative_id)
        known = self._read_index().get(initiative_id)
        if known is not None and (known.updated_at, known.marker) == (record.updated_at, marker):
            return known.entry
        return self.entry(initiative_id)

    def entry(self, initiative_id: str) -> HomeEntry:
        """One initiative, rebuilt from its files (never from the cache). Raises RecordNotFound or
        RecordUnreadable."""
        record = self._repository.get_initiative(initiative_id)
        marker = self._repository.change_marker(initiative_id)  # before building: never newer
        entry = self._build(record)
        self._remember(record, marker, entry)
        return entry

    # --- changes ------------------------------------------------------------------------------

    def rename(self, initiative_id: str, name: str) -> HomeEntry:
        """Save a new name (HOM-10). Raises NameRefused (empty, too long or not printable),
        InitiativeProtected, RecordNotFound, RecordUnreadable or WriteFailed. Nothing changed."""
        cleaned = name.strip()
        if not cleaned:
            raise NameRefused("Enter a name for the initiative. The name was not changed.")
        if len(cleaned) > MAX_NAME_CHARS:
            raise NameRefused(
                f"The name is longer than {MAX_NAME_CHARS} characters. The name was not changed."
            )
        if not cleaned.isprintable():
            raise NameRefused(
                "The name has a character that cannot be shown, such as a line break. "
                "The name was not changed."
            )

        def change(record: InitiativeRecord) -> InitiativeRecord:
            if record.reference:
                raise InitiativeProtected(PROTECTED_MESSAGE.format(name=record.name))
            return record.model_copy(update={"name": cleaned})

        self._repository.update_initiative(initiative_id, change)
        return self.entry(initiative_id)

    def delete(self, initiative_id: str) -> str | None:
        """Remove an initiative and its uploads (HOM-11). Returns None when all of it went, or what
        could not be removed yet (it goes when the app next starts). Raises InitiativeProtected,
        RecordNotFound, RecordUnreadable or DeleteFailed (then nothing was removed). Raises
        InitiativeBusy while a run of the initiative is in progress."""
        record = self._repository.get_initiative(initiative_id)
        if record.reference:
            raise InitiativeProtected(PROTECTED_MESSAGE.format(name=record.name))
        if self._is_busy is not None and self._is_busy(initiative_id):
            raise InitiativeBusy(BUSY_MESSAGE.format(name=record.name))
        leftover = self._repository.delete_initiative(initiative_id)
        self._forget(initiative_id)
        return leftover

    # --- building an entry --------------------------------------------------------------------

    def _build_or_note(
        self, record: InitiativeRecord, unreadable: list[UnreadableEntry]
    ) -> HomeEntry | None:
        try:
            return self._build(record)
        except RecordNotFound:
            # Deleted between the listing and now: it is gone, so it is not listed. The other
            # initiatives are still answered.
            return None
        except RecordUnreadable as error:
            unreadable.append(
                UnreadableEntry(folder=record.id, path=error.path, reason=error.reason)
            )
            return None

    def _build(self, record: InitiativeRecord) -> HomeEntry:
        facts = self._facts(record)
        phases = progress.phase_states(facts)
        next_step = progress.next_action(facts)
        return HomeEntry(
            id=record.id,
            name=record.name,
            industry=record.industry,
            badge="reference" if record.reference else "synthetic" if record.synthetic else None,
            live=has_live_content(self._repository, record.id),
            protected=record.reference,
            updated_at=record.updated_at,
            has_map=facts.has_map,
            capabilities=facts.capabilities,
            phases=list(phases),
            open_items=progress.open_item_count(facts, phases[1]),
            computed_open_items=progress.computed_open_item_count(facts, phases[1]),
            # The deliverables whose artefact is recorded and downloadable (M8; reverses M2 D5).
            deliverables=ready_count(read_facts(self._repository, record)),
            next=next_step,
            attention=progress.attention(next_step),
            load=_load_summary(record.load),
        )

    def _facts(self, record: InitiativeRecord) -> progress.InitiativeFacts:
        initiative_id = record.id
        store = MapStore(self._repository)
        capability_map = store.read_map(initiative_id)
        has_map = capability_map is not None
        confirmed = capability_map is not None and (
            capability_map.state == "confirmed" or bool(store.read_versions(initiative_id))
        )
        designed = DesignStore(self._repository)
        units = len(self._repository.list_units(initiative_id, "open_item"))
        stored = (
            self._stored_open_items(initiative_id) if self._stored_open_items is not None else None
        )
        return progress.InitiativeFacts(
            has_map=has_map,
            capabilities=len(capability_map.nodes) if capability_map is not None else None,
            # A map that was imported or supplied and is not confirmed shows Frame as "Supplied".
            map_supplied=(
                capability_map is not None
                and capability_map.mode in ("imported", "reference")
                and not confirmed
            ),
            baseline_confirmed=confirmed,  # a version record exists (FRM-18, M4)
            # A target solution was chosen (M7, DSV-04) and the fit-gap was confirmed (DSV-19).
            target_chosen=designed.read_target(initiative_id).profile is not None,
            fit_gap_reviewed=bool(designed.read_versions(initiative_id).versions),
            has_documents=bool(self._repository.list_uploads(initiative_id)),
            has_evidence=bool(self._repository.list_units(initiative_id, "evidence_unit")),
            # The Process Map baseline is approved and no later draft is open (DIS-37).
            findings_approved=discover_approve.is_frozen(
                DiscoverStore(self._repository).read_versions(initiative_id)
            ),
            open_items=(
                (self._open_item_total(initiative_id) or 0)
                if self._open_item_total is not None
                else units + (stored or 0)
            ),
            # A live initiative the analysis has stored nothing for: its items are not recorded
            # yet, which is not a count of 0 (FND-06).
            open_items_unrecorded=(
                self._open_item_total(initiative_id) is None
                if self._open_item_total is not None
                else (
                    self._stored_open_items is not None
                    and not record.reference
                    and stored is None
                    and units == 0
                )
            ),
            computed_open_items=(
                None
                if self._open_item_total is not None
                else (
                    self._computed_open_items(initiative_id)
                    if self._computed_open_items is not None
                    else None
                )
            ),
        )

    # --- the index ----------------------------------------------------------------------------

    def _read_index(self) -> dict[str, _IndexRecord]:
        raw: JsonValue | None = self._repository.read_cache(INDEX_NAME)
        if raw is None:
            return {}
        try:
            index = _IndexFile.model_validate(raw)
        except ValidationError:
            return {}  # unreadable or from another version: rebuilt below
        return index.entries if index.version == INDEX_VERSION else {}

    def _write_index(self, entries: dict[str, _IndexRecord]) -> None:
        index = _IndexFile(version=INDEX_VERSION, entries=entries)
        try:
            self._repository.write_cache(INDEX_NAME, index.model_dump(mode="json"))
        except (WriteFailed, RepositoryError) as error:
            # Only a cache: Home still shows the right answer and rebuilds next time.
            logger.warning("The Home index could not be written (%s).", error.__class__.__name__)

    def _remember(self, record: InitiativeRecord, marker: str, entry: HomeEntry) -> None:
        entries = self._read_index()
        entries[record.id] = _IndexRecord(updated_at=record.updated_at, marker=marker, entry=entry)
        self._write_index(entries)

    def _forget(self, initiative_id: str) -> None:
        entries = self._read_index()
        if entries.pop(initiative_id, None) is not None:
            self._write_index(entries)


def _load_summary(load: dict[str, JsonValue] | None) -> LoadSummary | None:
    if load is None:
        return None
    state = load.get("state")
    problems = load.get("problems")
    return LoadSummary(
        state="incomplete" if state == "incomplete" else "loaded",
        problems=[item for item in problems if isinstance(item, str)]
        if isinstance(problems, list)
        else [],
    )
