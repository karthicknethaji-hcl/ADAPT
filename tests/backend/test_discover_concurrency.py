"""The hard gate of the performance work (23 Nov 2026; spec 02 AIS-12, AIS-13; spec 05 DIS-39): the
evidence-unit calls may run at the same time only if the result does not depend on which call
finishes first. Replies here are chosen from the pages in the request, never from the order of the
calls, and the slow call is the first one, so with several workers the last call finishes first.

Covered: the same ids, units, pages and call records at 1, 2 and 4 workers; a reply cut off and
asked again as two halves; one failing call that does not stop the others; Cancel while a call is
on its way, with the late reply changing nothing afterwards."""

import json
import re
import threading
import time
from pathlib import Path
from typing import Any

import pytest

from ai.gateway import GatewayRequest
from discover.stores import REASON_FAILED
from repository.models import Unit
from tests.backend.discover_support import (
    DiscoverRig,
    ScriptedGateway,
    block,
    p02_reply,
)
from tests.backend.test_discover_pages import make_pdf
from tests.backend.test_discover_pipeline_units import (
    HALF_ONE,
    HALF_TWO,
    S1_REPLY,
    S2_REPLY,
    S3_REPLY,
    cut_off,
    standard,
)

PROMPT = "p03.extract_evidence_units"


def pages_in(request: GatewayRequest) -> tuple[str, set[int]]:
    """The source and the pages a request asks about, read from the pages block of its prompt."""
    found = re.findall(
        r'"location":"p\. (\d+)","mode":"[a-z]+","source_id":"(S\d+)"', request.user_text
    )
    sources = {source for _, source in found}
    assert len(sources) == 1, "a call never mixes sources"
    return sources.pop(), {int(page) for page, _ in found}


def by_pages(request: GatewayRequest) -> str:
    """The reply for the pages in the request. The first source is the slowest."""
    source, _ = pages_in(request)
    if source == "S1":
        time.sleep(0.25)
        return S1_REPLY
    if source == "S2":
        time.sleep(0.05)
        return S2_REPLY
    return S3_REPLY


def by_pages_with_a_cut_off(request: GatewayRequest) -> str:
    """The four pages of the first source are too much for one reply: asked as two halves."""
    source, pages = pages_in(request)
    if source != "S1":
        return by_pages(request)
    if {1, 3} <= pages:
        time.sleep(0.1)
        return cut_off(request)
    time.sleep(0.2)
    return HALF_ONE if 1 in pages else HALF_TWO


def by_pages_with_a_bad_second_source(request: GatewayRequest) -> str:
    if pages_in(request)[0] == "S2":
        return "this is not json"
    return by_pages(request)


def extra(stored: Unit) -> dict[str, Any]:
    return dict(stored.model_extra or {})


def snapshot(rig: DiscoverRig) -> dict[str, Any]:
    """What the run stored, without the times, which a shared clock gives out in finishing order."""
    pages = rig.store.read_page_text(rig.id)
    return {
        "units": [
            (
                u.id,
                u.source_id,
                u.location,
                u.excerpt,
                u.verification,
                u.basis,
                u.confidence,
                extra(u).get("call_id"),
                extra(u).get("call_pages"),
                extra(u).get("temp_id"),
            )
            for u in rig.units()
        ],
        "calls": sorted(
            (c.call_id, c.status, tuple(c.pages), c.reason)
            for c in rig.store.read_state(rig.id).calls
        ),
        "pages": sorted(
            (source.id, page.page_no, page.status, page.reason)
            for source in rig.ingest.list_sources(rig.id)
            for page in pages.ordered(source.id)
        ),
    }


def run_with(
    tmp_path: Path, reply: Any, workers: int, name: str
) -> tuple[DiscoverRig, dict[str, Any], Any]:
    gateway = ScriptedGateway(strict=False).script(PROMPT, reply)
    rig = standard(tmp_path / name, gateway)
    rig.concurrency = workers
    run, _ = rig.go(units_only=True)
    return rig, snapshot(rig), run


