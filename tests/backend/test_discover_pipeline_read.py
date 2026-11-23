"""Stories: D1 (add and read documents: DIS-04, DIS-05), D2 (analysis: DIS-08), A6 (a document is
data, never instructions: AIS-06), A4 (failure is visible: AIS-13) and S-F7 (a run that cannot go on
says what failed and what was kept: FND-13). Stage 1, "Reading the documents". Every page and every
reply is synthetic."""

from pathlib import Path

import pytest

from ai.gateway import GatewayError
from discover import pdf_pages
from discover.pipeline import STAGE_NAMES
from discover.stores import REASON_FAILED, REASON_UNREADABLE
from tests.backend.discover_support import (
    MIXED_PDF,
    S1_PDF,
    DiscoverRig,
    ScriptedGateway,
    block,
    p02_reply,
)
from tests.backend.test_discover_pages import fixture_bytes

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

LOAN_FLOW = p02_reply(
    [
        block("heading", "Equipment loan flow"),
        block("diagram_box", "Request"),
        block("diagram_box", "Approve"),
        block("connector", "connector", from_text="Request", to_text="Approve"),
        block("connector", "", from_text="Approve", to_text=None),
        block("table", "", rows=[["Role", "Duty"], ["Store keeper", "Checks the item"]]),
        block("callout", "Condition recorded on LF-1", illegible=True),
    ],
    regions=[("lower right corner", "blurred")],
    notes=["The last arrow has no clear end."],
)


def test_D2_the_five_stages_are_named_exactly_as_the_screen_shows_them() -> None:
    assert STAGE_NAMES == (
        "Reading the documents",
        "Extracting steps and roles",
        "Building the process map",
        "Linking steps to the capability map",
        "Finding gaps and unknowns",
    )


def test_D1_text_pages_are_read_by_code_with_no_model_call(tmp_path: Path) -> None:
    rig = DiscoverRig(tmp_path)
    rig.confirm_baseline()
    rig.add(S1_PDF)
    run, work = rig.go(stages=1)
    assert run.status == "completed" and run.stages[0].status == "done"
    assert rig.gateway.requests == []
    pages = rig.store.read_page_text(rig.id)
    assert [p.page_no for p in pages.ordered("S1")] == [1, 2, 3, 4]
    first = pages.page("S1", 1)
    assert first is not None and first.mode == "text" and first.status == "read"
    assert first.lines[0].kind == "text"
    assert first.lines[0].text.startswith("1. Request. The borrower submits")
    assert first.serialiser_version == "serialise-2" and first.verification is None
    assert work.kept_pages == 0


def test_D1_a_page_with_no_text_goes_to_vision_as_one_image_and_is_pending_a_check(
    tmp_path: Path,
) -> None:
    gateway = ScriptedGateway().script("p02.transcribe_page", LOAN_FLOW)
    rig = DiscoverRig(tmp_path, gateway)
    rig.confirm_baseline()
    rig.add(MIXED_PDF)
    run, work = rig.go(stages=1)
    assert run.status == "completed", run.error
    (request,) = gateway.calls("p02.transcribe_page")
    assert len(request.images) == 1 and request.images[0].media_type == "image/png"
    assert request.images[0].data.startswith(PNG_SIGNATURE)
    assert "S1" in request.user_text and "p. 2" in request.user_text
    page = rig.store.read_page_text(rig.id).page("S1", 2)
    assert page is not None and page.mode == "vision" and page.status == "read"
    # The status is forced to pending by code, whatever the model said (AIS-16).
    assert page.verification == "vision_spot_check_pending"
    assert [(line.text, line.kind) for line in page.lines] == [
        ("Equipment loan flow", "heading"),
        ("Request", "diagram_box"),
        ("Approve", "diagram_box"),
        ("Request → Approve", "connector"),
        ("Approve → [unclear]", "connector"),
        ("Role | Duty", "table"),
        ("Store keeper | Checks the item", "table"),
        ("Condition recorded on LF-1 [illegible]", "callout"),
    ]
    # The regions and the notes are on the page record and never in the text.
    assert page.partly_read_regions == 1 and page.unreadable_regions[0].reason == "blurred"
    assert page.notes == ["The last arrow has no clear end."]
    assert "blurred" not in page.text and "no clear end" not in page.text
    assert "connector" not in page.text
    assert (run.counts.proposed, run.counts.verified, run.counts.rejected) == (1, 1, 0)
    assert work.kept_pages == 1 and work.transcribed == ["T-S1-002"]
    assert run.kept == 1 and run.status == "completed"
    # The first page of that file has a text layer and was not sent.
    first = rig.store.read_page_text(rig.id).page("S1", 1)
    assert first is not None and first.mode == "text"


