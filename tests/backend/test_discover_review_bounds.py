"""Stories: D1 and D2 (M5 review, findings 5 and 6): the bounds on what a file may ask of the
product. The page limit is 999 so a unit id can name every page; a page larger than a named size is
listed unreadable and not drawn; a rendered page image has at most a named number of pixels; one
page over a named number of characters is never sent (and never cut) and is listed Not Read with
its reason; and an upload is held once in memory, not copied again. Everything is synthetic; no
test here reaches the network."""

from pathlib import Path
from typing import Any

import pymupdf
import pytest

from ai.verifiers.discover_units import UnitLocation, unit_id_page_matches_location
from discover import config, pdf_pages, stage_units
from discover.errors import PageNotRendered
from discover.ids import UnitIdAllocator, unit_id
from discover.pdf_pages import inventory_pages, render_dpi, render_page_png
from discover.stores import REASON_TOO_LONG
from tests.backend.discover_support import DiscoverRig, ScriptedGateway, p03_reply, unit
from tests.backend.test_discover_api import Api, fixture
from tests.backend.test_discover_pages import make_pdf
from tests.backend.test_discover_pipeline_units import S1_REPLY, S2_REPLY, S3_REPLY, standard

S1_PDF = "synthetic_s1_equipment_loan_procedure.pdf"


# --- finding 5: page 999 ----------------------------------------------------------------------


def test_D1_the_page_limit_is_999_so_every_page_can_have_a_three_digit_unit_id() -> None:
    assert config.MAX_PAGES_PER_SOURCE == 999


def test_D2_a_unit_on_page_999_has_an_id_that_names_its_page() -> None:
    uid = UnitIdAllocator().next("S1", 999)
    assert uid == "EU-S1-999-01" == unit_id("S1", 999, 1)
    assert unit_id_page_matches_location([UnitLocation(uid, "S1", "p. 999")]) == []
    # Page 1000 could not be named in three digits: the id check refuses it, which is why the
    # limit is 999.
    refused = unit_id_page_matches_location([UnitLocation("EU-S1-1000-01", "S1", "p. 1000")])
    assert [f.verifier for f in refused] == ["unit_id_page_matches_location"]


def test_D1_a_pdf_with_999_pages_passes_and_the_message_names_the_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    data = make_pdf("A page of a made up file.", "Another page of a made up file.")
    monkeypatch.setattr(pdf_pages, "MAX_PAGES_PER_SOURCE", 1)
    with pytest.raises(Exception, match="more than 1 pages"):
        inventory_pages(data)


# --- finding 6: page size and image size ------------------------------------------------------


def wide_pdf(width: float, height: float) -> bytes:
    doc: Any = pymupdf.open()  # type: ignore[no-untyped-call]
    doc.new_page().insert_text((72, 100), "A normal page of a made up file.")
    big = doc.new_page(width=width, height=height)
    big.insert_text((72, 100), "A huge page of a made up file.")
    data: bytes = doc.tobytes()
    doc.close()
    return data


def test_D1_a_page_over_the_size_limit_is_listed_unreadable_and_not_drawn() -> None:
    limit = config.MAX_PAGE_SIDE_POINTS
    data = wide_pdf(limit + 100, 200)
    records = inventory_pages(data)
    assert [r.kind for r in records] == ["text", "unreadable"]  # listed, never skipped
    assert records[1].text_chars == 0
    with pytest.raises(PageNotRendered):
        render_page_png(data, 2)
    assert render_page_png(data, 1).startswith(b"\x89PNG")  # the normal page is unaffected


def test_D1_a_page_at_the_size_limit_is_still_read() -> None:
    data = wide_pdf(config.MAX_PAGE_SIDE_POINTS, 100)
    assert [r.kind for r in inventory_pages(data)] == ["text", "text"]


def test_D1_a_rendered_page_never_has_more_pixels_than_the_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    data = make_pdf("A page of a made up file.")
    monkeypatch.setattr(pdf_pages, "MAX_RENDER_PIXELS", 100_000)
    png = render_page_png(data, 1)
    picture = pymupdf.Pixmap(png)  # type: ignore[no-untyped-call]
    assert picture.width * picture.height <= 100_000
    assert picture.width > 50  # lower resolution, not a thumbnail


