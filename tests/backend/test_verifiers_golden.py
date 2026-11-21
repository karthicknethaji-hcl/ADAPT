"""Golden test: the quote verifiers against the real source text (spec 09 section 4.1, the M3
acceptance: "`quote_ok` suite passes on the 288 text units against the source text"; spec 02
AIS-10; story A2).

These read engagements/basf-ptw/WS1_AsIsProcessMap_RoleMatrix.html and the source files in
engagements/basf-ptw/inputs/, which are BASF-confidential and gitignored, so they run only where
those are. When they are absent they SKIP and say so, and `scripts/check.ps1` prints how many were
skipped. Set GOLDEN_REQUIRED=1 and an absent input FAILS instead (the sign-off run uses it).
Assertion messages hold counts and unit ids, never file text.

The page text comes from pypdf, a permissive-licence stand-in for PyMuPDF (AGPL, not approved).
The reference data was checked with another extractor, so the split between quote_ok and words_ok
below is a measurement of THIS extractor, reported as measured and never tuned toward a target.

Two facts about the inputs, found in this milestone:
- 1A_Permit_To_Work_Process_Training.pdf is a plain UTF-8 text file with no page markers, not a
  PDF. Its 191 units can only be checked against the whole file, not against their own page.
- The 48 vision units have no text layer and are not checked here (they stay spot-check pending).
"""

import os
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

import pytest
from pydantic import JsonValue

from ai.verifiers import location_ok, norm, quote_ok, words_ok
from ai.verifiers.text import MIN_PART_CHARS
from loaders.reference_blocks import read_blocks
from loaders.reference_manifest import FILE_NAME, Manifest

REPO_ROOT = Path(__file__).resolve().parents[2]
DEMO_DIR = REPO_ROOT / "engagements" / "basf-ptw"
REAL_FILE = DEMO_DIR / FILE_NAME
INPUTS = DEMO_DIR / "inputs"
SOURCE_FILES = {
    "1A": "1A_Permit_To_Work_Process_Training.pdf",
    "1B-CW": "1B_CW_Permit_Form.pdf",
    "1B-HW": "1B_HW_Permit_Form.pdf",
    "1C": "1C_SWIFT_ePTW_User_Guide.pdf",
}
WHOLE_FILE = "all"  # the one "page" of a source that has no page markers

pytestmark = pytest.mark.golden


def _missing(reason: str) -> None:
    if os.environ.get("GOLDEN_REQUIRED"):
        pytest.fail(f"GOLDEN_REQUIRED is set and {reason}.")
    pytest.skip(f"golden: {reason}, so the quote verifiers were not checked on the real text")


@dataclass(frozen=True)
class Corpus:
    units: list[dict[str, JsonValue]]
    pages: dict[str, dict[str, str]]
    #: Sources checked page by page (a real PDF). The others are checked against the whole file.
    page_level: frozenset[str]

    def page_of(self, unit: Mapping[str, JsonValue]) -> str:
        source = str(unit["src"])
        return str(unit["pg"]).strip() if source in self.page_level else WHOLE_FILE


@pytest.fixture(scope="module")
def corpus() -> Corpus:
    if not REAL_FILE.is_file():
        _missing(f"{REAL_FILE.relative_to(REPO_ROOT).as_posix()} is absent")
    for name in SOURCE_FILES.values():
        if not (INPUTS / name).is_file():
            _missing(f"engagements/basf-ptw/inputs/{name} is absent")
    try:
        from pypdf import PdfReader
    except ImportError:
        _missing("pypdf is not installed (it is in backend/requirements-dev.txt)")
        raise
    blocks = read_blocks(REAL_FILE, Manifest())
    raw = blocks.cm["units"]
    assert isinstance(raw, list)
    units = [unit for unit in raw if isinstance(unit, dict) and unit.get("mo") == "text"]
    pages: dict[str, dict[str, str]] = {}
    page_level: set[str] = set()
    for source, name in SOURCE_FILES.items():
        path = INPUTS / name
        if path.read_bytes()[:4] == b"%PDF":
            reader = PdfReader(str(path))
            pages[source] = {
                str(i): (p.extract_text() or "") for i, p in enumerate(reader.pages, 1)
            }
            page_level.add(source)
        else:
            pages[source] = {WHOLE_FILE: path.read_text(encoding="utf-8")}
    return Corpus(units, pages, frozenset(page_level))


def _passes(corpus: Corpus, unit: Mapping[str, JsonValue], quote: str) -> tuple[bool, bool]:
    """(quote_ok passes, words_ok passes) for a quote cited as this unit cites its page."""
    text = corpus.pages[str(unit["src"])][corpus.page_of(unit)]
    return not quote_ok(quote, text), not words_ok(quote, text)