@pytest.mark.parametrize("workers", [2, 4])
def test_P1_the_same_units_ids_pages_and_call_records_at_one_and_several_workers(
    tmp_path: Path, workers: int
) -> None:
    _, serial, serial_run = run_with(tmp_path, by_pages, 1, "one")
    rig, several, run = run_with(tmp_path, by_pages, workers, f"many{workers}")
    assert serial_run.status == "completed" and run.status == "completed", run.error
    assert several == serial
    assert [row[0] for row in several["units"]][:2] == ["EU-S1-001-01", "EU-S1-001-02"]
    assert (run.counts.proposed, run.counts.verified, run.counts.rejected) == (8, 8, 0)
    assert run.kept == 8
    calls = rig.run_files(run.run_id)["result"]["calls"]
    assert [(c["call_id"], c["status"]) for c in calls] == [
        ("X-S1-001-004", "done"),
        ("X-S2-001-001", "done"),
        ("X-S3-001-001", "done"),
    ]  # the run's list of calls is in plan order, whichever finished first


def test_P1_calls_really_overlap_with_several_workers(tmp_path: Path) -> None:
    """Without this the equivalence above could pass because nothing ran at the same time."""
    running = {"now": 0, "peak": 0}
    lock = threading.Lock()

    def slow(request: GatewayRequest) -> str:
        with lock:
            running["now"] += 1
            running["peak"] = max(running["peak"], running["now"])
        try:
            return by_pages(request)
        finally:
            with lock:
                running["now"] -= 1

    run_with(tmp_path, slow, 4, "overlap")
    assert running["peak"] >= 2


@pytest.mark.parametrize("workers", [2, 4])
def test_P1_a_reply_cut_off_is_asked_again_as_two_halves_with_the_same_result(
    tmp_path: Path, workers: int
) -> None:
    _, serial, serial_run = run_with(tmp_path, by_pages_with_a_cut_off, 1, "one")
    rig, several, run = run_with(tmp_path, by_pages_with_a_cut_off, workers, f"many{workers}")
    assert serial_run.status == "completed" and run.status == "completed", run.error
    assert several == serial
    done = {c[0]: c[2] for c in several["calls"] if c[1] == "done"}
    assert done["X-S1-001-002"] == (1, 2) and done["X-S1-003-004"] == (3, 4)
    assert done["X-S1-001-004"] == (1, 2, 3, 4)  # the whole call is done when both halves are
    assert len(rig.units()) == 8


@pytest.mark.parametrize("workers", [1, 4])
def test_P1_one_call_that_fails_its_checks_does_not_stop_the_others(
    tmp_path: Path, workers: int
) -> None:
    _, serial, _ = run_with(tmp_path, by_pages_with_a_bad_second_source, 1, "one")
    _, several, run = run_with(tmp_path, by_pages_with_a_bad_second_source, workers, "many")
    assert run.status == "failed" and run.error is not None
    assert run.error.kind == "extraction_failed" and run.error.retryable is True
    assert "1 of 3 extraction call(s) failed" in run.error.message
    assert several == serial
    assert {c[0]: c[1] for c in several["calls"]} == {
        "X-S1-001-004": "done",
        "X-S2-001-001": "failed",
        "X-S3-001-001": "done",
    }
    assert [row[0] for row in several["units"]][-1] == "EU-S3-001-01"


def wait_for(condition: Any, seconds: float = 10.0) -> bool:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(0.02)
    return False


