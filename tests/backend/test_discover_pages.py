"""Stories: D1 (add and read documents: DIS-02 to 05, AIS-15 to 17) for the page inventory and the
page images. Every file here is synthetic (tests/fixtures or built in the test)."""

from typing import Any

import pymupdf
import pytest

from discover import config as discover_config
from discover import pdf_pages
from discover.errors import PageNotRendered, SourceRefused
from discover.models import PageRecord
from discover.pdf_pages import NOT_A_PDF, inventory_pages, render_page_png
from tests.backend.test_discover_guard import FIXTURES

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def fixture_bytes(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


def _new_document() -> Any:
    """PyMuPDF is partly untyped, so a document made in a test is typed Any."""
    return pymupdf.open()  # type: ignore[no-untyped-call]


def make_pdf(*page_texts: str | None) -> bytes:
    """A PDF with one page per entry: the text, or an empty page for None."""
    doc = _new_document()
    for text in page_texts:
        page = doc.new_page()
        if text:
            page.insert_text((72, 100), text)
    data: bytes = doc.tobytes()
    doc.close()
    return data


def encrypted_pdf() -> bytes:
    """A PDF that needs a password to open."""
    doc = _new_document()
    doc.new_page().insert_text((72, 100), "Some text on a page of a made up file.")
    data: bytes = doc.tobytes(
        encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="user", owner_pw="owner"
    )
    doc.close()
    return data


def kinds(records: list[PageRecord]) -> list[str]:
    return [record.kind for record in records]


# --- text, no text, unreadable (D1) ---------------------------------------------------------------


def test_D1_a_page_with_a_text_layer_is_read_as_text_and_an_image_only_page_goes_to_images() -> (
    None
):
    records = inventory_pages(fixture_bytes("synthetic_mixed_pages.pdf"))
    assert [r.page_no for r in records] == [1, 2]
    assert kinds(records) == ["text", "no_text"]
    assert records[0].text_chars >= discover_config.NO_TEXT_LAYER_MIN_CHARS
    assert records[1].text_chars == 0


def test_D1_the_no_text_rule_is_twenty_non_whitespace_characters_not_nineteen() -> None:
    nineteen = "abcdefghijklmnopqrs"
    twenty = "abcdefghijklmnopqrst"
    spaced = "abcdefghij   klmnopqrs   "  # 19 characters once the spaces are not counted
    records = inventory_pages(make_pdf(nineteen, twenty, spaced, None))
    assert [r.text_chars for r in records] == [19, 20, 19, 0]
    assert kinds(records) == ["no_text", "text", "no_text", "no_text"]


def test_D1_the_text_page_with_an_image_reports_the_images_as_figures_only() -> None:
    mixed = inventory_pages(fixture_bytes("synthetic_mixed_pages.pdf"))
    assert (mixed[0].image_count, mixed[0].largest_image_share) == (0, 0.0)
    assert mixed[1].image_count == 1
    # The picture is drawn 483.28 by 193.31 points on an A4 page (595.28 by 841.89).
    assert mixed[1].largest_image_share == pytest.approx(0.1864, abs=0.002)
    for record in mixed:
        assert 0 <= record.largest_image_share <= 1


def test_D1_every_page_gets_a_record_in_page_order() -> None:
    records = inventory_pages(fixture_bytes("synthetic_s1_equipment_loan_procedure.pdf"))
    assert [r.page_no for r in records] == [1, 2, 3, 4]
    assert kinds(records) == ["text"] * 4


def test_D1_a_page_that_cannot_be_loaded_is_listed_as_unreadable_never_skipped(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    real = pdf_pages._load_page

    def load(doc: object, index: int) -> object:
        if index == 1:
            raise RuntimeError("damaged page")
        return real(doc, index)

    monkeypatch.setattr(pdf_pages, "_load_page", load)
    records = inventory_pages(fixture_bytes("synthetic_s1_equipment_loan_procedure.pdf"))
    assert [r.page_no for r in records] == [1, 2, 3, 4]
    assert kinds(records) == ["text", "unreadable", "text", "text"]
    assert records[1].text_chars == 0 and records[1].image_count == 0


def test_D1_the_inventory_is_deterministic() -> None:
    data = fixture_bytes("synthetic_mixed_pages.pdf")
    assert inventory_pages(data) == inventory_pages(data)


# --- whole files refused, with a plain reason (D1) -----------------------------------------------


def test_D1_a_non_pdf_is_refused_by_its_content_with_the_exact_reason() -> None:
    for content in (b"just some text", b"PK\x03\x04 a zip", b"", b"\x89PNG\r\n\x1a\n" + bytes(40)):
        with pytest.raises(SourceRefused) as caught:
            inventory_pages(content)
        assert str(caught.value) == "Only PDF files can be added in this version."
    assert NOT_A_PDF == "Only PDF files can be added in this version."


def test_D1_a_pdf_marker_with_a_damaged_body_is_refused_whole() -> None:
    with pytest.raises(SourceRefused, match="could not be read as a PDF"):
        inventory_pages(b"%PDF-1.4\nthis is not a pdf body")


def test_D1_an_encrypted_pdf_is_refused() -> None:
    with pytest.raises(SourceRefused, match="encrypted"):
        inventory_pages(encrypted_pdf())


def test_D1_a_pdf_with_no_pages_is_refused() -> None:
    empty = (
        b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
        b"2 0 obj<</Type/Pages/Kids[]/Count 0>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF"
    )
    with pytest.raises(SourceRefused, match="no pages"):
        inventory_pages(empty)


def test_D1_a_file_over_the_size_bound_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    data = fixture_bytes("synthetic_s2_equipment_loan_quick_guide.pdf")
    monkeypatch.setattr(pdf_pages, "MAX_UPLOAD_BYTES", len(data) - 1)
    with pytest.raises(SourceRefused, match="larger than"):
        inventory_pages(data)
    monkeypatch.setattr(pdf_pages, "MAX_UPLOAD_BYTES", len(data))
    assert len(inventory_pages(data)) == 1


def test_D1_a_pdf_over_the_page_bound_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    data = fixture_bytes("synthetic_s1_equipment_loan_procedure.pdf")  # four pages
    monkeypatch.setattr(pdf_pages, "MAX_PAGES_PER_SOURCE", 3)
    with pytest.raises(SourceRefused, match="more than 3 pages"):
        inventory_pages(data)
    monkeypatch.setattr(pdf_pages, "MAX_PAGES_PER_SOURCE", 4)
    assert len(inventory_pages(data)) == 4


def test_D1_the_bounds_are_the_planned_ones() -> None:
    assert discover_config.MAX_UPLOAD_BYTES == 200 * 1024 * 1024
    assert discover_config.MAX_PAGES_PER_SOURCE == 1000


# --- page images (AIS-17) -------------------------------------------------------------------------


def test_AIS17_a_page_is_rendered_as_a_png_at_the_set_resolution() -> None:
    data = fixture_bytes("synthetic_mixed_pages.pdf")
    png = render_page_png(data, 2)
    assert png.startswith(PNG_SIGNATURE)
    width = int.from_bytes(png[16:20], "big")
    height = int.from_bytes(png[20:24], "big")
    scale = discover_config.RENDER_DPI / 72
    assert width == pytest.approx(595.2756 * scale, abs=1)
    assert height == pytest.approx(841.8897 * scale, abs=1)
    assert render_page_png(data, 2) == png  # the same bytes every time


def test_AIS17_a_page_outside_the_file_or_one_that_cannot_be_drawn_is_named() -> None:
    data = fixture_bytes("synthetic_mixed_pages.pdf")
    for page_no in (0, 3, -1):
        with pytest.raises(PageNotRendered) as caught:
            render_page_png(data, page_no)
        assert caught.value.page_no == page_no


def test_AIS17_a_file_refused_whole_cannot_be_rendered() -> None:
    with pytest.raises(SourceRefused):
        render_page_png(b"not a pdf", 1)
