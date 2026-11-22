"""Stored records and views of Discover ingest (spec 05 DIS-02 to 05; spec 02 AIS-15).

`records/sources.json` holds a SourcesFile; `records/pages.json` holds a PagesFile (per source, one
PageRecord per physical page). Counts shown to the user are computed from these by code."""

from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field

PageKind = Literal["text", "no_text", "unreadable"]
Role = Literal["As-Is", "Reference", "Target", "Brief"]
ROLES: Final[tuple[Role, ...]] = ("As-Is", "Reference", "Target", "Brief")
DEFAULT_ROLE: Final[Role] = "As-Is"


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class PageRecord(_Frozen):
    """One page of a source. `page_no` is the physical page, 1-based (never the printed label).

    kind: "text" has a usable text layer; "no_text" has fewer than NO_TEXT_LAYER_MIN_CHARS
    non-whitespace characters, or a short text layer with a large picture, and goes to vision;
    "unreadable" could not be loaded or drawn.
    `largest_image_share` is the largest embedded image's area over the page area, a figure only
    (the V9 data). `picture_share` is the area of the images beyond the largest one (the slide
    background) over the page area; with a short text layer it sends the page to vision
    (SPARSE_TEXT_MAX_CHARS, PICTURE_MIN_SHARE). A page stored before it existed reads 0."""

    page_no: int = Field(ge=1)
    text_chars: int = Field(ge=0)
    kind: PageKind
    image_count: int = Field(ge=0)
    largest_image_share: float = Field(ge=0)
    picture_share: float = Field(default=0.0, ge=0)


class SourceRecord(_Frozen):
    """One added file (DIS-02). `file_name` is the name as given, cleaned for display;
    `stored_name` is the file under the initiative's uploads. `synthetic` is true only if the
    SHA-256 is in the committed allow-list (R1)."""

    id: str
    file_name: str
    stored_name: str
    sha256: str
    role: Role
    pages: int = Field(ge=1)
    size_bytes: int = Field(ge=1)
    added_at: str
    synthetic: bool


class SourcesFile(_Frozen):
    """`last_number` is the highest source number ever given out, so an id is never reused."""

    last_number: int = Field(ge=0)
    sources: list[SourceRecord]


class PagesFile(_Frozen):
    pages: dict[str, list[PageRecord]]


class SourceCoverage(_Frozen):
    """Pages of one source by how they will be read (DIS-04), computed from the inventory."""

    source_id: str
    pages_total: int
    read_as_text: int
    read_from_images: int
    cannot_be_read: int
    image_pages: list[int]
    unreadable_pages: list[int]


class CoverageReport(_Frozen):
    pages_total: int
    read_as_text: int
    read_from_images: int
    cannot_be_read: int
    per_source: list[SourceCoverage]
