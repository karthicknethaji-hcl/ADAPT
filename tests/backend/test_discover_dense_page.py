"""A dense page (23 Nov 2026; spec 05 DIS-39, spec 02 AIS-12): one page of a form held more than 99
statements and more than 16,000 tokens of reply, so the old limits failed it for good. Now a page
can hold up to 999 units (the sequence of an id is three digits from the hundredth), a single page
whose reply is cut off is asked again with twice the room, and a call asks about 3 pages, not 5."""

from pathlib import Path

import pytest

from ai.gateway import GatewayError
from discover import config as discover_config
from discover import stage_units
from discover.ids import MAX_UNITS_PER_PAGE, UnitIdAllocator, unit_id
from tests.backend.discover_support import DiscoverRig, ScriptedGateway, p03_reply, unit
from tests.backend.test_discover_pages import _new_document

PROMPT = "p03.extract_evidence_units"
LINES = [f"Entry number {n} of the register must be signed by the clerk." for n in range(1, 121)]


def dense_pdf() -> bytes:
    """One page with 120 short lines, drawn small enough to stay on the page."""
    doc = _new_document()
    page = doc.new_page()
    page.insert_text((20, 20), "\n".join(LINES), fontsize=4)
    data: bytes = doc.tobytes()
    doc.close()
    return data


def dense_reply(count: int = 120) -> str:
    return p03_reply([unit(f"u-{n}", "S1", 1, LINES[n - 1]) for n in range(1, count + 1)])


def make_rig(tmp_path: Path, gateway: ScriptedGateway) -> DiscoverRig:
    data = dense_pdf()
    rig = DiscoverRig(tmp_path, gateway, extra_synthetic=[data])
    rig.confirm_baseline()
    rig.add("dense_page.pdf", data)
    return rig


def test_D2_an_id_has_three_digits_from_the_hundredth_unit_and_the_old_ids_do_not_change() -> None:
    assert unit_id("S1", 6, 1) == "EU-S1-006-01" and unit_id("S1", 6, 99) == "EU-S1-006-99"
    assert unit_id("S1", 6, 100) == "EU-S1-006-100" and unit_id("S1", 6, 999) == "EU-S1-006-999"
    allocator = UnitIdAllocator(["EU-S1-006-98", "EU-S1-006-99"])
    assert allocator.next("S1", 6) == "EU-S1-006-100"  # a page that had 99 goes on to 100
    assert MAX_UNITS_PER_PAGE == 999


def test_D2_a_page_with_more_than_99_units_is_kept_whole_with_ordered_ids(tmp_path: Path) -> None:
    gateway = ScriptedGateway().script(PROMPT, dense_reply())
    rig = make_rig(tmp_path, gateway)
    run, work = rig.go(units_only=True)
    assert run.status == "completed", run.error
    ids = [u.id for u in rig.units()]
    assert len(ids) == 120 and work.kept_units == 120
    assert ids[:2] == ["EU-S1-001-01", "EU-S1-001-02"]
    assert ids[98:101] == ["EU-S1-001-99", "EU-S1-001-100", "EU-S1-001-101"]  # 100 after 99
    assert ids[-1] == "EU-S1-001-120"
    assert (run.counts.proposed, run.counts.verified, run.counts.rejected) == (120, 120, 0)


def test_D2_a_single_page_whose_reply_is_cut_off_is_asked_again_with_twice_the_room(
    tmp_path: Path,
) -> None:
    def cut_off(_request: object) -> str:
        raise GatewayError("truncated", "The reply was cut off at max_tokens.", attempts=1)

    gateway = ScriptedGateway().script(PROMPT, cut_off, dense_reply())
    rig = make_rig(tmp_path, gateway)
    run, _ = rig.go(units_only=True)
    assert run.status == "completed", run.error
    first, second = gateway.calls(PROMPT)
    assert second.max_tokens == 2 * first.max_tokens
    assert len(rig.units()) == 120


def test_D2_a_single_page_that_is_still_cut_off_at_the_ceiling_fails_its_call_only(
    tmp_path: Path,
) -> None:
    def cut_off(_request: object) -> str:
        raise GatewayError("truncated", "The reply was cut off at max_tokens.", attempts=1)

    gateway = ScriptedGateway(strict=False).script(PROMPT, cut_off)
    rig = make_rig(tmp_path, gateway)
    run, _ = rig.go(units_only=True)
    assert run.status == "failed" and run.error is not None
    assert run.error.kind == "extraction_failed"
    assert len(gateway.calls(PROMPT)) == 2  # 16,000 and then 32,000, and then it gives up


def test_D2_an_extraction_call_asks_about_three_pages_not_five(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        stage_units, "P03_MAX_PAGES_PER_CALL", discover_config.P03_MAX_PAGES_PER_CALL
    )
    assert discover_config.P03_MAX_PAGES_PER_CALL == 3
    gateway = ScriptedGateway()
    from tests.backend.test_discover_pipeline_units import standard

    rig = standard(tmp_path, gateway)
    rig.go(stages=1)  # reads the pages only; the extraction calls are planned, not made
    planned = [(c.source_id, c.pages) for c in stage_units.calls_to_run(rig.environment())]
    assert planned[:2] == [("S1", (1, 2, 3)), ("S1", (4,))]
