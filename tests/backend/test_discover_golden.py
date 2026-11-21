"""Stories: D1 (the page inventory on real files; DIS-04, DIS-05; AIS-15) and the M5 plan's R4 and
V9 report: the no-text rule against the recorded coverage of the 1A deck.

The golden test reads engagements/basf-ptw/, which is BASF-confidential and gitignored, so it runs
only where those are. When they are absent it SKIPS and says so; set GOLDEN_REQUIRED=1 and an absent
input FAILS instead (the sign-off run uses it). It writes `data/reports/m5-r4-coverage.json`
(counts, page numbers and figures only, never page text) and prints a short summary. It asserts only
that the report was produced and that the rule's threshold is still 20: it asserts no overlap and
the rule is never changed to fit a result.

The other tests here use synthetic data and need no BASF file.
"""

import json
import os
from pathlib import Path

import pytest
from pydantic import JsonValue

from discover import config as discover_config
from discover.coverage_report import (
    SPEC_02_4_9_AND_09,
    SPEC_10_SECTION_4,
    build_report,
    compare_sets,
    image_figures,
    image_rows,
    row_structure,
    slide_number,
)
from discover.errors import SourceRefused
from discover.models import PageRecord
from discover.pdf_pages import inventory_pages
from loaders.reference_blocks import read_blocks
from loaders.reference_manifest import FILE_NAME, Manifest

REPO_ROOT = Path(__file__).resolve().parents[2]
DEMO_DIR = REPO_ROOT / "engagements" / "basf-ptw"
REAL_FILE = DEMO_DIR / FILE_NAME
INPUTS = DEMO_DIR / "inputs"
REPORT = REPO_ROOT / "data" / "reports" / "m5-r4-coverage.json"


def _missing(reason: str) -> None:
    if os.environ.get("GOLDEN_REQUIRED"):
        pytest.fail(f"GOLDEN_REQUIRED is set and {reason}.")
    pytest.skip(f"golden: {reason}, so the R4 and V9 report was not made")


def page(number: int, kind: str, *, images: int = 0, share: float = 0.0) -> PageRecord:
    return PageRecord.model_validate(
        {
            "page_no": number,
            "text_chars": 0 if kind != "text" else 50,
            "kind": kind,
            "image_count": images,
            "largest_image_share": share,
        }
    )


# --- the report, on synthetic data ------------------------------------------------------------


def test_D1_the_comparison_lists_true_positives_missed_and_extra_pages() -> None:
    result = compare_sets(queued=[2, 5, 9], recorded=[5, 9, 12])
    assert result.true_positives == [5, 9]
    assert result.missed == [12]
    assert result.extra == [2]
    assert result.recorded == [5, 9, 12] and result.queued == [2, 5, 9]


def test_D1_slide_ids_and_the_rows_that_mention_an_image() -> None:
    assert [slide_number(x) for x in ("s1", "s103")] == [1, 103]
    assert [slide_number(x) for x in ("x", "s", "s1a", 5, None)] == [None] * 5
    rows: list[list[JsonValue]] = [
        ["s1", "Used: a course", "-"],
        ["s2", "Used: Some Image Slides", "-"],
        ["s3", "Read: an annotated image", "-"],
        ["bad", "image", "-"],
    ]
    assert image_rows(rows) == [2, 3]
    structure = row_structure(rows)
    assert structure["rows"] == 4 and structure["columns_per_row"] == [3]
    assert structure["rows_whose_description_mentions_an_image"] == 2
    assert structure["ids_are_s_followed_by_a_number"] is False
    assert structure["a_column_that_flags_read_from_image"] is False


def test_D1_the_two_spec_slide_lists_are_as_the_specs_state_them() -> None:
    assert SPEC_10_SECTION_4 == (24, 26, 27, 28, 29, 78, 79, 97, 98, 99, 100, 101, 102)
    assert SPEC_02_4_9_AND_09 == (24, 26, 29, 78, 79, 97, 98, 99)


