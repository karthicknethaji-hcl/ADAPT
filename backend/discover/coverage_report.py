"""The R4 and V9 report: which pages the no-text rule queues for vision, against the pages the
recorded reference coverage says were read from the image (M5 plan R4, V9).

This is a MEASUREMENT. Nothing here decides whether the rule is right, and the rule is never changed
to fit the result. The report holds counts, page numbers and figures only, never page text.

What the recorded `reg.coverage_1a` rows hold (found in M5a): one row per slide, three columns: a
slide id of the form `s<N>`, a free-text description of how the slide was used, and a free-text
"where it went" column. No column is a flag for "read from the image". The description of some rows
says the slide is an image slide, so the report compares the rule with three sets and does not pick
one as the truth:
- `rows_name_image`: the slides whose row description mentions an image (derived by `image_rows`);
- `spec_10_section_4`: slides 24, 26 to 29, 78, 79, 97 to 102 (spec 10 section 4, "Page coverage");
- `spec_02_4_9_and_09`: slides 24, 26, 29, 78, 79, 97 to 99 (spec 02 section 4.9, spec 09 M5 row).
The slide lists differ, and that conflict is an open item for Nethaji (M5 plan, section 2 R4).
A slide id `s<N>` is taken to be physical page N of the deck [P].
"""

import re
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from typing import Final

from pydantic import JsonValue

from discover.config import NO_TEXT_LAYER_MIN_CHARS
from discover.models import PageRecord

SPEC_10_SECTION_4: Final = (24, 26, 27, 28, 29, 78, 79, 97, 98, 99, 100, 101, 102)
SPEC_02_4_9_AND_09: Final = (24, 26, 29, 78, 79, 97, 98, 99)

_SLIDE_ID: Final = re.compile(r"s([0-9]+)")


@dataclass(frozen=True)
class SetComparison:
    """The pages the rule queued for vision against a recorded set of image-read pages."""

    recorded: list[int]
    queued: list[int]
    true_positives: list[int]
    missed: list[int]  # recorded as read from the image, not queued by the rule
    extra: list[int]  # queued by the rule, not in the recorded set


def compare_sets(queued: Collection[int], recorded: Collection[int]) -> SetComparison:
    queued_set, recorded_set = set(queued), set(recorded)
    return SetComparison(
        recorded=sorted(recorded_set),
        queued=sorted(queued_set),
        true_positives=sorted(queued_set & recorded_set),
        missed=sorted(recorded_set - queued_set),
        extra=sorted(queued_set - recorded_set),
    )


def slide_number(slide_id: object) -> int | None:
    """`s24` is 24. Anything else is None."""
    match = _SLIDE_ID.fullmatch(slide_id) if isinstance(slide_id, str) else None
    return int(match.group(1)) if match else None


def image_rows(rows: Sequence[Sequence[JsonValue]]) -> list[int]:
    """The slides whose row description (column 2) mentions an image."""
    found = [
        number
        for row in rows
        if len(row) >= 2
        and isinstance(row[1], str)
        and "image" in row[1].lower()
        and (number := slide_number(row[0])) is not None
    ]
    return sorted(set(found))


def row_structure(rows: Sequence[Sequence[JsonValue]]) -> dict[str, JsonValue]:
    """What the recorded rows hold, as counts. No row text."""
    descriptions = [row[1] for row in rows if len(row) >= 2 and isinstance(row[1], str)]
    numbers = [slide_number(row[0]) if row else None for row in rows]
    return {
        "rows": len(rows),
        "columns_per_row": [*sorted({len(row) for row in rows})],
        "ids_are_s_followed_by_a_number": all(n is not None for n in numbers),
        "ids_run_from_1_without_a_gap": numbers == list(range(1, len(rows) + 1)),
        "rows_whose_description_mentions_an_image": len(image_rows(rows)),
        "rows_whose_description_starts_with_Read": sum(d.startswith("Read") for d in descriptions),
        "rows_whose_description_starts_with_Used": sum(d.startswith("Used") for d in descriptions),
        "rows_whose_description_starts_with_No_Process_Content": sum(
            d.startswith("No Process Content") for d in descriptions
        ),
        "a_column_that_flags_read_from_image": False,
    }


def _comparison_json(comparison: SetComparison) -> dict[str, JsonValue]:
    return {
        "recorded": list(comparison.recorded),
        "true_positives": list(comparison.true_positives),
        "missed_recorded_but_not_queued": list(comparison.missed),
        "extra_queued_but_not_recorded": list(comparison.extra),
    }


def image_figures(pages: Sequence[PageRecord]) -> list[dict[str, JsonValue]]:
    """V9: the text-layer pages that carry at least one embedded image, with the share of the page
    covered by the largest image, as figures only. No value counts as "large"."""
    return [
        {"page": p.page_no, "images": p.image_count, "largest_image_share": p.largest_image_share}
        for p in pages
        if p.kind == "text" and p.image_count >= 1
    ]


def inventory_summary(pages: Sequence[PageRecord]) -> dict[str, JsonValue]:
    """Counts and page numbers of one file's inventory."""
    return {
        "pages_total": len(pages),
        "text_pages": sum(p.kind == "text" for p in pages),
        "no_text_pages": [p.page_no for p in pages if p.kind == "no_text"],
        "unreadable_pages": [p.page_no for p in pages if p.kind == "unreadable"],
        "v9_text_pages_with_at_least_one_image": len(image_figures(pages)),
        "v9_figures": list(image_figures(pages)),
    }


def build_report(
    pages: Sequence[PageRecord] | None,
    rows: Sequence[Sequence[JsonValue]],
    *,
    not_computed_reason: str | None = None,
    other_inputs: Mapping[str, Sequence[PageRecord]] | None = None,
) -> dict[str, JsonValue]:
    """The report. With `pages` None the comparison could not be made (`not_computed_reason` says
    why, in words that name no page text) and only the recorded sets and the rows' structure are
    given. Keys are written sorted by the caller."""
    recorded_sets: dict[str, list[int]] = {
        "rows_name_image": image_rows(rows),
        "spec_10_section_4": list(SPEC_10_SECTION_4),
        "spec_02_4_9_and_09": list(SPEC_02_4_9_AND_09),
    }
    report: dict[str, JsonValue] = {
        "report": "M5 R4 and V9: the no-text rule against the recorded coverage_1a",
        "no_text_layer_min_chars": NO_TEXT_LAYER_MIN_CHARS,
        "rule_adjusted_to_the_result": False,
        "contains_page_text": False,
        "recorded_coverage_rows": row_structure(rows),
        "recorded_sets": {name: [*slides] for name, slides in recorded_sets.items()},
        "r4_computed": pages is not None,
    }
    if pages is None:
        report["not_computed_reason"] = not_computed_reason or "No page inventory was given."
    else:
        queued = [p.page_no for p in pages if p.kind == "no_text"]
        report["deck"] = inventory_summary(pages)
        report["comparisons"] = {
            name: _comparison_json(compare_sets(queued, slides))
            for name, slides in recorded_sets.items()
        }
    report["other_inputs_inventory"] = {
        name: inventory_summary(inputs) for name, inputs in sorted((other_inputs or {}).items())
    }
    return report
