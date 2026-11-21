"""The PDF download of a capability map (spec 04 FRM-21; M4 plan DR-1; design brief
docs/checks/M4b-pdf-design-brief.md).

Pure: nodes and facts in, bytes out. No file is written, no network is used, no clock is read.

What is chosen, and why:
- Library: ReportLab 5.1.0 (BSD-3-Clause), pinned and checked in backend/requirements.txt.
- Same bytes for the same map: every document is made with `invariant=1`, which fixes the creation
  date (1 January 2000, UTC) and takes the clock out of the document id. In that mode ReportLab
  derives the id from the title, author, subject and keywords only, so a content fingerprint (a
  SHA-256 of everything printed) is put in the keywords: different maps get different ids, and the
  same map always the same one. The one outside input is the SOURCE_DATE_EPOCH variable, which
  ReportLab honours when it is set (the reproducible-builds convention): the bytes are then the
  same on this machine, and the metadata date is that epoch. The date people read is the one on
  the pages, which the caller gives.
- Page: A4 landscape, 15 mm margins. Nothing, header and footer included, is printed in them.
- Text: the smallest size anywhere is 9 pt (ids and footer); body text is 10 pt; titles are 14 to
  18 pt. The page number is "Page n of N": the document is laid out twice, the first time only to
  count pages, which keeps N exact without any private ReportLab hook.
- Font: DejaVu Sans 2.35, regular and bold, bundled in backend/frame/fonts/ with its licence and
  the record of where it came from (NOTICE.txt). It is embedded (as a subset) in every file, and
  nothing is fetched. It covers Latin, Greek and Cyrillic. A character it lacks is replaced by
  U+FFFD, visible on the page, and page 1 says how many were replaced: never dropped silently.
  Control characters have no shape and are removed, as the workbook does.
- Safety: the text of a map is data (CLAUDE.md rule 5). ReportLab's Paragraph reads XML-like tags,
  so every text is escaped (& < >) before it reaches one: a node named "<b>x</b>" or "<para>" is
  printed as those characters, and cannot change the document.
- Nothing is faked: no score, effort or maturity. A blank reason is "Not recorded". The counts must
  equal the nodes given, or the build is refused.
"""

import hashlib
import threading
import unicodedata
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, replace
from io import BytesIO
from pathlib import Path
from typing import Any, Final
from xml.sax.saxutils import escape

