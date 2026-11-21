"""Page text of a page that has a text layer (M5 plan section 3a, "the same line structure for text
pages"; spec 02 4.9).

A text page's lines are the lines of the PDF's own text layer, whitespace tidied, one entry per
line, every line of kind "text". The stored PDF is read through the repository (`read_upload`), and
the file is opened once for all the pages asked for, so a 100-page deck is parsed once.

A page location is "p. N": the PDF's physical page, 1-based, never the printed label (plan 3a).

Small decisions taken here, each [P] (a proposal, not agreed):
- [P] A line is the text between two line breaks of PyMuPDF's plain-text output, with runs of
  whitespace made single spaces. A line with nothing left is dropped. Nothing else is changed:
  hyphenation, case and punctuation stay as the file has them.
- [P] A page PyMuPDF cannot load now (it could when the inventory was made) is returned as None:
  the caller lists it as Not Read. It is never skipped and never an empty page.
"""

import re
from collections.abc import Collection
from typing import Any, Final

from discover.pdf_pages import _PYMUPDF_FAILURES, _load_page, _open
from discover.serialise import TEXT_KIND, PageLine, SerialisedPage, tidy
from repository.interface import Repository

_LOCATION: Final = re.compile(r"p\. (?P<page>[0-9]+)")


def page_location(page_no: int) -> str:
    """The location of a physical page, 1-based: "p. 6"."""
    return f"p. {page_no}"


def page_number(location: str) -> int | None:
    """The page number of a location "p. N", or None if it is not of that form."""
    found = _LOCATION.fullmatch(location)
    return int(found["page"]) if found else None


def serialise_text(text: str) -> SerialisedPage:
    """The lines of a text layer: one entry per line, whitespace tidied, empty lines dropped."""
    lines = [tidy(line) for line in text.splitlines()]
    return SerialisedPage(tuple(PageLine(line, TEXT_KIND) for line in lines if line))


def read_text_pages(data: bytes, page_numbers: Collection[int]) -> dict[int, SerialisedPage | None]:
    """The lines of each asked-for page of a PDF, by physical page number. A page that cannot be
    loaded is None. Raises SourceRefused for a file that is refused whole."""
    doc: Any = _open(data)
    pages: dict[int, SerialisedPage | None] = {}
    try:
        for page_no in sorted(set(page_numbers)):
            if not 1 <= page_no <= doc.page_count:
                pages[page_no] = None
                continue
            try:
                text: str = _load_page(doc, page_no - 1).get_text("text")
            except _PYMUPDF_FAILURES:
                pages[page_no] = None
                continue
            pages[page_no] = serialise_text(text)
    finally:
        doc.close()
    return pages


def read_source_text_pages(
    repository: Repository,
    initiative_id: str,
    stored_name: str,
    page_numbers: Collection[int],
) -> dict[int, SerialisedPage | None]:
    """Like `read_text_pages`, reading the stored PDF through the repository."""
    data = repository.read_upload(initiative_id, stored_name)
    return read_text_pages(data, page_numbers)


__all__ = [
    "page_location",
    "page_number",
    "read_source_text_pages",
    "read_text_pages",
    "serialise_text",
]
