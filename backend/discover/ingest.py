"""Adding sources to an initiative (spec 05 DIS-02 to 05; spec 02 AIS-15; M5 plan section 5).

What `add_source` does, in this order, and what is kept when it stops:
1. Refuse a file that is not a PDF (by its bytes, not its name), is encrypted, has no pages, is over
   the size or page bound, or is already a source of the initiative (same SHA-256). Nothing is
   stored and no source id is used.
2. Take the next source id (S1, S2, ...). The counter only goes up, so an id is never reused.
3. Write the file under the initiative's uploads, then the page inventory, then the source list. The
   source exists only once the source list names it, so a write that fails part way leaves at most
   an upload or an inventory entry no source points to, and the same call can be made again: the
   counter was not advanced, so it gets the same id and writes the same files over those.

Counts shown on screen (pages read as text, to be read from images, cannot be read) are computed
here by code from the stored inventory. Nothing here calls a network service. No HTTP route is
added in this slice.
"""

import hashlib
import logging
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Final

from pydantic import JsonValue, TypeAdapter

from discover.errors import AllowListUnreadable, NoSuchSource, RoleRefused, SourceRefused
from discover.guard import DEFAULT_ALLOW_LIST_PATH, is_synthetic, load_allow_list
from discover.locks import initiative_lock
from discover.models import (
    DEFAULT_ROLE,
    ROLES,
    CoverageReport,
    PageRecord,
    PagesFile,
    Role,
    SourceCoverage,
    SourceRecord,
    SourcesFile,
)
from discover.pdf_pages import check_bytes, inventory_pages
from repository.clock import Clock, utc_now
from repository.errors import RecordNotFound
from repository.interface import Repository
from repository.models import NOT_RECORDED

SOURCES_FILE: Final = "sources"
PAGES_FILE: Final = "pages"
MAX_DISPLAY_NAME_CHARS: Final = 255
# [P] The repository allows 128, but a Windows path is limited to 260 characters in all (data
# folder, initiative folder, uploads and this name), so a long name is cut earlier. The full name is
# kept in the source record.
MAX_STORED_NAME_CHARS: Final = 80
logger = logging.getLogger(__name__)

_UNSAFE: Final = re.compile(r"[^A-Za-z0-9._-]+")
_CONTROL: Final = re.compile(r"[\x00-\x1f\x7f]")
_SOURCES: Final = TypeAdapter(SourcesFile)
_PAGES: Final = TypeAdapter(PagesFile)


def _base_name(file_name: str) -> str:
    """The last part of a name given with either kind of separator, so a path is never kept."""
    return file_name.replace("\\", "/").rsplit("/", 1)[-1]


def display_name(file_name: str) -> str:
    """The name as given, without a path or control characters. A blank name is "Not recorded"."""
    cleaned = " ".join(_CONTROL.sub(" ", _base_name(file_name)).split())
    return cleaned[:MAX_DISPLAY_NAME_CHARS] or NOT_RECORDED


def stored_name(source_id: str, file_name: str) -> str:
    """`<source id>_<safe name>.pdf`: letters, digits, dots, hyphens and underscores only, at most
    80 long, so a name taken from a file cannot carry a separator or a device name into a path. The
    extension is always .pdf: the content, not the name, decided this is a PDF."""
    base = _base_name(file_name)
    stem = base[: -len(".pdf")] if base.lower().endswith(".pdf") else base
    safe = _UNSAFE.sub("_", stem).strip("._-") or "file"
    room = MAX_STORED_NAME_CHARS - len(source_id) - len("_") - len(".pdf")
    return f"{source_id}_{safe[:room].rstrip('._-') or 'file'}.pdf"