from reportlab.lib.colors import HexColor, black  # type: ignore[import-untyped]
from reportlab.lib.enums import TA_RIGHT  # type: ignore[import-untyped]
from reportlab.lib.pagesizes import A4, landscape  # type: ignore[import-untyped]
from reportlab.lib.styles import ParagraphStyle  # type: ignore[import-untyped]
from reportlab.lib.units import mm  # type: ignore[import-untyped]
from reportlab.pdfbase import pdfmetrics  # type: ignore[import-untyped]
from reportlab.pdfbase.ttfonts import TTFont  # type: ignore[import-untyped]
from reportlab.platypus import (  # type: ignore[import-untyped]
    BaseDocTemplate,
    Frame,
    FrameBreak,
    KeepTogether,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from frame.workbook import (
    CONFIDENTIAL_MARKING,
    LEVELS,
    NOT_RECORDED,
    ExportAbout,
    ExportNode,
    export_order,
)

PRODUCT: Final = "Blueprint Studio"
DELIVERABLE: Final = "Capability Map"
PLACEHOLDER: Final = "\ufffd"
MIN_FONT_SIZE: Final = 9

REGULAR: Final = "DejaVuSans"
BOLD: Final = "DejaVuSans-Bold"
_FONT_DIR: Final = Path(__file__).resolve().parent / "fonts"

_PAGE: Final = landscape(A4)
_MARGIN: Final = 15 * mm
_CONTENT_WIDTH: Final = _PAGE[0] - 2 * _MARGIN
_GAP: Final = 3 * mm
_COLUMN_GUTTER: Final = 6 * mm
_COLUMNS: Final = 3

# The brand's navy (token "navy") for rules and headings; the panel border token for hairlines.
_NAVY: Final = HexColor("#003087")
_HAIRLINE: Final = HexColor("#D0D5E8")

_HYPOTHESIS: Final = (
    "Hypothesis.",
    "From industry knowledge, not from the client's documents. Not validated.",
)
_SUPPLIED: Final = ("Supplied model, imported as given.", "Not validated.")
_SUPPLIED_REFINED: Final = (
    "Supplied model, with items added by Refine with AI.",
    "The added items are from industry knowledge, not from the client's documents. Not validated.",
)
_NOT_VALIDATED: Final = "Not validated."

_ID_WIDTH: Final = 40 * mm
_NAME_WIDTH: Final = 118 * mm
_INDENT: Final = 5 * mm
_OVERVIEW_ID_WIDTH: Final = 14 * mm
_OVERVIEW_COUNT_WIDTH: Final = 9 * mm
_CELL_PAD: Final = 4


class PdfInputError(ValueError):
    """The PDF was not built because the input does not describe one consistent map."""


# --- The font -------------------------------------------------------------------------------

_fonts_lock = threading.Lock()
_supported: frozenset[int] | None = None


# Scripts that are written right to left or need their letters joined and reordered. The PDF library
# draws characters one by one in the order stored, with no shaping and no bidirectional ordering, so
# such a name would be drawn unjoined and the wrong way round. They are replaced and counted, like
# any character the font lacks, so the page says so (the notice on page 1) instead of being wrong.
_NEEDS_SHAPING: Final = (
    (0x0590, 0x08FF),  # Hebrew, Arabic, Syriac, Thaana, N'Ko, Samaritan, Mandaic, Arabic Extended
    (0x200E, 0x200F),  # left-to-right and right-to-left marks
    (0x202A, 0x202E),  # embedding and override controls
    (0x2066, 0x2069),  # isolates
    (0xFB1D, 0xFDFF),  # Hebrew and Arabic presentation forms
    (0xFE70, 0xFEFE),  # Arabic presentation forms B (not U+FEFF, a harmless mark)
)


def _needs_shaping(code: int) -> bool:
    return any(low <= code <= high for low, high in _NEEDS_SHAPING)


def _supported_characters() -> frozenset[int]:
    """Register the bundled font once, and return the characters both weights can draw."""
    global _supported
    with _fonts_lock:
        if _supported is None:
            regular = TTFont(REGULAR, str(_FONT_DIR / "DejaVuSans.ttf"))
            bold = TTFont(BOLD, str(_FONT_DIR / "DejaVuSans-Bold.ttf"))
            pdfmetrics.registerFont(regular)
            pdfmetrics.registerFont(bold)
            pdfmetrics.registerFontFamily(
                REGULAR, normal=REGULAR, bold=BOLD, italic=REGULAR, boldItalic=BOLD
            )
            both = frozenset(regular.face.charToGlyph) & frozenset(bold.face.charToGlyph)
            _supported = frozenset(code for code in both if not _needs_shaping(code))
        return _supported


class _Text:
    """Makes every text drawable, once, and counts what it had to replace.

    Whitespace of any kind becomes one space. Control characters are removed. Any other character
    the font lacks becomes PLACEHOLDER. What comes out is plain text: it is escaped for ReportLab's
    markup only where a Paragraph is built (see `_para`).
    """

    def __init__(self, supported: frozenset[int]) -> None:
        self._supported = supported
        self.replaced = 0

    def clean(self, text: str) -> str:
        spaced = "".join(
            " " if character.isspace() else character
            for character in text
            if character.isspace() or unicodedata.category(character) != "Cc"
        )
        shown: list[str] = []
        for character in " ".join(spaced.split()):
            if ord(character) in self._supported:
                shown.append(character)
            else:
                shown.append(PLACEHOLDER)
                self.replaced += 1
        return "".join(shown)

    def recorded(self, text: str | None) -> str:
        """The cleaned text, or "Not recorded" when nothing is left (rule 1)."""
        return (self.clean(text) if text is not None else "") or NOT_RECORDED


# --- What goes on the pages -----------------------------------------------------------------


@dataclass(frozen=True)
class _Row:
    """One node, ready to print. `key` and `parent_key` are the raw ids, used only to link nodes."""

    key: str
    parent_key: str | None
    id: str
    level: int
    name: str
    why: str


@dataclass(frozen=True)
class _Facts:
    initiative: str
    version: str
    state: str
    date: str
    band_lead: str
    band_rest: str
    source: str
    framework: str | None
    counts_line: str
    confidential: bool
    replaced: int


def _plural(count: int, one: str, many: str) -> str:
    return f"{count} {one if count == 1 else many}"


def counts_line(counts: dict[int, int]) -> str:
    """ "1 top level, 5 groups, 15 capabilities, 33 sub-capabilities": the screen's own wording."""
    return ", ".join(
        (
            _plural(counts.get(1, 0), "top level", "top levels"),
            _plural(counts.get(2, 0), "group", "groups"),
            _plural(counts.get(3, 0), "capability", "capabilities"),
            _plural(counts.get(4, 0), "sub-capability", "sub-capabilities"),
        )
    )


def _replaced_notice(count: int) -> str:
    """Page 1 says when a character was replaced, so a gap is never silent."""
    if count == 1:
        subject = "1 character in this map cannot be drawn in this PDF and appears"
    else:
        subject = f"{count} characters in this map cannot be drawn in this PDF and appear"
    return f"{subject} as {PLACEHOLDER}. The Excel download has the full text."


def _origin_sentence(note: str | None, live_items: bool = False) -> tuple[str, str]:
    if note == "Hypothesis":
        return _HYPOTHESIS
    if note == "Supplied":
        return _SUPPLIED_REFINED if live_items else _SUPPLIED
    return ("", _NOT_VALIDATED)


def _band(about: ExportAbout, version: str, frozen_on: str, baseline: str) -> tuple[str, str]:
    """The words of the state band: a bold lead and the rest. None of them reads as validated.
    The three texts are the cleaned version, freeze date ("" when none) and baseline version."""
    if about.state == "Hypothesis":
        return _HYPOTHESIS
    if about.state == "Supplied":
        return _SUPPLIED_REFINED if about.live_items else _SUPPLIED
    origin_lead, origin_rest = _origin_sentence(about.origin_note, about.live_items)
    origin = f"{origin_lead} {origin_rest}".strip()
    if about.state == "Baseline":
        if frozen_on:
            return (f"Baseline version {version}, frozen on {frozen_on}.", origin)
        return (f"Baseline version {version}. Frozen on: {NOT_RECORDED}.", origin)
    return (f"Version {version}, draft. Version {baseline} is the frozen baseline.", origin)


def _facts(
    about: ExportAbout, framework_line: str | None, counts: dict[int, int], text: _Text
) -> _Facts:
    """Every text of page 1 and of the header and footer, cleaned once."""
    version = text.recorded(about.version)
    frozen_on = text.clean(about.frozen_on) if about.frozen_on else ""
    baseline = text.recorded(about.baseline_version)
    lead, rest = _band(about, version, frozen_on, baseline)
    source: str
    if about.mode_badge != "Not applicable":
        source = about.mode_badge
    else:
        source = f"Imported model: {text.recorded(about.source_file)}"
    return _Facts(
        initiative=text.recorded(about.initiative),
        version=version,
        state=about.state,
        date=text.recorded(about.generated_on),
        band_lead=lead,
        band_rest=rest,
        source=source,
        framework=text.clean(framework_line) if framework_line else None,
        counts_line=counts_line(counts),
        confidential=about.confidential,
        replaced=0,
    )


def _rows(nodes: Sequence[ExportNode], text: _Text) -> list[_Row]:
    return [
        _Row(
            key=node.id,
            parent_key=node.parent_id,
            id=text.recorded(node.id),
            level=node.level,
            name=text.recorded(node.name),
            why=text.recorded(node.why),
        )
        for node in export_order(nodes)
    ]


def _check_counts(rows: Sequence[_Row], counts: dict[int, int]) -> None:
    found = {level: sum(1 for row in rows if row.level == level) for level in LEVELS}
    wrong = [level for level in LEVELS if counts.get(level, 0) != found[level]]
    if wrong:
        raise PdfInputError(
            "The counts given do not match the nodes given for level "
            f"{', '.join(str(level) for level in wrong)}. No PDF was made."
        )


# --- Styles and small pieces ----------------------------------------------------------------


def _style(
    name: str,
    size: float,
    *,
    bold: bool = False,
    colour: Any = black,
    align: int = 0,
    indent: float = 0,
) -> Any:
    return ParagraphStyle(
        name,
        fontName=BOLD if bold else REGULAR,
        fontSize=size,
        leading=round(size * 1.25, 1),
        textColor=colour,
        alignment=align,
        leftIndent=indent,
        splitLongWords=1,
    )


_PRODUCT_STYLE: Final = _style("product", 10, bold=True, colour=_NAVY)
_TITLE_STYLE: Final = _style("title", 18, bold=True, colour=_NAVY)
_INITIATIVE_STYLE: Final = _style("initiative", 14, bold=True)
_BODY_STYLE: Final = _style("body", 10)
_LABEL_STYLE: Final = _style("label", 10, bold=True)
_BAND_STYLE: Final = _style("band", 12)
_HEADING_STYLE: Final = _style("heading", 14, bold=True, colour=_NAVY)
_GROUP_STYLE: Final = _style("group", 10, bold=True, colour=_NAVY)
_SMALL_STYLE: Final = _style("small", MIN_FONT_SIZE)
_SMALL_RIGHT_STYLE: Final = _style("small-right", MIN_FONT_SIZE, align=TA_RIGHT)
_SMALL_BOLD_STYLE: Final = _style("small-bold", MIN_FONT_SIZE, bold=True)
_COUNT_STYLE: Final = _style("count", MIN_FONT_SIZE, align=TA_RIGHT)
_TABLE_HEAD_STYLE: Final = _style("table-head", 10, bold=True, colour=_NAVY)
_OUTLINE_ID_STYLES: Final = {
    level: _style(f"outline-id-{level}", MIN_FONT_SIZE, indent=(level - 1) * _INDENT)
    for level in LEVELS
}
_OUTLINE_NAME_STYLES: Final = {
    level: _style(f"outline-name-{level}", 10, bold=level <= 2) for level in LEVELS
}


def _para(text: str, style: Any) -> Any:
    """A Paragraph from plain text. The only way a node's text reaches ReportLab's markup."""
    return Paragraph(escape(text), style)


def _para_markup(parts: Sequence[tuple[str, bool]], style: Any) -> Any:
    """A Paragraph from pieces of plain text, each escaped, some bold. The tags are ours."""
    return Paragraph(
        "".join(f"<b>{escape(piece)}</b>" if bold else escape(piece) for piece, bold in parts),
        style,
    )


def _level(level: int) -> int:
    return min(max(level, LEVELS[0]), LEVELS[-1])


def _plain_table_style(extra: Sequence[tuple[Any, ...]] = ()) -> Any:
    return TableStyle(
        [
            # Every cell is a Paragraph, but a table that is asked to draw a plain string would use
            # Helvetica, which is not embedded. The bundled font is the only font in the file.
            ("FONTNAME", (0, 0), (-1, -1), REGULAR),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 1.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
            *extra,
        ]
    )


# --- Page 1 ---------------------------------------------------------------------------------


def _head(facts: _Facts, rows: Sequence[_Row]) -> list[Any]:
    """Everything on page 1 above the map: title and facts side by side, then the state band."""
    band = Table(
        [
            [
                _para_markup(
                    [
                        (facts.band_lead, True),
                        (f" {facts.band_rest}" if facts.band_rest else "", False),
                    ],
                    _BAND_STYLE,
                )
            ]
        ],
        colWidths=[_CONTENT_WIDTH],
        style=TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 1.5, black),
                ("FONTNAME", (0, 0), (-1, -1), REGULAR),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        ),
    )
    facts_rows: list[tuple[str, str]] = []
    roots = [row for row in rows if row.level == 1]
    if roots:
        facts_rows.append(("Top level", "; ".join(f"{root.id} {root.name}" for root in roots)))
    facts_rows.append(("Where it came from", facts.source))
    if facts.framework is not None:
        facts_rows.append(("Framework", facts.framework))
    facts_rows.append(("Counts", facts.counts_line))
    if facts.replaced:
        facts_rows.append(("Characters not shown", _replaced_notice(facts.replaced)))
    title_cell = [
        _para(PRODUCT, _PRODUCT_STYLE),
        _para(DELIVERABLE, _TITLE_STYLE),
        _para(facts.initiative, _INITIATIVE_STYLE),
        Spacer(1, 1 * mm),
        _para(f"Version: {facts.version}  \u00b7  Made on {facts.date}", _BODY_STYLE),
    ]
    facts_cell = [
        _para_markup([(f"{label}: ", True), (value, False)], _BODY_STYLE)
        for label, value in facts_rows
    ]
    title_width = _CONTENT_WIDTH * 0.42
    top = Table(
        [[title_cell, facts_cell]],
        colWidths=[title_width, _CONTENT_WIDTH - title_width],
        style=_plain_table_style(
            [("LEFTPADDING", (1, 0), (1, 0), 8 * mm), ("TOPPADDING", (0, 0), (-1, -1), 0)]
        ),
    )
    return [top, Spacer(1, 3 * mm), band, Spacer(1, 3 * mm)]


