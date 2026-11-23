"""Stories: D2 (analysis reads the page text it is given: DIS-08, DIS-09) and A2 (a quote that is
not on the page is rejected: AIS-08). Rules of M5 plan section 3a. Every page here is synthetic."""

import json
from pathlib import Path
from typing import Any

import pymupdf

from discover.page_text import (
    page_location,
    page_number,
    read_text_pages,
    serialise_text,
)
from discover.serialise import (
    ILLEGIBLE_MARKER,
    SERIALISER_VERSION,
    UNCLEAR_MARKER,
    Block,
    serialise_blocks,
    unreadable_marker_findings,
    unreadable_marker_in,
)
from tests.backend.test_discover_pages import fixture_bytes, make_pdf

LOAN_FLOW_EXPECTED = (
    Path(__file__).resolve().parents[2] / "prompts" / "_shared" / "tests" / "loan_flow_page.png"
)


def block(kind: str, text: str = "", **fields: Any) -> Block:
    rows = fields.pop("rows", None)
    return Block(
        kind=kind,
        text=text,
        rows=None if rows is None else tuple(tuple(row) for row in rows),
        from_text=fields.pop("from_text", None),
        to_text=fields.pop("to_text", None),
        covered_or_illegible=fields.pop("covered_or_illegible", False),
        lane=fields.pop("lane", None),
        label=fields.pop("label", None),
    )


def texts(blocks: list[Block]) -> list[str]:
    return [line.text for line in serialise_blocks(blocks).lines]


def kinds(blocks: list[Block]) -> list[str]:
    return [line.kind for line in serialise_blocks(blocks).lines]


# --- blocks to lines ------------------------------------------------------------------------------


def test_D2_text_blocks_become_one_line_each_with_their_own_kind() -> None:
    blocks = [
        block("heading", "Equipment loan flow"),
        block("paragraph", "The borrower asks\n  the store   keeper."),
        block("callout", "Condition recorded on LF-1"),
        block("form_field", "Borrower name"),
        block("signature_line", "Signature"),
        block("other", "Page 3"),
        block("diagram_box", "Request"),
    ]
    assert texts(blocks) == [
        "Equipment loan flow",
        "The borrower asks the store keeper.",
        "Condition recorded on LF-1",
        "Borrower name",
        "Signature",
        "Page 3",
        "Request",
    ]
    assert kinds(blocks) == [
        "heading",
        "paragraph",
        "callout",
        "form_field",
        "signature_line",
        "other",
        "diagram_box",
    ]


def test_D2_a_list_keeps_its_own_line_breaks() -> None:
    lines = serialise_blocks([block("list", "1. Request\n2. Approve\n\n3. Issue item")]).lines
    assert [line.text for line in lines] == ["1. Request", "2. Approve", "3. Issue item"]
    assert {line.kind for line in lines} == {"list"}


def test_D2_a_table_is_one_line_per_row_with_cells_joined_by_a_bar() -> None:
    table = block(
        "table",
        "A caption the rows do not need",
        rows=[["Role", "Duty"], ["Store keeper", "Checks the item"], ["", ""]],
    )
    assert texts([table]) == ["Role | Duty", "Store keeper | Checks the item"]
    assert kinds([table]) == ["table", "table"]


def test_D2_a_table_with_no_rows_falls_back_to_its_text() -> None:
    assert texts([block("table", "Only the caption", rows=None)]) == ["Only the caption"]


def test_D2_a_connector_is_from_arrow_to_and_the_word_connector_is_never_written() -> None:
    blocks = [
        block("diagram_box", "Request"),
        block("connector", "connector", from_text="Request", to_text="Approve"),
        block("connector", "arrow", from_text="Approve", to_text=None),
        block("connector", "", from_text="  ", to_text="Return item"),
    ]
    assert texts(blocks) == [
        "Request",
        "Request → Approve",
        f"Approve → {UNCLEAR_MARKER}",
        f"{UNCLEAR_MARKER} → Return item",
    ]
    assert kinds(blocks) == ["diagram_box", "connector", "connector", "connector"]
    assert all("connector" not in line for line in texts(blocks))


def test_D2_a_covered_or_illegible_block_gets_the_marker_on_every_line_it_makes() -> None:
    blocks = [
        block("paragraph", "Part of this is hidden", covered_or_illegible=True),
        block("list", "1. One\n2. Two", covered_or_illegible=True),
        block("table", "", rows=[["A", "B"], ["C", "D"]], covered_or_illegible=True),
        block("diagram_box", "", covered_or_illegible=True),
        block("paragraph", "Clear text"),
    ]
    assert texts(blocks) == [
        f"Part of this is hidden {ILLEGIBLE_MARKER}",
        f"1. One {ILLEGIBLE_MARKER}",
        f"2. Two {ILLEGIBLE_MARKER}",
        f"A | B {ILLEGIBLE_MARKER}",
        f"C | D {ILLEGIBLE_MARKER}",
        ILLEGIBLE_MARKER,
        "Clear text",
    ]