class DiscoverIngest:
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

    # --- reading ------------------------------------------------------------------------------

    def _read(self, initiative_id: str, name: str) -> JsonValue | None:
        """A records file, or None when there is none yet. A missing initiative still raises
        RecordNotFound; a file that exists and does not fit its shape raises RecordUnreadable."""
        self._repository.get_initiative(initiative_id)
        try:
            return self._repository.read_records(initiative_id, name)
        except RecordNotFound:
            return None

    def _sources_file(self, initiative_id: str) -> SourcesFile:
        raw = self._read(initiative_id, SOURCES_FILE)
        return (
            SourcesFile(last_number=0, sources=[]) if raw is None else _SOURCES.validate_python(raw)
        )

    def _pages_file(self, initiative_id: str) -> PagesFile:
        raw = self._read(initiative_id, PAGES_FILE)
        return PagesFile(pages={}) if raw is None else _PAGES.validate_python(raw)

    def list_sources(self, initiative_id: str) -> list[SourceRecord]:
        """The sources in the order they were added."""
        return list(self._sources_file(initiative_id).sources)

    def get_source(self, initiative_id: str, source_id: str) -> SourceRecord:
        for source in self._sources_file(initiative_id).sources:
            if source.id == source_id:
                return source
        raise NoSuchSource(source_id)

    def list_pages(self, initiative_id: str, source_id: str) -> list[PageRecord]:
        """The page inventory of one source, in page order."""
        self.get_source(initiative_id, source_id)
        return list(self._pages_file(initiative_id).pages.get(source_id, []))

    # --- adding -------------------------------------------------------------------------------

    def _is_synthetic(self, sha256: str) -> bool:
        try:
            return is_synthetic(sha256, load_allow_list(self._allow_list_path))
        except AllowListUnreadable:
            logger.warning(
                "The list of synthetic files could not be read; the file counts as real."
            )
            return False

    def add_source(
        self, initiative_id: str, file_name: str, data: bytes | bytearray
    ) -> SourceRecord:
        """Add one PDF as a source with the role As-Is. Raises SourceRefused (nothing stored)."""
        check_bytes(data)
        sha256 = hashlib.sha256(data).hexdigest()
        pages = inventory_pages(data)  # refuses an encrypted, empty or over-long file whole
        with initiative_lock(initiative_id):
            sources = self._sources_file(initiative_id)
            for existing in sources.sources:
                if existing.sha256 == sha256:
                    raise SourceRefused(f"This file is already added as {existing.id}.")
            source_id = f"S{sources.last_number + 1}"
            record = SourceRecord(
                id=source_id,
                file_name=display_name(file_name),
                stored_name=stored_name(source_id, file_name),
                sha256=sha256,
                role=DEFAULT_ROLE,
                pages=len(pages),
                size_bytes=len(data),
                added_at=self._clock(),
                synthetic=self._is_synthetic(sha256),
            )
            all_pages = self._pages_file(initiative_id).pages | {source_id: pages}
            self._repository.write_upload(initiative_id, record.stored_name, data)
            self._repository.write_records(
                initiative_id,
                PAGES_FILE,
                _PAGES.dump_python(PagesFile(pages=all_pages), mode="json"),
            )
            self._write_sources(
                initiative_id,
                SourcesFile(
                    last_number=sources.last_number + 1, sources=[*sources.sources, record]
                ),
            )
        return record

    def _write_sources(self, initiative_id: str, sources: SourcesFile) -> None:
        self._repository.write_records(
            initiative_id, SOURCES_FILE, _SOURCES.dump_python(sources, mode="json")
        )

    def set_role(self, initiative_id: str, source_id: str, role: str) -> SourceRecord:
        """Change a source's role. Raises NoSuchSource or RoleRefused; nothing is changed then."""
        if role not in ROLES:
            raise RoleRefused(ROLES)
        with initiative_lock(initiative_id):
            sources = self._sources_file(initiative_id)
            changed: SourceRecord | None = None
            updated: list[SourceRecord] = []
            for source in sources.sources:
                if source.id == source_id:
                    changed = source.model_copy(update={"role": _as_role(role)})
                    updated.append(changed)
                else:
                    updated.append(source)
            if changed is None:
                raise NoSuchSource(source_id)
            self._write_sources(
                initiative_id, SourcesFile(last_number=sources.last_number, sources=updated)
            )
            return changed

    # --- counts -------------------------------------------------------------------------------

    def coverage(self, initiative_id: str) -> CoverageReport:
        """Pages read as text, to be read from images and cannot be read, per source and in total,
        computed from the stored inventory (DIS-04)."""
        sources = self._sources_file(initiative_id).sources
        inventory = self._pages_file(initiative_id).pages
        per_source = [coverage_of(source.id, inventory.get(source.id, [])) for source in sources]
        return CoverageReport(
            pages_total=sum(c.pages_total for c in per_source),
            read_as_text=sum(c.read_as_text for c in per_source),
            read_from_images=sum(c.read_from_images for c in per_source),
            cannot_be_read=sum(c.cannot_be_read for c in per_source),
            per_source=per_source,
        )


def _as_role(role: str) -> Role:
    for known in ROLES:
        if known == role:
            return known
    raise RoleRefused(ROLES)


def coverage_of(source_id: str, pages: Sequence[PageRecord]) -> SourceCoverage:
    """The three counts of one source. Every page is in exactly one of them."""
    image_pages = [p.page_no for p in pages if p.kind == "no_text"]
    unreadable_pages = [p.page_no for p in pages if p.kind == "unreadable"]
    return SourceCoverage(
        source_id=source_id,
        pages_total=len(pages),
        read_as_text=sum(1 for p in pages if p.kind == "text"),
        read_from_images=len(image_pages),
        cannot_be_read=len(unreadable_pages),
        image_pages=image_pages,
        unreadable_pages=unreadable_pages,
    )