def _overview(rows: Sequence[_Row]) -> tuple[list[Any], list[Any]]:
    """The map on a page: the heading and note (full width) and one block per group (columns)."""
    children: dict[str, list[_Row]] = defaultdict(list)
    for row in rows:
        if row.parent_key is not None:
            children[row.parent_key].append(row)
    note = (
        "Each block is a group, with its capabilities under it. The number at the right is how "
        "many sub-capabilities (level 4) a capability holds; they are listed from the next page."
    )
    heading: list[Any] = [
        _para("The map on a page", _HEADING_STYLE),
        _para(note, _BODY_STYLE),
    ]
    groups = [row for row in rows if row.level == 2]
    if not groups:
        heading.append(_para("This map has no groups.", _BODY_STYLE))
    blocks: list[Any] = []
    name_width = _column_width() - _OVERVIEW_ID_WIDTH - _OVERVIEW_COUNT_WIDTH
    for group in groups:
        capabilities = [item for item in children[group.key] if item.level == 3]
        data: list[list[Any]] = [
            [_para_markup([(f"{group.id} ", False), (group.name, True)], _GROUP_STYLE), None, None]
        ]
        for capability in capabilities:
            below = sum(1 for item in children[capability.key] if item.level == 4)
            data.append(
                [
                    _para(capability.id, _SMALL_STYLE),
                    _para(capability.name, _BODY_STYLE),
                    _para(str(below), _COUNT_STYLE),
                ]
            )
        # A block moves to the next column whole; only a group taller than a column is split, and
        # then its heading row is repeated at the top of the part that continues.
        blocks.append(
            KeepTogether(
                [
                    Table(
                        data,
                        colWidths=[_OVERVIEW_ID_WIDTH, name_width, _OVERVIEW_COUNT_WIDTH],
                        repeatRows=1,
                        spaceBefore=2.5 * mm,
                        style=_plain_table_style(
                            [
                                ("SPAN", (0, 0), (-1, 0)),
                                ("LINEBELOW", (0, 0), (-1, 0), 0.75, _NAVY),
                                ("BOTTOMPADDING", (0, 0), (-1, 0), 2.5),
                            ]
                        ),
                    )
                ]
            )
        )
    return heading, blocks