def test_D1_the_image_figures_cover_text_pages_with_an_image_and_set_no_cut_off() -> None:
    pages = [
        page(1, "text"),
        page(2, "text", images=1, share=0.0003),
        page(3, "no_text", images=1, share=0.9),
        page(4, "text", images=2, share=0.95),
    ]
    assert image_figures(pages) == [
        {"page": 2, "images": 1, "largest_image_share": 0.0003},
        {"page": 4, "images": 2, "largest_image_share": 0.95},
    ]


def test_D1_a_report_with_an_inventory_compares_each_recorded_set() -> None:
    pages = [page(n, "no_text" if n in (2, 3) else "text") for n in range(1, 6)]
    rows: list[list[JsonValue]] = [
        ["s1", "Used", "-"],
        ["s2", "Used: image slide", "-"],
        ["s3", "Used", "-"],
    ]
    report = build_report(pages, rows)
    assert report["r4_computed"] is True
    assert report["no_text_layer_min_chars"] == 20
    assert report["rule_adjusted_to_the_result"] is False and report["contains_page_text"] is False
    comparisons = report["comparisons"]
    assert isinstance(comparisons, dict)
    named = comparisons["rows_name_image"]
    assert isinstance(named, dict)
    assert named["true_positives"] == [2] and named["extra_queued_but_not_recorded"] == [3]
    assert named["missed_recorded_but_not_queued"] == []
    deck = report["deck"]
    assert isinstance(deck, dict) and deck["no_text_pages"] == [2, 3]
    json.dumps(report)  # it is all plain data


def test_D1_a_report_without_an_inventory_says_why_and_still_gives_the_recorded_sets() -> None:
    report = build_report(None, [["s1", "Used", "-"]], not_computed_reason="a reason")
    assert report["r4_computed"] is False and report["not_computed_reason"] == "a reason"
    assert "comparisons" not in report and "deck" not in report
    assert report["recorded_sets"] is not None


def test_R4_the_no_text_threshold_is_still_twenty() -> None:
    assert discover_config.NO_TEXT_LAYER_MIN_CHARS == 20


# --- the golden: the real inputs --------------------------------------------------------------


@pytest.mark.golden
def test_D1_golden_the_r4_and_v9_report_is_made_from_the_real_inputs() -> None:
    if not REAL_FILE.is_file():
        _missing(f"{REAL_FILE.relative_to(REPO_ROOT).as_posix()} is absent")
    decks = sorted(INPUTS.glob("1A_*.pdf")) if INPUTS.is_dir() else []
    if len(decks) != 1:
        _missing(f"engagements/basf-ptw/inputs/ holds {len(decks)} files named 1A_*.pdf, not one")
    recorded = read_blocks(REAL_FILE, Manifest()).reg["coverage_1a"]
    assert isinstance(recorded, list)
    rows = [row for row in recorded if isinstance(row, list)]

    deck_pages: list[PageRecord] | None = None
    reason: str | None = None
    try:
        deck_pages = inventory_pages(decks[0].read_bytes())
    except SourceRefused as refused:
        reason = (
            f"The 1A file in engagements/basf-ptw/inputs/ was refused by the page inventory: "
            f"{refused}"
        )

    others: dict[str, list[PageRecord]] = {}
    for path in sorted(INPUTS.glob("*.pdf")):
        if path == decks[0]:
            continue
        try:
            others[path.name] = inventory_pages(path.read_bytes())
        except SourceRefused:
            continue

    report = build_report(deck_pages, rows, not_computed_reason=reason, other_inputs=others)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    temporary = REPORT.with_name(REPORT.name + ".tmp")
    temporary.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )
    temporary.replace(REPORT)

    outcome = (
        f"computed on {len(deck_pages)} pages"
        if deck_pages is not None
        else "NOT computed, the 1A input is not a readable PDF"
    )
    print(
        f"R4 report written ({REPORT.relative_to(REPO_ROOT).as_posix()}): {outcome}; "
        f"{len(others)} other PDFs inventoried"
    )

    stored = json.loads(REPORT.read_text(encoding="utf-8"))
    assert stored["no_text_layer_min_chars"] == 20
    assert discover_config.NO_TEXT_LAYER_MIN_CHARS == 20
    assert stored["contains_page_text"] is False
