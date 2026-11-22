"""Read a PDF page by page with PyMuPDF: the page inventory and page images (spec 02 AIS-15 to 17,
4.9; M5 plan R4 and V9).

Rules:
- A file is refused whole, with a plain reason and no partial result, if it is not a PDF (decided
  by the `%PDF-` marker at the start of the bytes, never by a file name), is encrypted, has no
  pages, or is over the size or page bound. Nothing is kept for a refused file.
- Every page gets a record. A page whose text has fewer than NO_TEXT_LAYER_MIN_CHARS non-whitespace
  characters is "no_text" (queued for vision), and so is a page with fewer than
  SPARSE_TEXT_MAX_CHARS characters and pictures beyond the slide background covering at least
  PICTURE_MIN_SHARE of the page: its process is a picture. A page PyMuPDF cannot load or draw is
  "unreadable" and is listed, never skipped.
- A page wider or taller than MAX_PAGE_SIDE_POINTS is "unreadable" (listed, never skipped) and is
  not drawn; a page image has at most MAX_RENDER_PIXELS pixels, drawn at a lower resolution when
  needed.
- Bounded, deterministic, no network. The content of the file is data: it is parsed, never run, and
  any instruction in its text is just text here.
"""

import math
from typing import Any, Final, Literal

import pymupdf

from discover.config import (
    MAX_PAGE_SIDE_POINTS,
    MAX_PAGES_PER_SOURCE,
    MAX_RENDER_PIXELS,
    MAX_UPLOAD_BYTES,
    NO_TEXT_LAYER_MIN_CHARS,
    PICTURE_MIN_SHARE,
    RENDER_DPI,
    SPARSE_TEXT_MAX_CHARS,
)
from discover.errors import PageNotRendered, SourceRefused
from discover.models import PageRecord

PDF_MARKER: Final = b"%PDF-"
NOT_A_PDF: Final = "Only PDF files can be added in this version."
# [P] During the inventory each page is also drawn once at a very low resolution, only to prove
# PyMuPDF can draw it: a page that loads and gives text but cannot be drawn would fail later at
# vision, and "cannot be read" means cannot be loaded or drawn (M5 plan R4).
CHECK_DPI: Final = 16
# What PyMuPDF raises for a damaged file or page: its own file error is a RuntimeError, and the
# underlying MuPDF errors derive from FzErrorBase.
_PYMUPDF_FAILURES: Final = (RuntimeError, ValueError, pymupdf.mupdf.FzErrorBase)

pymupdf.TOOLS.mupdf_display_errors(False)  # type: ignore[no-untyped-call]  # PyMuPDF is partly untyped


def check_bytes(data: bytes | bytearray) -> None:
    """The cheap refusals that need no parsing: size, then the PDF marker."""
    if len(data) > MAX_UPLOAD_BYTES:
        raise SourceRefused(
            f"This file is larger than {MAX_UPLOAD_BYTES // (1024 * 1024)} MB. It was not added."
        )
    if not data.startswith(PDF_MARKER):
        raise SourceRefused(NOT_A_PDF)


def _open(data: bytes | bytearray) -> Any:
    """An open document that passed every whole-file check. The caller closes it.

    PyMuPDF's classes are only partly typed, so a document and a page are typed Any here and every
    value taken from them is given its type where it is used."""
    check_bytes(data)
    try:
        doc: Any = pymupdf.open(stream=data, filetype="pdf")  # type: ignore[no-untyped-call]
    except _PYMUPDF_FAILURES:
        raise SourceRefused("This file could not be read as a PDF. It was not added.") from None
    try:
        if doc.is_encrypted or doc.needs_pass:
            raise SourceRefused("This PDF is encrypted. Remove the protection and add it again.")
        if doc.page_count == 0:
            raise SourceRefused("This PDF has no pages. It was not added.")
        if doc.page_count > MAX_PAGES_PER_SOURCE:
            raise SourceRefused(
                f"This PDF has more than {MAX_PAGES_PER_SOURCE} pages. It was not added."
            )
    except SourceRefused:
        doc.close()
        raise
    return doc


def _load_page(doc: Any, index: int) -> Any:
    return doc.load_page(index)