def _column_width() -> float:
    width: float = (_CONTENT_WIDTH - _COLUMN_GUTTER * (_COLUMNS - 1)) / _COLUMNS
    return width


# --- Pages 2 and on -------------------------------------------------------------------------


def _outline(rows: Sequence[_Row]) -> list[Any]:
    """The detail: every node once, in tree order, indented by level: id, name, and why."""
    if not rows:
        return [_para("This map has no items.", _BODY_STYLE)]
    reason_width = _CONTENT_WIDTH - _ID_WIDTH - _NAME_WIDTH
    data: list[list[Any]] = [
        [
            _para("ID", _TABLE_HEAD_STYLE),
            _para("Name", _TABLE_HEAD_STYLE),
            _para("Why it is here", _TABLE_HEAD_STYLE),
        ]
    ]
    commands: list[tuple[Any, ...]] = [
        ("LINEBELOW", (0, 0), (-1, 0), 0.75, _NAVY),
        ("LINEBELOW", (0, 1), (-1, -1), 0.25, _HAIRLINE),
    ]
    for index, row in enumerate(rows, start=1):
        level = _level(row.level)
        data.append(
            [
                _para(row.id, _OUTLINE_ID_STYLES[level]),
                _para(row.name, _OUTLINE_NAME_STYLES[level]),
                _para(row.why, _BODY_STYLE),
            ]
        )
        if level <= 2:
            commands.append(("LINEABOVE", (0, index), (-1, index), 0.75, _NAVY))
    return [
        _para("The detail", _HEADING_STYLE),
        Spacer(1, 1 * mm),
        _para(
            "Every item on the map, once, in map order. The indent shows the level.", _BODY_STYLE
        ),
        Spacer(1, 2 * mm),
        Table(
            data,
            colWidths=[_ID_WIDTH, _NAME_WIDTH, reason_width],
            repeatRows=1,
            style=_plain_table_style(
                [
                    ("LEFTPADDING", (0, 0), (-1, -1), _CELL_PAD),
                    ("RIGHTPADDING", (0, 0), (-1, -1), _CELL_PAD),
                    *commands,
                ]
            ),
        ),
        Spacer(1, 4 * mm),
        _para(f"End of the {DELIVERABLE}. {len(rows)} items listed.", _BODY_STYLE),
    ]


