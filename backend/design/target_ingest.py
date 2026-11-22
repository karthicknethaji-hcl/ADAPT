"""Adding target documents (spec 06 DSV-05 to DSV-07; spec 02 AIS-15).

A target document is a PDF about the target solution. It goes in its own collection
(`target_sources`,
ids T1, T2, ...), with its own page inventory (`target_pages`), and its file in the initiative's
uploads under a name that starts with its id. It is never added to Discover's `sources`, so it never
counts as as-is evidence, never changes the as-is fingerprint and never marks an approved Discover
stale (M7 amendment D).

The checks and the page inventory are Discover's (`check_bytes`, `inventory_pages`): a file that is
not a PDF, is encrypted, has no pages or is too large is refused whole, and nothing is stored.
"""

import hashlib
import logging
from pathlib import Path
from typing import Final

from pydantic import JsonValue, TypeAdapter

from design.models import RECORD_TARGET_PAGES, RECORD_TARGET_SOURCES
from discover.errors import AllowListUnreadable, NoSuchSource, SourceRefused
from discover.guard import DEFAULT_ALLOW_LIST_PATH, is_synthetic, load_allow_list
from discover.ingest import coverage_of, display_name, stored_name
from discover.locks import initiative_lock
from discover.models import PageRecord, PagesFile, SourceCoverage, SourceRecord, SourcesFile
from discover.pdf_pages import check_bytes, inventory_pages
from repository.clock import Clock, utc_now
from repository.errors import RecordNotFound
from repository.interface import Repository

logger = logging.getLogger(__name__)
_SOURCES: Final = TypeAdapter(SourcesFile)
_PAGES: Final = TypeAdapter(PagesFile)
ID_PREFIX: Final = "T"


class TargetIngest:
    def __init__(
        self,
        repository: Repository,
        *,
        clock: Clock = utc_now,
        allow_list_path: Path = DEFAULT_ALLOW_LIST_PATH,
    ) -> None:
        self._repository = repository
        self._clock = clock
        self._allow_list_path = allow_list_path

    def _read(self, initiative_id: str, name: str) -> JsonValue | None:
        self._repository.get_initiative(initiative_id)
        try:
            return self._repository.read_records(initiative_id, name)
        except RecordNotFound:
            return None

    def _sources_file(self, initiative_id: str) -> SourcesFile:
        raw = self._read(initiative_id, RECORD_TARGET_SOURCES)
        return (
            SourcesFile(last_number=0, sources=[]) if raw is None else _SOURCES.validate_python(raw)
        )

    def _pages_file(self, initiative_id: str) -> PagesFile:
        raw = self._read(initiative_id, RECORD_TARGET_PAGES)
        return PagesFile(pages={}) if raw is None else _PAGES.validate_python(raw)

    def list_sources(self, initiative_id: str) -> list[SourceRecord]:
        """The target documents in the order they were added."""
        return list(self._sources_file(initiative_id).sources)

    def get_source(self, initiative_id: str, source_id: str) -> SourceRecord:
        for source in self._sources_file(initiative_id).sources:
            if source.id == source_id:
                return source
        raise NoSuchSource(source_id)

    def inventory(self, initiative_id: str) -> dict[str, tuple[PageRecord, ...]]:
        pages = self._pages_file(initiative_id).pages
        return {source: tuple(records) for source, records in pages.items()}

    def coverage(self, initiative_id: str) -> list[SourceCoverage]:
        inventory = self._pages_file(initiative_id).pages
        return [
            coverage_of(source.id, inventory.get(source.id, []))
            for source in self._sources_file(initiative_id).sources
        ]

    def _is_synthetic(self, sha256: str) -> bool:
        try:
            return is_synthetic(sha256, load_allow_list(self._allow_list_path))
        except AllowListUnreadable:
            logger.warning(
                "The list of synthetic files could not be read; the file counts as real."
            )
            return False

    def add(self, initiative_id: str, file_name: str, data: bytes | bytearray) -> SourceRecord:
        """Add one PDF as a target document. Raises SourceRefused; nothing is stored then."""
        check_bytes(data)
        sha256 = hashlib.sha256(data).hexdigest()
        pages = inventory_pages(data)
        with initiative_lock(initiative_id):
            sources = self._sources_file(initiative_id)
            for existing in sources.sources:
                if existing.sha256 == sha256:
                    raise SourceRefused(f"This file is already added as {existing.id}.")
            source_id = f"{ID_PREFIX}{sources.last_number + 1}"
            record = SourceRecord(
                id=source_id,
                file_name=display_name(file_name),
                stored_name=stored_name(source_id, file_name),
                sha256=sha256,
                role="Target",
                pages=len(pages),
                size_bytes=len(data),
                added_at=self._clock(),
                synthetic=self._is_synthetic(sha256),
            )
            all_pages = self._pages_file(initiative_id).pages | {source_id: pages}
            self._repository.write_upload(initiative_id, record.stored_name, data)
            self._repository.write_records(
                initiative_id,
                RECORD_TARGET_PAGES,
                _PAGES.dump_python(PagesFile(pages=all_pages), mode="json"),
            )
            self._repository.write_records(
                initiative_id,
                RECORD_TARGET_SOURCES,
                _SOURCES.dump_python(
                    SourcesFile(
                        last_number=sources.last_number + 1, sources=[*sources.sources, record]
                    ),
                    mode="json",
                ),
            )
        return record


__all__ = ["ID_PREFIX", "TargetIngest"]
