"""Page text of a page read from an image: p02 blocks to lines (M5 plan section 3a; spec 02 4.3).

The model describes an image-only page as blocks (p02.transcribe_page). Everything after that works
on TEXT, so the blocks are written out as page text by this module, by fixed rules, and the version
of the rules is stored with the page. Same blocks in, same lines out.

The rules (plan 3a, followed literally):
- heading, paragraph, callout, form field, signature line, other and diagram box become their text,
  on one line.
- a list keeps its own line breaks: each of its lines is a line.
- a table becomes one line per row, the cells joined with " | ".
- a connector becomes "<from> → <to>" built from the two box texts. An end the model left out is
  written "[unclear]". The word "connector" is never written. A connector that has a printed
  label (version 2 of p02: Yes, No) ends with it in brackets: "<from> → <to> (<label>)".
- a diagram box drawn in a lane (version 2 of p02) starts with the lane in square brackets,
  "[<lane>] <box text>", so the lane stays with the box when the text is read line by line. The
  lane is outside the box's own words: a quote is the box text, and a quote check still finds it
  in the line.
- a block marked covered or illegible gets " [illegible]" appended.
- p02's unreadable regions and notes are NOT put in the text. The page record stores them and the
  screen says "partly read: n regions".

Each line carries the KIND of the block it came from, so the line a quote starts on can be named
(A1) and a quote on a drawn arrow can be told apart (A2). The kind is a reviewer aid, never a
location.

Small decisions taken here, each [P] (a proposal, not agreed):
- [P] A block with no text of its own is left out, unless it is marked illegible: it is then the one
  line "[illegible]", so a damaged block is not silently missing.
- [P] "[illegible]" is appended to EVERY line a marked block produces (a list or a table has
  several), so a quote taken from any of its lines carries the marker and is rejected.
- [P] A table with no rows falls back to its own text as one line; a table that has rows does not
  use its text (it is a caption the rows do not need).
- [P] A connector with a blank end is the same as a missing end: "[unclear]".
- [P] Whitespace inside a line is collapsed to single spaces; the words are never changed.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

from ai.verifiers.findings import Finding

SERIALISER_VERSION: Final = "serialise-2"
ILLEGIBLE_MARKER: Final = "[illegible]"
UNCLEAR_MARKER: Final = "[unclear]"
#: A quote holding either marker proves only that the model's own placeholder was found.
UNREADABLE_MARKERS: Final = (ILLEGIBLE_MARKER, UNCLEAR_MARKER)
ARROW: Final = "→"
#: The line kind of text taken from a PDF text layer (page_text.py).
TEXT_KIND: Final = "text"
CONNECTOR_KIND: Final = "connector"
MARKER_RULE: Final = "quote_ok"


@dataclass(frozen=True)
class Block:
    """One block of a p02 reply, as the serialiser reads it. `kind` is the reply's kind word."""

    kind: str
    text: str
    rows: tuple[tuple[str, ...], ...] | None = None
    from_text: str | None = None
    to_text: str | None = None
    covered_or_illegible: bool = False
    #: The header of the lane a diagram box is drawn in (p02 version 2), or None.
    lane: str | None = None
    #: The label printed on a connector (p02 version 2), or None.
    label: str | None = None


@dataclass(frozen=True)
class PageLine:
    text: str
    #: The block kind the line came from, or "text" for a line of a PDF text layer.
    kind: str


@dataclass(frozen=True)
class SerialisedPage:
    """The lines of one page, each with its kind, and the version of the rules that made them."""

    lines: tuple[PageLine, ...]
    version: str = SERIALISER_VERSION

    @property
    def text(self) -> str:
        """The page text as the model is shown it and as a quote is checked against it."""
        return "\n".join(line.text for line in self.lines)

    def kind_at(self, index: int | None) -> str | None:
        """The kind of line `index`, or None for no line."""
        if index is None or not 0 <= index < len(self.lines):
            return None
        return self.lines[index].kind


def tidy(text: str) -> str:
    """Whitespace collapsed to single spaces and trimmed. The words are never changed."""
    return " ".join(text.split())


def _end(text: str | None) -> str:
    cleaned = tidy(text or "")
    return cleaned if cleaned else UNCLEAR_MARKER


def _mark(lines: list[str], block: Block) -> list[str]:
    if not block.covered_or_illegible:
        return lines
    if not lines:
        return [ILLEGIBLE_MARKER]
    return [f"{line} {ILLEGIBLE_MARKER}" for line in lines]


def _block_lines(block: Block) -> list[str]:
    if block.kind == "connector":
        line = f"{_end(block.from_text)} {ARROW} {_end(block.to_text)}"
        label = tidy(block.label or "")
        return [f"{line} ({label})" if label else line]
    if block.kind == "table":
        rows = [" | ".join(tidy(cell) for cell in row) for row in (block.rows or ())]
        rows = [row for row in rows if row.replace("|", "").strip()]
        if rows:
            return rows
    if block.kind == "list":
        return [tidy(line) for line in block.text.splitlines() if tidy(line)]
    own = tidy(block.text)
    lane = tidy(block.lane or "")
    if block.kind == "diagram_box" and lane and own:
        return [f"[{lane}] {own}"]
    return [own] if own else []


def serialise_blocks(blocks: Sequence[Block]) -> SerialisedPage:
    """The lines of a page from its p02 blocks, in the order the model gave them."""
    lines: list[PageLine] = []
    for block in blocks:
        kind = block.kind
        lines.extend(PageLine(text, kind) for text in _mark(_block_lines(block), block))
    return SerialisedPage(tuple(lines))


def unreadable_marker_in(quote: str) -> bool:
    """True if the quote holds "[illegible]" or "[unclear]": it was taken from the model's own
    placeholder, not from the page."""
    lowered = quote.lower()
    return any(marker in lowered for marker in UNREADABLE_MARKERS)


def unreadable_marker_findings(quotes: Sequence[tuple[str, str]]) -> list[Finding]:
    """A finding for each (reference, quote) whose quote holds an unreadable-text marker. The rule
    is part of the quote check on a transcribed page (plan 3a), so it is reported under quote_ok.
    A reason names the rule, never the quote."""
    return [
        Finding(
            MARKER_RULE,
            "the quote holds the marker [illegible] or [unclear], so it was taken from a part of "
            "the page the model could not read",
            ref,
        )
        for ref, quote in quotes
        if unreadable_marker_in(quote)
    ]


__all__ = [
    "ARROW",
    "CONNECTOR_KIND",
    "ILLEGIBLE_MARKER",
    "SERIALISER_VERSION",
    "TEXT_KIND",
    "UNCLEAR_MARKER",
    "UNREADABLE_MARKERS",
    "Block",
    "PageLine",
    "SerialisedPage",
    "serialise_blocks",
    "tidy",
    "unreadable_marker_findings",
    "unreadable_marker_in",
]