# --- The page furniture: header and footer on every page ------------------------------------


@dataclass(frozen=True)
class _Furniture:
    header: list[Any]
    header_height: float
    footer: Any
    footer_height: float
    footer_extra: list[Any]


def _furniture(facts: _Facts, pages: int | None, page: int | None = None) -> _Furniture:
    """Header and footer pieces and their heights. `page` is None while only measuring."""
    header = [
        _para_markup(
            [(PRODUCT, True), (f"  \u00b7  {DELIVERABLE}  \u00b7  {facts.initiative}", False)],
            _SMALL_STYLE,
        )
    ]
    footer_extra: list[Any] = []
    if facts.confidential:
        header.append(_para(CONFIDENTIAL_MARKING, _SMALL_BOLD_STYLE))
        footer_extra.append(_para(CONFIDENTIAL_MARKING, _SMALL_BOLD_STYLE))
    number = 1 if page is None else page
    page_text = f"Page {number} of {pages if pages is not None else number}"
    page_width = 32 * mm
    footer = Table(
        [
            [
                _para(
                    f"Version: {facts.version}  \u00b7  {facts.state}  \u00b7  {facts.date}",
                    _SMALL_STYLE,
                ),
                _para(page_text, _SMALL_RIGHT_STYLE),
            ]
        ],
        colWidths=[_CONTENT_WIDTH - page_width, page_width],
        style=_plain_table_style(),
    )
    header_height = sum(_height(piece, _CONTENT_WIDTH) for piece in header)
    footer_height = _height(footer, _CONTENT_WIDTH) + sum(
        _height(piece, _CONTENT_WIDTH) for piece in footer_extra
    )
    return _Furniture(header, header_height, footer, footer_height, footer_extra)