def test_A2_the_inputs_are_the_ones_the_reference_data_counts(corpus: Corpus) -> None:
    """Guards the measurement: if an input is replaced, these counts change and say so."""
    sources = Counter(str(unit["src"]) for unit in corpus.units)
    assert len(corpus.units) == 288
    assert dict(sources) == {"1A": 191, "1B-CW": 43, "1B-HW": 29, "1C": 25}
    # Collected as ids: an assertion on `page in pages` would print the page text if it failed.
    not_found = [
        str(unit["id"])
        for unit in corpus.units
        if corpus.page_of(unit) not in corpus.pages[str(unit["src"])]
    ]
    assert not_found == [], not_found


def test_A2_every_text_unit_is_found_in_its_source_by_quote_ok_or_words_ok(
    corpus: Corpus,
) -> None:
    """The acceptance of spec 09 section 4.1 for M3. quote_ok checks words in order; words_ok is the
    spec's verifier for two-column table cells, where extraction interleaves the columns (spec 02
    section 4.3). A unit that passes neither is a unit the scripts cannot find in its source.

    One unit is the known exception: its whole quote is under ten normalised characters, which is
    too short for either verifier to prove anything (the spec's rule for quote_ok, and the same
    floor for words_ok). It is named here, with its length checked, so it cannot hide: it is not a
    verifier failure to fix, it is a reference unit a person has to look at."""
    unexplained: list[str] = []
    too_short: list[str] = []
    for unit in corpus.units:
        direct, by_words = _passes(corpus, unit, str(unit["q"]))
        if direct or by_words:
            continue
        short = len(norm(str(unit["q"]))) < MIN_PART_CHARS
        (too_short if short else unexplained).append(str(unit["id"]))
    assert unexplained == [], f"{len(unexplained)} text units are in neither: {unexplained}"
    assert too_short == ["EU-1A-083-01"], too_short


def test_A2_the_split_between_quote_ok_and_words_ok_is_what_was_measured(corpus: Corpus) -> None:
    """A measurement, not a target. 272 of 288 pass quote_ok directly with pypdf 6.21.4; the other
    16 (8 in 1A, 4 in 1B-CW, 3 in 1B-HW, 1 in 1C) pass words_ok. Another extractor, or another
    pypdf release, may split them differently: if this fails after such a change, read the new
    split and update the figures, together with the build record. Do not tune the verifier."""
    direct = [str(unit["id"]) for unit in corpus.units if _passes(corpus, unit, str(unit["q"]))[0]]
    assert len(direct) == 272, f"{len(direct)} of {len(corpus.units)} pass quote_ok directly"


def test_A2_a_unit_that_fails_quote_ok_passes_words_ok_for_a_reason_not_by_accident(
    corpus: Corpus,
) -> None:
    """Interleaving moves words; it does not add any. So a quote with one invented word must fail
    words_ok too, for every unit, however the columns were read."""
    for unit in corpus.units:
        quote = str(unit["q"])
        if _passes(corpus, unit, quote)[0]:
            continue
        invented = f"{quote} zqxjvk"
        assert _passes(corpus, unit, invented) == (False, False), unit["id"]


def test_A2_planted_fault_an_invented_word_in_a_real_quote_is_rejected_for_every_unit(
    corpus: Corpus,
) -> None:
    """AIS-10 on real text: the quote verifier catches a made-up word in any real quote."""
    missed = [
        str(unit["id"])
        for unit in corpus.units
        if _passes(corpus, unit, str(unit["q"]) + " zqxjvk")[0]
    ]
    assert missed == [], f"{len(missed)} invented words were not caught: {missed}"


def test_A2_planted_fault_a_real_quote_cited_on_the_wrong_page_is_rejected(
    corpus: Corpus,
) -> None:
    """location_ok on the pages of the real PDFs: each quote is cited on a page other than its
    own. It is rejected unless the same words are also on that page, which is not hidden."""
    checked = 0
    wrong_accepted = []
    for unit in corpus.units:
        source = str(unit["src"])
        if source not in corpus.page_level:
            continue
        pages = corpus.pages[source]
        own = corpus.page_of(unit)
        others = [page for page in pages if page != own]
        quote = str(unit["q"])
        if not others or not _passes(corpus, unit, quote)[0]:
            continue  # only units quote_ok confirms directly: the cleanest test of the page rule
        checked += 1
        for other in others:
            on_other = not quote_ok(quote, pages[other])
            rejected = bool(location_ok(quote, other, pages))
            if not on_other and not rejected:
                wrong_accepted.append(str(unit["id"]))
    assert checked > 50
    assert wrong_accepted == [], wrong_accepted


def test_A2_the_cited_page_of_every_pdf_unit_holds_its_quote(corpus: Corpus) -> None:
    """For the three real PDFs, the page the data cites is the page the words are on."""
    wrong = []
    for unit in corpus.units:
        source = str(unit["src"])
        if source not in corpus.page_level:
            continue
        direct, by_words = _passes(corpus, unit, str(unit["q"]))
        if not (direct or by_words):
            wrong.append(str(unit["id"]))
    assert wrong == [], wrong