def test_P1_cancel_with_a_call_on_its_way_keeps_the_verified_and_a_late_reply_changes_nothing(
    tmp_path: Path,
) -> None:
    release = threading.Event()

    def held_first(request: GatewayRequest) -> str:
        if pages_in(request)[0] == "S1":
            release.wait(20)  # a call already on its way when the user chooses Cancel
            return S1_REPLY
        return by_pages(request)

    gateway = ScriptedGateway(strict=False).script(PROMPT, held_first)
    rig = standard(tmp_path, gateway)
    rig.concurrency = 4
    started, work = rig.begin(units_only=True)
    try:
        assert wait_for(lambda: len(rig.units()) == 2), "the two quick calls were not stored"
        rig.runs.cancel(rig.id, started.run_id)
        run = rig.finish(started.run_id)
        assert run.status == "partial" and run.kept == 2
        before_units = [u.id for u in rig.units()]
        before_record = (
            rig.data_dir / "initiatives" / rig.id / "runs" / started.run_id / "run.json"
        ).read_bytes()
        before_state = {c.call_id: c.status for c in rig.store.read_state(rig.id).calls}
        assert before_state == {
            "X-S1-001-004": "cancelled",
            "X-S2-001-001": "done",
            "X-S3-001-001": "done",
        }
    finally:
        release.set()  # the late reply arrives now
    time.sleep(0.5)
    assert [u.id for u in rig.units()] == before_units  # no late write
    after = (
        rig.data_dir / "initiatives" / rig.id / "runs" / started.run_id / "run.json"
    ).read_bytes()
    assert json.loads(after) == json.loads(before_record)  # and the closed record did not change
    assert {c.call_id: c.status for c in rig.store.read_state(rig.id).calls} == before_state
    assert work.kept_units == 2
    # Retry asks for the one call that did not finish, and the ids carry on.
    gateway.script(PROMPT, by_pages)
    again, _ = rig.go(units_only=True)
    assert again.status == "completed", again.error
    assert len(rig.units()) == 8


# --- stage 1: pages with no text layer, one vision call each ----------------------------------

LOAN_FLOW_PAGE = p02_reply(
    [block("heading", "Equipment loan flow"), block("diagram_box", "Request")],
    notes=["A synthetic page."],
)


def page_number_in(request: GatewayRequest) -> int:
    found = re.search(r"p\. (\d+)", request.user_text)
    assert found is not None
    return int(found.group(1))


def vision_rig(tmp_path: Path, reply: Any, workers: int, name: str) -> DiscoverRig:
    data = make_pdf(None, None, None, None, None, None)
    gateway = ScriptedGateway(strict=False).script("p02.transcribe_page", reply)
    rig = DiscoverRig(tmp_path / name, gateway, extra_synthetic=[data])
    rig.confirm_baseline()
    rig.add("six_images.pdf", data)
    rig.concurrency = workers
    return rig


def pages_snapshot(rig: DiscoverRig) -> list[tuple[Any, ...]]:
    stored = rig.store.read_page_text(rig.id)
    return [
        (page.page_no, page.status, page.mode, page.reason, page.verification, page.text)
        for page in stored.ordered("S1")
    ]


def earlier_pages_are_slower(request: GatewayRequest) -> str:
    time.sleep(0.06 * (7 - page_number_in(request)))  # page 6 answers first
    return LOAN_FLOW_PAGE


def page_four_fails_its_checks(request: GatewayRequest) -> str:
    if page_number_in(request) == 4:
        return "this is not json"
    return earlier_pages_are_slower(request)


@pytest.mark.parametrize("workers", [2, 4])
def test_P1_the_same_pages_and_counts_at_one_and_several_workers(
    tmp_path: Path, workers: int
) -> None:
    serial = vision_rig(tmp_path, earlier_pages_are_slower, 1, "one")
    serial_run, serial_work = serial.go(stages=1)
    several = vision_rig(tmp_path, earlier_pages_are_slower, workers, "many")
    run, work = several.go(stages=1)
    assert serial_run.status == "completed" and run.status == "completed", run.error
    assert pages_snapshot(several) == pages_snapshot(serial)
    assert work.transcribed == serial_work.transcribed == [f"T-S1-00{n}" for n in range(1, 7)]
    assert (run.counts.proposed, run.counts.verified, run.counts.rejected) == (6, 6, 0)
    assert run.kept == 6 and work.kept_pages == 6


def test_P1_a_page_that_fails_its_checks_is_not_read_and_the_other_pages_still_read(
    tmp_path: Path,
) -> None:
    serial = vision_rig(tmp_path, page_four_fails_its_checks, 1, "one")
    serial.go(stages=1)
    several = vision_rig(tmp_path, page_four_fails_its_checks, 4, "many")
    run, work = several.go(stages=1)
    assert run.status == "completed", run.error
    assert pages_snapshot(several) == pages_snapshot(serial)
    states = {row[0]: (row[1], row[3]) for row in pages_snapshot(several)}
    assert states[4][0] == "not_read" and states[4][1] == REASON_FAILED
    assert all(states[n][0] == "read" for n in (1, 2, 3, 5, 6))
    assert work.kept_pages == 5