def _height(flowable: Any, width: float) -> float:
    measured: tuple[float, float] = flowable.wrap(width, 10_000)
    return float(measured[1])


def _draw_furniture(canvas: Any, facts: _Facts, pages: int | None) -> None:
    """Draw the header at the top margin and the footer at the bottom margin, with a navy rule on
    the side that faces the page body."""
    furniture = _furniture(facts, pages, int(canvas.getPageNumber()))
    top = _PAGE[1] - _MARGIN
    y = top
    for piece in furniture.header:
        y -= _height(piece, _CONTENT_WIDTH)
        piece.drawOn(canvas, _MARGIN, y)
    canvas.setStrokeColor(_NAVY)
    canvas.setLineWidth(0.75)
    canvas.line(_MARGIN, y - 2, _MARGIN + _CONTENT_WIDTH, y - 2)
    y = _MARGIN
    for piece in reversed(furniture.footer_extra):
        piece.drawOn(canvas, _MARGIN, y)
        y += _height(piece, _CONTENT_WIDTH)
    furniture.footer.drawOn(canvas, _MARGIN, y)
    y += _height(furniture.footer, _CONTENT_WIDTH)
    canvas.line(_MARGIN, y + 2, _MARGIN + _CONTENT_WIDTH, y + 2)


# --- The document ---------------------------------------------------------------------------


def _fingerprint(rows: Sequence[_Row], facts: _Facts) -> str:
    """A SHA-256 of everything that is printed, as 32 hex digits (see the module note on the id)."""
    return hashlib.sha256(repr((tuple(rows), facts)).encode("utf-8")).hexdigest()[:32]