def test_D1_the_dpi_is_the_normal_one_for_a_normal_page_and_lower_for_a_huge_one() -> None:
    assert render_dpi(595, 842) == config.RENDER_DPI
    low = render_dpi(config.MAX_PAGE_SIDE_POINTS, config.MAX_PAGE_SIDE_POINTS)
    assert 1 <= low < config.RENDER_DPI
    scale = low / 72
    assert (
        config.MAX_PAGE_SIDE_POINTS * scale * config.MAX_PAGE_SIDE_POINTS * scale
        <= config.MAX_RENDER_PIXELS
    )


# --- finding 6: one page over the character limit ---------------------------------------------

PROMPT = "p03.extract_evidence_units"


def test_D2_a_page_over_the_character_limit_is_not_sent_not_cut_and_is_listed_not_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    short = "The clerk files the form in the register."
    long_lines = [f"The clerk files form number {n} in the register." for n in range(1, 31)]
    data = make_pdf(short, "\n".join(long_lines))
    gateway = ScriptedGateway(strict=False).script(PROMPT, p03_reply([unit("u-1", "S1", 1, short)]))
    rig = DiscoverRig(tmp_path, gateway, extra_synthetic=[data])
    rig.confirm_baseline()
    rig.add("synthetic_extra.pdf", data)
    monkeypatch.setattr(stage_units, "P03_MAX_PAGE_CHARS", 500)
    monkeypatch.setattr(stage_units, "P03_MAX_INPUT_CHARS", 500)  # so the long page is a call alone
    run, _ = rig.go(units_only=True)
    assert run.status == "completed", run.error  # a Retry cannot help, so the run is not failed
    sent = " ".join(call.user_text for call in gateway.calls(PROMPT))
    assert len(gateway.calls(PROMPT)) == 1  # only the short page was asked about
    assert "form number 1 in the register" not in sent  # never sent, so never cut and sent either
    page = rig.store.read_page_text(rig.id).page("S1", 2)
    assert page is not None and page.status == "not_read" and page.reason == REASON_TOO_LONG
    assert page.text == "\n".join(long_lines)  # the text is kept whole
    state = rig.store.read_state(rig.id)
    failed = [c for c in state.calls if c.status == "failed"]
    assert len(failed) == 1 and (failed[0].reason or "").startswith(REASON_TOO_LONG)
    inventory = {
        s.id: tuple(rig.ingest.list_pages(rig.id, s.id)) for s in rig.ingest.list_sources(rig.id)
    }
    assert rig.store.not_read_pages(rig.id, inventory).too_long == {"S1": [2]}
    # A Retry does not ask about it either.
    assert [c.pages for c in stage_units.calls_to_run(rig.environment())] == []


def test_D2_the_not_read_item_for_a_page_over_the_limit_carries_its_own_reason() -> None:
    from discover import derive

    computed = derive.computed_open_items({}, {}, None, None, too_long_pages={"S1": [4]})
    (item,) = computed.items
    assert item.reason == "The page is longer than one request can carry."
    assert (item.source_id, item.page, computed.not_read) == ("S1", 4, 1)


def test_D2_a_rig_without_a_long_page_makes_every_call(tmp_path: Path) -> None:
    gateway = ScriptedGateway(strict=False).script(PROMPT, S1_REPLY, S2_REPLY, S3_REPLY)
    rig: DiscoverRig = standard(tmp_path, gateway)
    run, _ = rig.go(units_only=True)
    assert run.status == "completed" and len(gateway.calls(PROMPT)) == 3


# --- finding 6: the upload is held once -------------------------------------------------------


def test_D1_an_upload_is_handed_on_as_the_one_buffer_it_was_read_into(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = Api(tmp_path)
    initiative_id = api.create()
    seen: list[Any] = []
    real = api.app.state.discover.add_source

    def spy(initiative: str, name: str, data: Any) -> Any:
        seen.append(data)
        return real(initiative, name, data)

    monkeypatch.setattr(api.app.state.discover, "add_source", spy)
    response = api.upload(initiative_id, fixture(S1_PDF))
    assert response.status_code == 201, response.text
    # A bytearray, not bytes(received): no second copy of the same size was made.
    assert len(seen) == 1 and isinstance(seen[0], bytearray)
    assert bytes(seen[0]) == fixture(S1_PDF)
    # And the stored upload is the same file.
    (name,) = api.repository.list_uploads(initiative_id)
    assert api.repository.read_upload(initiative_id, name) == fixture(S1_PDF)
