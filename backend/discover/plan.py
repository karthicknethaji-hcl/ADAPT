"""Splitting pages into P-03 calls (M5 plan section 3b).

One call carries consecutive pages of ONE source. It never splits a page and never mixes sources.
Whichever limit binds first ends the call: the page count (P03_MAX_PAGES_PER_CALL) or the input
size (P03_MAX_INPUT_CHARS). A page over the size limit is a call alone and is never cut. The
boundaries come from the source order, the page order, the page sizes and the two parameters only,
so the same input always gives the same calls, and the boundaries are stored on the run.

Small decisions taken here, each [P] (a proposal, not agreed):
- [P] The size of a page is the number of characters of its serialised text. The entry's own
  wrapper (source, location and mode) is not counted: it is the same for every page.
- [P] A gap ends a call: pages 4 and 6 are not consecutive when page 5 is not among the pages given
  (page 5 could not be read, or its call is already done). Pages of one call are therefore
  consecutive page numbers.
- [P] Call ids are X-<source>-<first page>-<last page> for an extraction call and
  T-<source>-<page> for a page transcription call; both are stable across a retry.
"""

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class PageInput:
    """A page to be extracted: its source, its physical page number and the size of its text."""

    source_id: str
    page_no: int
    chars: int


@dataclass(frozen=True)
class CallPlan:
    call_id: str
    source_id: str
    pages: tuple[int, ...]
    chars: int


def extract_call_id(source_id: str, first_page: int, last_page: int) -> str:
    return f"X-{source_id}-{first_page:03d}-{last_page:03d}"


def transcribe_call_id(source_id: str, page_no: int) -> str:
    return f"T-{source_id}-{page_no:03d}"


def plan_calls(pages: Sequence[PageInput], *, max_pages: int, max_chars: int) -> list[CallPlan]:
    """The calls for these pages, which must be in source order and then page order. Raises
    ValueError if a limit is below one, or the pages are not in order."""
    if max_pages < 1 or max_chars < 1:
        raise ValueError("both limits must be at least one")
    calls: list[CallPlan] = []
    current: list[PageInput] = []
    size = 0
    seen: set[str] = set()

    def close() -> None:
        nonlocal current, size
        if current:
            calls.append(
                CallPlan(
                    extract_call_id(current[0].source_id, current[0].page_no, current[-1].page_no),
                    current[0].source_id,
                    tuple(page.page_no for page in current),
                    size,
                )
            )
        current, size = [], 0

    previous: PageInput | None = None
    for page in pages:
        if previous is not None and page.source_id == previous.source_id:
            if page.page_no <= previous.page_no:
                raise ValueError("pages must be in page order within a source")
        elif page.source_id in seen:
            raise ValueError("the pages of one source must be together")
        seen.add(page.source_id)
        breaks = (
            not current
            or page.source_id != current[0].source_id
            or page.page_no != current[-1].page_no + 1
            or len(current) >= max_pages
            or size + page.chars > max_chars
        )
        if breaks:
            close()
        current.append(page)
        size += page.chars
        previous = page
    close()
    return calls


__all__ = ["CallPlan", "PageInput", "extract_call_id", "plan_calls", "transcribe_call_id"]