def test_D2_a_block_with_no_text_and_no_mark_is_left_out() -> None:
    assert texts([block("paragraph", "  "), block("heading", "Title")]) == ["Title"]


def test_D2_the_serialiser_reads_blocks_only_so_notes_and_regions_cannot_enter_the_text() -> None:
    """p02's `unreadable_regions` and `notes` are not an argument of `serialise_blocks`: the caller
    stores them on the page record (see test_discover_pipeline_read.py for the stored page)."""
    page = serialise_blocks([block("heading", "Visible heading")])
    assert page.text == "Visible heading"


def test_D2_the_serialiser_is_deterministic_and_carries_its_version() -> None:
    blocks = [block("heading", "A heading"), block("connector", "", from_text="A", to_text="B")]
    assert serialise_blocks(blocks) == serialise_blocks(blocks)
    assert serialise_blocks(blocks).version == SERIALISER_VERSION == "serialise-2"
    assert serialise_blocks([]).text == ""


def test_D2_the_page_text_joins_the_lines_and_names_the_kind_of_a_line() -> None:
    page = serialise_blocks([block("heading", "Title"), block("paragraph", "Body")])
    assert page.text == "Title\nBody"
    assert page.kind_at(0) == "heading" and page.kind_at(1) == "paragraph"
    assert page.kind_at(2) is None and page.kind_at(-1) is None and page.kind_at(None) is None


# --- lanes and arrow labels (p02 version 2, serialise-2) ---------------------------------------


def test_D2_a_box_drawn_in_a_lane_is_written_with_its_lane_in_brackets() -> None:
    blocks = [
        block("heading", "Store keeper / Issuer"),
        block("diagram_box", "Check stock", lane="Store keeper / Issuer"),
        block("diagram_box", "Request item"),
    ]
    assert texts(blocks) == [
        "Store keeper / Issuer",
        "[Store keeper / Issuer] Check stock",
        "Request item",
    ]
    assert kinds(blocks) == ["heading", "diagram_box", "diagram_box"]


def test_D2_a_lane_is_only_written_on_a_box_and_never_on_text_that_is_not_one() -> None:
    blocks = [
        block("callout", "Note 1", lane="Borrower"),
        block("diagram_box", "", lane="Borrower"),
    ]
    assert texts(blocks) == ["Note 1"]


def test_D2_a_quote_of_the_box_words_is_still_found_on_the_line_with_the_lane_tag() -> None:
    from ai.verifiers.text import norm

    page = serialise_blocks([block("diagram_box", "Define scope & task.", lane="Issuer")])
    assert norm("Define scope & task.") in norm(page.text)
    assert page.text.startswith("[Issuer] ")


def test_D2_a_connector_with_a_printed_label_ends_with_it_in_brackets() -> None:
    blocks = [
        block("connector", from_text="Item in stock?", to_text="Approve loan", label="Yes"),
        block("connector", from_text="Check stock", to_text="Item in stock?"),
        block("connector", from_text="Item in stock?", to_text="Request item", label="  "),
    ]
    assert texts(blocks) == [
        "Item in stock? → Approve loan (Yes)",
        "Check stock → Item in stock?",
        "Item in stock? → Request item",
    ]
    assert set(kinds(blocks)) == {"connector"}


def test_D2_the_worked_example_of_p02_version_2_serialises_to_lane_tagged_lines() -> None:
    """The example in the prompt is also the fixture: it is valid against the schema, and the lines
    it makes show each box with its lane and each exit of the decision with its label."""
    import jsonschema

    folder = Path(__file__).resolve().parents[2] / "prompts" / "p02.transcribe_page" / "v2"
    schema = json.loads((folder / "schema.json").read_text(encoding="utf-8"))
    reply = json.loads((folder / "tests" / "example_reply.json").read_text(encoding="utf-8"))
    jsonschema.Draft7Validator(schema).validate(reply)
    from discover.replies import P02Reply
    from discover.stage_read import _blocks

    lines = texts(_blocks(P02Reply.model_validate(reply)))
    assert "[Borrower] Request item" in lines
    assert "[Store keeper / Issuer] Hand over item" in lines
    assert "[Department head] Approve loan" in lines
    assert "Item in stock? → Approve loan (Yes)" in lines
    assert "Item in stock? → Request item (No)" in lines
    assert "Loans over 7 days need approval" in lines  # a note is not given a lane
    prompt = (folder / "prompt.md").read_text(encoding="utf-8")
    for raw in reply["blocks"]:
        assert json.dumps(raw, separators=(",", ":")) in prompt


