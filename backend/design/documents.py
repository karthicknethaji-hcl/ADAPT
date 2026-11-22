"""The target documents and the target units, as Design reads them (spec 06 DSV-05 to DSV-07; spec
10
REF-07).

Three places can hold a target document, and none is as-is evidence:
- the `target_sources` collection, where Design adds them (ids T1, T2, ...), with the units its
  reading made in `target_unit`;
- a Discover source whose role is Target (a person set it there), with its units in `evidence_unit`;
- the reference initiative's recorded sources whose role is Target (1C and SWIFT; spec 10 section
4),
  with the 25 units of 1C in `evidence_unit`.

The set of target units is the union, minus every unit that was rejected. Reading the units of a
Discover or reference source again is never done here: they are shown as they were stored.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final

from pydantic import JsonValue

from design.models import KIND_TARGET_UNIT, NOT_RECORDED
from design.schemas import DocumentOut, ReadingOut
from design.target_ingest import TargetIngest
from design.target_store import TargetStore
from discover.ingest import DiscoverIngest
from discover.page_text import page_number
from discover.source_roles import REFERENCE_SOURCE_ROLES
from discover.stores import KIND_EVIDENCE
from repository.errors import RecordNotFound
from repository.interface import Repository
from repository.models import InitiativeRecord, Unit

TARGET: Final = "Target"


@dataclass(frozen=True)
class TargetSet:
    documents: list[DocumentOut]
    #: The units a line may cite: not rejected, from a Target source.
    units: list[Unit]
    reading: ReadingOut | None

    @property
    def by_id(self) -> dict[str, Unit]:
        return {unit.id: unit for unit in self.units}


def _counted(unit: Unit) -> bool:
    return unit.verification != "rejected" and unit.review != "rejected"


def _reference_documents(repository: Repository, initiative_id: str) -> list[DocumentOut]:
    try:
        raw = repository.read_records(initiative_id, "sources")
    except RecordNotFound:
        return []
    block = raw.get("sources") if isinstance(raw, dict) else raw
    rows: list[DocumentOut] = []
    for entry in block if isinstance(block, list) else []:
        if not isinstance(entry, dict):
            continue
        source_id = entry.get("id")
        if not isinstance(source_id, str) or REFERENCE_SOURCE_ROLES.get(source_id) != TARGET:
            continue
        recorded = entry.get("recorded")
        file_name = recorded.get("file") if isinstance(recorded, dict) else None
        pages = recorded.get("pages") if isinstance(recorded, dict) else None
        rows.append(
            DocumentOut(
                id=source_id,
                file=file_name if isinstance(file_name, str) else None,
                role=TARGET,
                pages=pages if isinstance(pages, str) else None,
                origin="reference",
                units=None,
            )
        )
    return rows


def _discover_documents(repository: Repository, initiative_id: str) -> list[DocumentOut]:
    ingest = DiscoverIngest(repository)
    try:
        sources = ingest.list_sources(initiative_id)
    except RecordNotFound:
        return []
    return [
        DocumentOut(
            id=source.id,
            file=source.file_name,
            role=TARGET,
            pages=str(source.pages),
            origin="discover",
            units=None,
        )
        for source in sources
        if source.role == TARGET
    ]


def target_source_ids(repository: Repository, record: InitiativeRecord) -> frozenset[str]:
    """The ids of every source that is a target document, wherever it is kept."""
    ids: set[str] = set()
    if record.reference:
        ids.update(row.id for row in _reference_documents(repository, record.id))
    else:
        ids.update(row.id for row in _discover_documents(repository, record.id))
    ids.update(source.id for source in TargetIngest(repository).list_sources(record.id))
    return frozenset(ids)


def _page_of(unit: Unit) -> int | None:
    return page_number(unit.location)


def _not_read(store: TargetStore, ingest: TargetIngest, initiative_id: str) -> dict[str, list[int]]:
    found = store.not_read_pages(initiative_id, ingest.inventory(initiative_id))
    merged: dict[str, set[int]] = {}
    for bucket in (found.unreadable, found.failed, found.too_long):
        for source, numbers in bucket.items():
            merged.setdefault(source, set()).update(numbers)
    return {source: sorted(numbers) for source, numbers in sorted(merged.items())}


def load_target_set(repository: Repository, record: InitiativeRecord) -> TargetSet:
    """The target documents, the units a line may cite, and what the reading did."""
    initiative_id = record.id
    ingest = TargetIngest(repository)
    store = TargetStore(repository)
    own_units = [u for u in store.units(initiative_id, KIND_EVIDENCE) if _counted(u)]
    foreign_ids = (
        {row.id for row in _reference_documents(repository, initiative_id)}
        if record.reference
        else {row.id for row in _discover_documents(repository, initiative_id)}
    )
    foreign_units = [
        unit
        for unit in repository.list_units(initiative_id, KIND_EVIDENCE)
        if unit.source_id in foreign_ids and _counted(unit)
    ]
    counts: dict[str, int] = {}
    for unit in [*own_units, *foreign_units]:
        counts[unit.source_id] = counts.get(unit.source_id, 0) + 1
    documents: list[DocumentOut] = []
    foreign_rows = (
        _reference_documents(repository, initiative_id)
        if record.reference
        else _discover_documents(repository, initiative_id)
    )
    for row in foreign_rows:
        documents.append(row.model_copy(update={"units": counts.get(row.id, 0)}))
    page_text = store.read_page_text(initiative_id)
    for source in ingest.list_sources(initiative_id):
        read = bool(page_text.pages.get(source.id))
        documents.append(
            DocumentOut(
                id=source.id,
                file=source.file_name,
                role=TARGET,
                pages=str(source.pages),
                origin="design",
                units=counts.get(source.id, 0) if read else None,
            )
        )
    return TargetSet(
        documents=documents,
        units=[*foreign_units, *own_units],
        reading=_reading(store, ingest, initiative_id, own_units),
    )


def _reading(
    store: TargetStore, ingest: TargetIngest, initiative_id: str, units: list[Unit]
) -> ReadingOut | None:
    sources = ingest.list_sources(initiative_id)
    page_text = store.read_page_text(initiative_id)
    if not sources or not any(page_text.pages.get(source.id) for source in sources):
        return None
    not_read = _not_read(store, ingest, initiative_id)
    lines = [
        f"{source}: page{'s' if len(numbers) != 1 else ''} {', '.join(str(n) for n in numbers)}"
        for source, numbers in not_read.items()
    ]
    count = len(units)
    sentence = f"{count} unit{'s' if count != 1 else ''} read from the target documents." + (
        " Pages that could not be read are listed below." if lines else ""
    )
    return ReadingOut(sentence=sentence, not_read=lines, units=count)


def pages_text(value: str | None) -> str:
    return value if value else NOT_RECORDED


def quotes_of(units: list[Unit]) -> Mapping[str, str]:
    return {unit.id: unit.excerpt for unit in units}


def page_label(unit: Unit) -> JsonValue:
    page = _page_of(unit)
    return f"page {page}" if page is not None else unit.location


__all__ = [
    "KIND_TARGET_UNIT",
    "TARGET",
    "TargetSet",
    "load_target_set",
    "pages_text",
    "quotes_of",
    "target_source_ids",
]