def _render(rows: Sequence[_Row], facts: _Facts, pages: int | None) -> tuple[bytes, int]:
    """One layout pass. `pages` is the total to print in "Page n of N", or None for the first
    pass, which only counts. Returns the file and the number of pages it has."""
    measured = _furniture(facts, pages)
    body_top = _PAGE[1] - _MARGIN - measured.header_height - 2 - _GAP
    body_bottom = _MARGIN + measured.footer_height + 2 + _GAP
    body_height = body_top - body_bottom

    head = _head(facts, rows)
    head_height = sum(_height(piece, _CONTENT_WIDTH) for piece in head) + 1
    heading, blocks = _overview(rows)
    heading_height = sum(_height(piece, _CONTENT_WIDTH) for piece in heading) + 1
    top_height = head_height + heading_height
    column_top = body_top - top_height

    def frame(x: float, y: float, width: float, height: float, name: str) -> Any:
        return Frame(
            x,
            y,
            width,
            height,
            leftPadding=0,
            rightPadding=0,
            topPadding=0,
            bottomPadding=0,
            id=name,
        )

    column_width = _column_width()
    xs = [_MARGIN + n * (column_width + _COLUMN_GUTTER) for n in range(_COLUMNS)]
    first_frames = [frame(_MARGIN, body_top - top_height, _CONTENT_WIDTH, top_height, "top")]
    first_frames += [
        frame(x, body_bottom, column_width, column_top - body_bottom, f"first-{n}")
        for n, x in enumerate(xs)
    ]
    column_frames = [
        frame(x, body_bottom, column_width, body_height, f"column-{n}") for n, x in enumerate(xs)
    ]
    outline_frame = frame(_MARGIN, body_bottom, _CONTENT_WIDTH, body_height, "outline")

    seen: list[int] = []

    def on_page(canvas: Any, document: Any) -> None:
        seen.append(int(canvas.getPageNumber()))
        _draw_furniture(canvas, facts, pages)

    buffer = BytesIO()
    document = BaseDocTemplate(
        buffer,
        pagesize=_PAGE,
        leftMargin=_MARGIN,
        rightMargin=_MARGIN,
        topMargin=_MARGIN,
        bottomMargin=_MARGIN,
        title=f"{DELIVERABLE}: {facts.initiative}",
        author=PRODUCT,
        creator=PRODUCT,
        subject=DELIVERABLE,
        keywords=f"content fingerprint (SHA-256): {_fingerprint(rows, facts)}",
        invariant=1,
        initialFontName=REGULAR,
        initialFontSize=10,
        initialLeading=13,
    )
    document.addPageTemplates(
        [
            PageTemplate(id="first", frames=first_frames, onPage=on_page, pagesize=_PAGE),
            PageTemplate(id="columns", frames=column_frames, onPage=on_page, pagesize=_PAGE),
            PageTemplate(id="outline", frames=[outline_frame], onPage=on_page, pagesize=_PAGE),
        ]
    )
    story: list[Any] = [
        NextPageTemplate("columns"),
        *head,
        *heading,
        FrameBreak(),
        *blocks,
        NextPageTemplate("outline"),
        PageBreak(),
        *_outline(rows),
    ]
    document.build(story)
    data: bytes = buffer.getvalue()
    return data, max(seen, default=0)


def build_pdf(
    nodes: Sequence[ExportNode],
    about: ExportAbout,
    framework_line: str | None,
    counts: dict[int, int],
) -> bytes:
    """The PDF of a map: page 1 is the overview, the pages after it are the detail.

    `counts` is the nodes per level 1 to 4 as the screen shows them; it must equal what `nodes`
    holds, or PdfInputError is raised. `framework_line` is the screen's framework sentence for a
    generated map, or None. Same inputs, same bytes.
    """
    text = _Text(_supported_characters())
    rows = _rows(nodes, text)
    _check_counts(rows, counts)
    # `replaced` is only known once every text has been cleaned, so it is set last.
    facts = replace(_facts(about, framework_line, counts, text), replaced=text.replaced)
    _, pages = _render(rows, facts, None)
    data, final_pages = _render(rows, facts, pages)
    if final_pages != pages:
        raise PdfInputError("The page count changed between layout passes. No PDF was made.")
    return data