def _too_large(page: Any) -> bool:
    """A page wider or taller than MAX_PAGE_SIDE_POINTS is not drawn or read (finding 6)."""
    rect = page.rect
    return bool(rect.width > MAX_PAGE_SIDE_POINTS or rect.height > MAX_PAGE_SIDE_POINTS)


def render_dpi(width_points: float, height_points: float) -> int:
    """RENDER_DPI, or lower when a page drawn at it would have more than MAX_RENDER_PIXELS."""
    scale = RENDER_DPI / 72
    pixels = width_points * scale * height_points * scale
    if pixels <= MAX_RENDER_PIXELS:
        return RENDER_DPI
    return max(1, int(RENDER_DPI * math.sqrt(MAX_RENDER_PIXELS / pixels)))


def _largest_image_share(page: Any) -> tuple[int, float]:
    """(number of embedded images, the largest one's area over the page area). The area is the part
    of the image inside the page. Both are figures only."""
    page_area = abs(page.rect)
    images = page.get_images(full=True)
    largest = 0.0
    for image in images:
        for rect in page.get_image_rects(image[0]):
            largest = max(largest, abs(rect & page.rect))
    share = round(largest / page_area, 4) if page_area > 0 else 0.0
    return len(images), share


def _picture_share(page: Any) -> float:
    """The area of the pictures placed on the page beyond the largest one, over the page area. The
    largest is taken to be the slide background, so what is left is a diagram or a form drawn as an
    image. Each placement counts, inside the page only. A figure; the rule is in `_kind_of`."""
    page_area = abs(page.rect)
    if page_area <= 0:
        return 0.0
    shares: list[float] = sorted(
        (
            float(abs(pymupdf.Rect(info["bbox"]) & page.rect)) / page_area  # type: ignore[no-untyped-call]
            for info in page.get_image_info()
        ),
        reverse=True,
    )
    return round(float(sum(shares[1:])), 4)


def _kind_of(text_chars: int, picture_share: float) -> Literal["text", "no_text"]:
    """No usable text layer, or a short one with a large picture: read from the image."""
    if text_chars < NO_TEXT_LAYER_MIN_CHARS:
        return "no_text"
    if text_chars < SPARSE_TEXT_MAX_CHARS and picture_share >= PICTURE_MIN_SHARE:
        return "no_text"
    return "text"


def _inspect(doc: Any, page_no: int) -> PageRecord:
    try:
        page = _load_page(doc, page_no - 1)
        if _too_large(page):
            return PageRecord(
                page_no=page_no,
                text_chars=0,
                kind="unreadable",
                image_count=0,
                largest_image_share=0.0,
            )
        text: str = page.get_text("text")
        text_chars = len("".join(text.split()))
        image_count, share = _largest_image_share(page)
        picture_share = _picture_share(page)
        page.get_pixmap(dpi=CHECK_DPI, alpha=False)
    except _PYMUPDF_FAILURES:
        return PageRecord(
            page_no=page_no, text_chars=0, kind="unreadable", image_count=0, largest_image_share=0.0
        )
    return PageRecord(
        page_no=page_no,
        text_chars=text_chars,
        kind=_kind_of(text_chars, picture_share),
        image_count=image_count,
        largest_image_share=share,
        picture_share=picture_share,
    )


def inventory_pages(data: bytes | bytearray) -> list[PageRecord]:
    """One record per page, in page order. Raises SourceRefused for a file that is refused whole."""
    doc = _open(data)
    try:
        return [_inspect(doc, page_no) for page_no in range(1, doc.page_count + 1)]
    finally:
        doc.close()


def render_page_png(data: bytes, page_no: int) -> bytes:
    """The page as a PNG at RENDER_DPI. `page_no` is the physical page, 1-based. Raises
    SourceRefused for a file refused whole, PageNotRendered for a page that cannot be drawn."""
    doc = _open(data)
    try:
        if not 1 <= page_no <= doc.page_count:
            raise PageNotRendered(page_no)
        try:
            page = _load_page(doc, page_no - 1)
            if _too_large(page):
                raise PageNotRendered(page_no)
            dpi = render_dpi(page.rect.width, page.rect.height)
            png: bytes = page.get_pixmap(dpi=dpi, alpha=False).tobytes("png")
            return png
        except _PYMUPDF_FAILURES:
            raise PageNotRendered(page_no) from None
    finally:
        doc.close()