def test_D1_a_page_the_model_cannot_read_is_listed_not_read_and_not_asked_again(
    tmp_path: Path,
) -> None:
    gateway = ScriptedGateway().script(
        "p02.transcribe_page",
        p02_reply([block("paragraph", "stray words")], readable=False, notes=["too blurred"]),
    )
    rig = DiscoverRig(tmp_path, gateway)
    rig.confirm_baseline()
    rig.add(MIXED_PDF)
    run, _ = rig.go(stages=1)
    page = rig.store.read_page_text(rig.id).page("S1", 2)
    assert page is not None and page.status == "not_read" and page.reason == REASON_UNREADABLE
    assert page.lines == [] and page.verification is None
    inventory = {"S1": tuple(rig.ingest.list_pages(rig.id, "S1"))}
    assert rig.store.not_read_pages(rig.id, inventory).unreadable == {"S1": [2]}
    # A second run does not ask again of the same image.
    again, _ = rig.go(stages=1)
    assert again.status == "completed" and len(gateway.calls("p02.transcribe_page")) == 1


def test_D1_a_page_that_cannot_be_drawn_is_listed_not_read_and_never_sent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rig = DiscoverRig(tmp_path)
    rig.confirm_baseline()
    real = pdf_pages._load_page

    def load(doc: object, index: int) -> object:
        if index == 1:
            raise RuntimeError("damaged page")
        return real(doc, index)

    with monkeypatch.context() as patch:
        patch.setattr(pdf_pages, "_load_page", load)
        rig.add(S1_PDF)
    inventory = {"S1": tuple(rig.ingest.list_pages(rig.id, "S1"))}
    assert [r.kind for r in inventory["S1"]] == ["text", "unreadable", "text", "text"]
    run, _ = rig.go(stages=1)
    assert run.status == "completed" and rig.gateway.requests == []
    page = rig.store.read_page_text(rig.id).page("S1", 2)
    assert page is not None and page.status == "not_read" and page.reason == REASON_UNREADABLE
    assert rig.store.not_read_pages(rig.id, inventory).unreadable == {"S1": [2]}


def test_A4_a_reply_with_an_excluded_term_is_thrown_away_and_the_page_is_asked_again(
    tmp_path: Path,
) -> None:
    bad = p02_reply(
        [block("paragraph", "A tidy page")], notes=["This page shows the process maturity."]
    )
    gateway = ScriptedGateway().script("p02.transcribe_page", bad, LOAN_FLOW)
    rig = DiscoverRig(tmp_path, gateway)
    rig.confirm_baseline()
    rig.add(MIXED_PDF)
    run, work = rig.go(stages=1)
    assert run.status == "completed", run.error
    assert len(gateway.calls("p02.transcribe_page")) == 2
    assert any("forbidden_terms_absent" in warning for warning in run.warnings)
    assert any("asked again (attempt 2 of 3)" in warning for warning in run.warnings)
    assert [(f["call"], f["rule"]) for f in work.failed_asks] == [(1, "forbidden_terms_absent")]
    page = rig.store.read_page_text(rig.id).page("S1", 2)
    assert page is not None and page.status == "read"
    assert "tidy page" not in page.text  # the thrown-away reply left nothing behind


