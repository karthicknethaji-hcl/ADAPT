"""Stories: D2 (analysis: DIS-08, DIS-09), A2 (AIS-08 to 10), A4 (a failed ask is visible, ids come
from code: AIS-13). Rules of M5 plan sections 3b and 3c. Every page here is synthetic."""

import pytest

from ai.verifiers.discover_units import UnitLocation, unit_id_page_matches_location
from discover.ids import (
    MAX_UNITS_PER_PAGE,
    IdCapacityExceeded,
    UnitIdAllocator,
    capacity_findings,
    flow_id,
    id_is_valid,
    lane_id,
    line_index_of,
    relation_from_arrow,
    stage_id,
    step_id,
    unit_id,
    unit_id_matches,
)
from discover.plan import PageInput, extract_call_id, plan_calls, transcribe_call_id
from discover.serialise import Block, serialise_blocks
from repository.paths import unit_id_problem


def test_D2_a_unit_id_is_eu_source_page_in_three_digits_sequence_in_two() -> None:
    assert unit_id("S1", 6, 1) == "EU-S1-006-01"
    assert unit_id("S12", 103, 27) == "EU-S12-103-27"


def test_D2_step_stage_lane_and_flow_ids_come_from_their_order() -> None:
    assert [step_id(n) for n in (1, 2, 10)] == ["ST-01", "ST-02", "ST-10"]
    assert [stage_id(n) for n in (1, 12)] == ["STG-01", "STG-12"]
    assert [lane_id(n) for n in (1, 3)] == ["LN-01", "LN-03"]
    assert flow_id("ST-01", "ST-02") == "FL-ST-01-ST-02"


def test_D2_every_real_id_is_a_unit_id_the_repository_accepts() -> None:
    for candidate in (
        unit_id("S1", 6, 1),
        step_id(7),
        stage_id(2),
        lane_id(2),
        flow_id(step_id(1), step_id(2)),
    ):
        assert unit_id_problem(candidate) is None and id_is_valid(candidate)
    assert not id_is_valid("EU S1/006")


def test_A4_ids_follow_the_order_returned_per_page_and_rejected_units_get_ids_too() -> None:
    allocator = UnitIdAllocator()
    ids = allocator.assign([("S1", 1), ("S1", 1), ("S1", 2), ("S2", 1), ("S1", 1)])
    assert ids == [
        "EU-S1-001-01",
        "EU-S1-001-02",
        "EU-S1-002-01",
        "EU-S2-001-01",
        "EU-S1-001-03",
    ]


def test_A4_an_id_is_never_reused_after_a_retry() -> None:
    """Seeded with what is stored (rejected units included), the allocator carries on."""
    allocator = UnitIdAllocator(["EU-S1-001-01", "EU-S1-001-02", "EU-S1-003-05", "not-a-unit-id"])
    assert allocator.next("S1", 1) == "EU-S1-001-03"
    assert allocator.next("S1", 3) == "EU-S1-003-06"
    assert allocator.next("S1", 2) == "EU-S1-002-01"


def test_A4_the_page_inside_an_id_equals_the_stored_location() -> None:
    ids = {
        unit_id("S1", 6, 1): ("S1", "p. 6"),
        unit_id("S2", 103, 4): ("S2", "p. 103"),
    }
    assert unit_id_matches(ids) == []
    # The library's check is the same one: a wrong page or a wrong source is found.
    wrong = unit_id_page_matches_location(
        [UnitLocation("EU-S1-006-01", "S1", "p. 7"), UnitLocation("EU-S1-006-02", "S2", "p. 6")]
    )
    assert [finding.unit_ref for finding in wrong] == ["EU-S1-006-01", "EU-S1-006-02"]
    assert len(unit_id_matches({"EU-S1-006-01": ("S1", "p. 7")})) == 1


def test_A4_a_page_cannot_hold_more_units_than_the_id_can_number() -> None:
    allocator = UnitIdAllocator()
    for _ in range(MAX_UNITS_PER_PAGE):
        allocator.next("S1", 1)
    with pytest.raises(IdCapacityExceeded):
        allocator.next("S1", 1)
    assert allocator.next("S1", 2) == "EU-S1-002-01"
    # All or none: a batch that does not fit takes no number.
    fresh = UnitIdAllocator([unit_id("S1", 1, MAX_UNITS_PER_PAGE)])
    with pytest.raises(IdCapacityExceeded):
        fresh.assign([("S1", 2), ("S1", 1)])
    assert fresh.next("S1", 2) == "EU-S1-002-01"


def test_A4_a_reply_that_would_overfill_a_page_is_a_finding_at_reply_level() -> None:
    pages = [("S1", 1)] * (MAX_UNITS_PER_PAGE + 1) + [("S1", 2)]
    found = capacity_findings(pages)
    assert len(found) == 1 and found[0].unit_ref == "S1/p. 1"
    assert capacity_findings([("S1", 1)] * 3) == []


# --- A1 and A2: the line a quote starts on --------------------------------------------------------