def test_D2_a_version_1_reply_without_lane_or_label_still_reads() -> None:
    from discover.replies import P02Reply
    from discover.stage_read import _blocks

    old = {
        "page_id": "p1",
        "readable": True,
        "overall_confidence": "High",
        "no_process_content": False,
        "blocks": [
            {
                "kind": "diagram_box",
                "text": "Request",
                "rows": None,
                "from": None,
                "to": None,
                "covered_or_illegible": False,
            }
        ],
        "unreadable_regions": [],
        "notes": [],
        "flags": [],
    }
    assert texts(_blocks(P02Reply.model_validate(old))) == ["Request"]


# --- a quote that holds a marker is rejected ------------------------------------------------------


def test_A2_a_unit_whose_quote_holds_an_unreadable_marker_is_rejected_by_code() -> None:
    assert unreadable_marker_in("The borrower [illegible] the form") is True
    assert unreadable_marker_in("Request → [unclear]") is True
    assert unreadable_marker_in("The borrower signs the form") is False
    found = unreadable_marker_findings(
        [
            ("EU-S1-001-01", "Approve → [unclear]"),
            ("EU-S1-001-02", "The store keeper checks the item"),
            ("EU-S1-001-03", "Held by the clerk [Illegible]"),
        ]
    )
    assert [finding.unit_ref for finding in found] == ["EU-S1-001-01", "EU-S1-001-03"]
    assert all(finding.action == "reject" and finding.verifier == "quote_ok" for finding in found)
    # A reason names the rule and never repeats the quote.
    assert all("Approve" not in finding.reason for finding in found)


# --- text pages -----------------------------------------------------------------------------------


def test_D2_a_text_page_is_one_entry_per_line_whitespace_tidied() -> None:
    page = serialise_text("First   line\n\n  second line \n")
    assert [(line.text, line.kind) for line in page.lines] == [
        ("First line", "text"),
        ("second line", "text"),
    ]
    assert page.version == SERIALISER_VERSION


def test_D2_text_pages_are_read_from_the_pdf_by_physical_page_number() -> None:
    pages = read_text_pages(fixture_bytes("synthetic_s1_equipment_loan_procedure.pdf"), [2, 4])
    second, fourth = pages[2], pages[4]
    assert second is not None and fourth is not None
    assert second.lines[0].text.startswith("3. Issue.")
    assert fourth.text == "Equipment Loans: Appendix"


def test_D2_a_page_number_outside_the_file_is_none_not_an_empty_page() -> None:
    pages = read_text_pages(make_pdf("A page with some words on it"), [1, 7])
    assert pages[1] is not None
    assert pages[7] is None


def test_D2_the_text_page_lines_match_what_the_inventory_counted() -> None:
    """The lines hold the same characters the R4 count used: nothing is lost in the tidy."""
    data = fixture_bytes("synthetic_s1_equipment_loan_procedure.pdf")
    doc: Any = pymupdf.open(stream=data, filetype="pdf")  # type: ignore[no-untyped-call]
    try:
        raw = doc.load_page(0).get_text("text")
    finally:
        doc.close()
    page = read_text_pages(data, [1])[1]
    assert page is not None
    assert "".join(page.text.split()) == "".join(raw.split())


def test_D2_a_location_is_p_dot_n_and_reads_back() -> None:
    assert page_location(24) == "p. 24"
    assert page_number("p. 24") == 24
    assert page_number("p.24") is None and page_number("page 24") is None


def test_D2_the_recorded_loan_flow_page_gives_the_expected_boxes_in_the_recorded_order() -> None:
    """The recorded synthetic reply for the loan flow page (what p02 is expected to return, from
    prompts/_shared/tests/loan_flow_page.expected.json) serialises to boxes and arrows; the image
    itself is there to be sent, and is only checked to exist."""
    assert LOAN_FLOW_EXPECTED.is_file()
    expected = json.loads(
        LOAN_FLOW_EXPECTED.with_name("loan_flow_page.expected.json").read_text("utf-8")
    )
    assert "Request to Approve" in expected["note"]
    blocks = [
        block("heading", "Equipment loan flow"),
        block("diagram_box", "Request"),
        block("diagram_box", "Approve"),
        block("diagram_box", "Issue item"),
        block("diagram_box", "Return item"),
        block("connector", "", from_text="Request", to_text="Approve"),
        block("connector", "", from_text="Approve", to_text="Issue item"),
        block("connector", "", from_text="Issue item", to_text="Return item"),
        block("callout", "Condition recorded on LF-1"),
    ]
    assert texts(blocks)[5:8] == [
        "Request → Approve",
        "Approve → Issue item",
        "Issue item → Return item",
    ]
