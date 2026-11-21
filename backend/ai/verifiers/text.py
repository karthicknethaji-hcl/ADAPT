"""Quote verifiers (spec 02 section 4.3): norm, quote_ok, words_ok, location_ok.

Matching is by words, not by meaning. A quote that is found is not thereby correct: it only is not
invented. That limit is shown to the user, not hidden (spec 02 section 4.3, "Known limits").
"""

import re
from collections import Counter
from collections.abc import Mapping
from typing import Final

from ai.verifiers.findings import Finding

# A quote part shorter than this, once normalised, is too short to prove anything: it would be found
# on almost any page. Spec 02 section 4.3, quote_ok.
MIN_PART_CHARS: Final = 10

_CURLY_QUOTES: Final = str.maketrans({"‘": "'", "’": "'", "‚": "'", "“": '"', "”": '"', "„": '"'})
# A cut in a quote is written with the ellipsis character or with three full stops.
_ELLIPSIS: Final = re.compile("…|\\.{3}")


def norm(text: str) -> str:
    """Lowercase, curly quotes made straight, then only letters and digits kept (spec 02 4.3)."""
    unified = text.translate(_CURLY_QUOTES).lower()
    return "".join(character for character in unified if character.isalnum())


def quote_parts(quote: str) -> list[str]:
    """The parts of a quote that is cut with ellipses, each normalised, empty ones left out."""
    return [part for part in (norm(piece) for piece in _ELLIPSIS.split(quote)) if part]


def quote_problem(quote: str, page_text: str) -> str | None:
    """Why the quote is not on the page, or None if it is. Never repeats the quote."""
    parts = quote_parts(quote)
    if not parts:
        return "the quote has no letters or digits to check"
    haystack = norm(page_text)
    position = 0
    for number, part in enumerate(parts, start=1):
        if len(part) < MIN_PART_CHARS:
            return (
                f"part {number} of the quote is shorter than {MIN_PART_CHARS} characters once "
                "normalised, so it cannot prove anything"
            )
        found = haystack.find(part, position)
        if found < 0:
            return f"part {number} of the quote was not found on the cited page, in order"
        position = found + len(part)
    return None


def quote_ok(quote: str, page_text: str, *, unit_ref: str | None = None) -> list[Finding]:
    """Every part of the quote is on the cited page, in order, and none is too short."""
    problem = quote_problem(quote, page_text)
    return [] if problem is None else [Finding("quote_ok", problem, unit_ref)]


def _words(text: str) -> Counter[str]:
    return Counter(word for word in (norm(piece) for piece in text.split()) if word)


def words_ok(quote: str, page_text: str, *, unit_ref: str | None = None) -> list[Finding]:
    """For a two-column table cell, where extraction interleaves the columns: every word of the
    quote is on the page, at least as many times as the quote has it."""
    wanted = _words(quote)
    if not wanted:
        return [Finding("words_ok", "the quote has no words to check", unit_ref)]
    if len(norm(quote)) < MIN_PART_CHARS:
        return [
            Finding(
                "words_ok",
                f"the quote is under {MIN_PART_CHARS} characters, so it proves nothing",
                unit_ref,
            )
        ]
    available = _words(page_text)
    missing = sum(max(count - available[word], 0) for word, count in wanted.items())
    if missing:
        return [
            Finding(
                "words_ok",
                f"{missing} word(s) of the quote are not on the cited page the required number "
                "of times",
                unit_ref,
            )
        ]
    return []


def location_ok(
    quote: str,
    cited_page: str,
    pages: Mapping[str, str],
    *,
    unit_ref: str | None = None,
) -> list[Finding]:
    """The quote is on the exact page cited, not merely somewhere in the source."""
    if cited_page not in pages:
        return [Finding("location_ok", "the cited page is not a page of the source", unit_ref)]
    if quote_problem(quote, pages[cited_page]) is None:
        return []
    elsewhere = sorted(
        (page for page, text in pages.items() if quote_problem(quote, text) is None), key=str
    )
    if elsewhere:
        return [
            Finding(
                "location_ok",
                f"the quote is on page {elsewhere[0]}, not on the cited page {cited_page}",
                unit_ref,
            )
        ]
    reason = quote_problem(quote, pages[cited_page]) or "the quote is not on the cited page"
    return [Finding("location_ok", reason, unit_ref)]