def test_A1_the_line_index_is_the_line_where_the_quote_starts() -> None:
    page = serialise_blocks(
        [
            Block("heading", "Equipment loan flow"),
            Block("paragraph", "The borrower submits an equipment loan request"),
            Block("paragraph", "The store keeper checks the item"),
        ]
    )
    assert line_index_of("Equipment loan flow", page) == 0
    assert line_index_of("The store keeper checks the item", page) == 2
    # A quote that starts in line 1 and runs on into line 2 starts at line 1.
    assert line_index_of("equipment loan request The store keeper", page) == 1
    # A quote cut with an ellipsis starts where its first part starts.
    assert line_index_of("The borrower submits … checks the item", page) == 1
    assert line_index_of("A sentence that is not on the page", page) is None
    assert line_index_of("   ", page) is None


def test_A1_a_line_with_no_letters_does_not_take_the_index() -> None:
    page = serialise_blocks(
        [Block("other", "-----"), Block("paragraph", "The store keeper checks the item")]
    )
    assert line_index_of("The store keeper checks the item", page) == 1


def test_A2_a_quote_on_a_drawn_arrow_is_marked_as_a_relation_read_from_an_arrow() -> None:
    page = serialise_blocks(
        [
            Block("diagram_box", "Request"),
            Block("connector", "", from_text="Request", to_text="Approve the loan"),
            Block("paragraph", "The store keeper checks the item"),
        ]
    )
    arrow = line_index_of("Request → Approve the loan", page)
    box = line_index_of("Request", page)
    prose = line_index_of("The store keeper checks the item", page)
    assert (box, arrow, prose) == (0, 1, 2)
    # "Request" alone starts on the box line, which is not an arrow.
    assert relation_from_arrow(box, page) is False
    assert relation_from_arrow(prose, page) is False
    only_arrow = serialise_blocks(
        [Block("connector", "", from_text="Request", to_text="Approve the loan")]
    )
    assert relation_from_arrow(line_index_of("Request → Approve the loan", only_arrow), only_arrow)
    assert relation_from_arrow(None, only_arrow) is False


# --- B: the call boundaries (plan 3b) -------------------------------------------------------------


def pages(source: str, count: int, chars: int = 100, *, first: int = 1) -> list[PageInput]:
    return [PageInput(source, first + n, chars) for n in range(count)]


def test_D2_five_pages_are_one_call_and_a_sixth_starts_the_next() -> None:
    calls = plan_calls(pages("S1", 6), max_pages=5, max_chars=24000)
    assert [call.pages for call in calls] == [(1, 2, 3, 4, 5), (6,)]
    assert [call.call_id for call in calls] == ["X-S1-001-005", "X-S1-006-006"]
    assert calls[0].chars == 500


def test_D2_the_character_limit_ends_a_call_when_it_binds_before_the_page_limit() -> None:
    calls = plan_calls(pages("S1", 5, chars=9000), max_pages=5, max_chars=24000)
    assert [call.pages for call in calls] == [(1, 2), (3, 4), (5,)]
    assert [call.chars for call in calls] == [18000, 18000, 9000]


def test_D2_a_page_over_the_limit_is_a_call_alone_and_is_never_cut() -> None:
    mixed = [
        PageInput("S1", 1, 100),
        PageInput("S1", 2, 30000),
        PageInput("S1", 3, 100),
    ]
    calls = plan_calls(mixed, max_pages=5, max_chars=24000)
    assert [call.pages for call in calls] == [(1,), (2,), (3,)]
    assert calls[1].chars == 30000
    # A huge first page is alone too, and the page after it does not join it.
    first = plan_calls(
        [PageInput("S1", 1, 30000), PageInput("S1", 2, 10)], max_pages=5, max_chars=24000
    )
    assert [call.pages for call in first] == [(1,), (2,)]


def test_D2_a_call_never_mixes_sources() -> None:
    calls = plan_calls(pages("S1", 2) + pages("S2", 2), max_pages=5, max_chars=24000)
    assert [(call.source_id, call.pages) for call in calls] == [("S1", (1, 2)), ("S2", (1, 2))]


def test_D2_a_gap_in_the_pages_ends_a_call() -> None:
    """Page 3 could not be read, so pages 2 and 4 are not consecutive."""
    gap = [PageInput("S1", n, 10) for n in (1, 2, 4, 5)]
    calls = plan_calls(gap, max_pages=5, max_chars=24000)
    assert [call.pages for call in calls] == [(1, 2), (4, 5)]


def test_D2_the_boundaries_depend_only_on_the_input_and_are_reproducible() -> None:
    given = pages("S1", 12, chars=7000) + pages("S2", 3, chars=50)
    first = plan_calls(given, max_pages=5, max_chars=24000)
    again = plan_calls(list(given), max_pages=5, max_chars=24000)
    assert first == again
    covered = [(call.source_id, page) for call in first for page in call.pages]
    assert covered == [(p.source_id, p.page_no) for p in given]  # every page once, in order


def test_D2_pages_out_of_order_or_a_source_split_in_two_are_refused() -> None:
    with pytest.raises(ValueError):
        plan_calls([PageInput("S1", 2, 1), PageInput("S1", 1, 1)], max_pages=5, max_chars=10)
    with pytest.raises(ValueError):
        plan_calls(
            [PageInput("S1", 1, 1), PageInput("S2", 1, 1), PageInput("S1", 2, 1)],
            max_pages=5,
            max_chars=10,
        )
    with pytest.raises(ValueError):
        plan_calls([], max_pages=0, max_chars=10)


def test_D2_call_ids_are_stable() -> None:
    assert extract_call_id("S1", 6, 10) == "X-S1-006-010"
    assert transcribe_call_id("S1", 24) == "T-S1-024"