def test_S_F7_three_failed_asks_list_the_page_not_read_and_the_run_goes_on(
    tmp_path: Path,
) -> None:
    gateway = ScriptedGateway().script("p02.transcribe_page", "not json", "{}", "[1, 2]")
    rig = DiscoverRig(tmp_path, gateway)
    rig.confirm_baseline()
    rig.add(MIXED_PDF)
    run, work = rig.go(stages=1)
    assert run.status == "completed"
    assert len(gateway.calls("p02.transcribe_page")) == 3
    assert [f["rule"] for f in work.failed_asks] == ["schema_valid"] * 3
    page = rig.store.read_page_text(rig.id).page("S1", 2)
    assert page is not None and page.status == "not_read" and page.reason == REASON_FAILED
    inventory = {"S1": tuple(rig.ingest.list_pages(rig.id, "S1"))}
    assert rig.store.not_read_pages(rig.id, inventory).failed == {"S1": [2]}
    assert any("could not be transcribed" in warning for warning in run.warnings)


def test_S_F7_a_page_whose_reply_is_cut_off_is_listed_not_read_and_the_run_goes_on(
    tmp_path: Path,
) -> None:
    def cut_off(_: object) -> str:
        raise GatewayError(
            "truncated", "The reply was cut off at max_tokens (8000). It is not complete."
        )

    gateway = ScriptedGateway().script("p02.transcribe_page", cut_off, cut_off, cut_off)
    rig = DiscoverRig(tmp_path, gateway)
    rig.confirm_baseline()
    rig.add(MIXED_PDF)
    run, _ = rig.go(stages=1)
    assert run.status == "completed", run.error
    page = rig.store.read_page_text(rig.id).page("S1", 2)
    assert page is not None and page.status == "not_read" and page.reason == REASON_FAILED
    assert any("could not be transcribed (truncated)" in warning for warning in run.warnings)
    # It was asked again with twice the room, twice, and then given up for this page.
    limits = [r.max_tokens for r in gateway.calls("p02.transcribe_page")]
    assert limits == [8000, 16000, 32000]


def test_S_F7_a_retry_transcribes_only_the_page_that_failed_and_keeps_the_ones_that_read(
    tmp_path: Path,
) -> None:
    from tests.backend.test_discover_pages import make_pdf

    data = make_pdf(None, None)
    gateway = ScriptedGateway().script("p02.transcribe_page", LOAN_FLOW, "x", "x", "x", LOAN_FLOW)
    rig = DiscoverRig(tmp_path, gateway, extra_synthetic=[data])
    rig.confirm_baseline()
    rig.add("two_images.pdf", data)
    first, _ = rig.go(stages=1)
    pages = rig.store.read_page_text(rig.id)
    assert [(p.page_no, p.status) for p in pages.ordered("S1")] == [(1, "read"), (2, "not_read")]
    assert len(gateway.calls("p02.transcribe_page")) == 4
    second, _ = rig.go(stages=1)
    assert second.status == "completed"
    assert len(gateway.calls("p02.transcribe_page")) == 5  # only page 2 was asked again
    pages = rig.store.read_page_text(rig.id)
    assert [(p.page_no, p.status) for p in pages.ordered("S1")] == [(1, "read"), (2, "read")]


def test_D2_cancel_stops_at_the_next_call_and_keeps_the_pages_already_read(
    tmp_path: Path,
) -> None:
    from tests.backend.test_discover_pages import make_pdf

    data = make_pdf(None, None, None)
    gateway = ScriptedGateway(strict=False).script("p02.transcribe_page", LOAN_FLOW)
    rig = DiscoverRig(tmp_path, gateway, extra_synthetic=[data])
    rig.confirm_baseline()
    rig.add("three_images.pdf", data)
    seen: list[str] = []

    def cancel_after_first(request: object) -> None:
        if not seen:
            seen.append("x")
            started_id = rig.runs.list_runs(rig.id).runs[-1].run_id
            rig.runs.cancel(rig.id, started_id)

    gateway.after_call = cancel_after_first
    run, work = rig.go(stages=1)
    # The reply that came after Cancel is stored and its page is not kept; no later call was made.
    assert run.status == "cancelled"
    assert len(gateway.calls("p02.transcribe_page")) == 1
    assert rig.store.read_page_text(rig.id).page("S1", 1) is None
    assert work.kept_pages == 0
    # A Retry starts the pages again from where the run stopped.
    gateway.after_call = None
    again, _ = rig.go(stages=1)
    assert again.status == "completed"
    assert len(gateway.calls("p02.transcribe_page")) == 4
    assert fixture_bytes(S1_PDF)  # the committed fixtures are untouched
