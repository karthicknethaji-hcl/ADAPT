"""Stories: D1 and AIS-16 (M5 review, finding 9): the check "a vision page is forced to pending a
spot check by code" runs on the state the page record is stored in, so it can fail. Before, it ran
on a constant and could never fail while being listed as a check that ran. A fault is PLANTED in how
the record is built. Everything is synthetic; no test here reaches the network."""

import functools
from pathlib import Path
from typing import Any

import pytest

from discover import stage_read
from discover.stores import REASON_FAILED, StoredPage
from tests.backend.discover_support import MIXED_PDF, DiscoverRig, ScriptedGateway
from tests.backend.test_discover_pipeline_read import LOAN_FLOW

VERIFIER = "status_forced_to_vision_spot_check_pending_by_code"


def rig_with_a_vision_page(tmp_path: Path) -> DiscoverRig:
    gateway = ScriptedGateway().script("p02.transcribe_page", LOAN_FLOW)
    rig = DiscoverRig(tmp_path, gateway)
    rig.confirm_baseline()
    rig.add(MIXED_PDF)
    return rig


def test_AIS16_the_check_runs_on_the_stored_state_of_the_page(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[Any] = []
    real = getattr(stage_read, VERIFIER)

    @functools.wraps(real)
    def spy(units: Any) -> Any:
        seen.extend(units)
        return real(units)

    monkeypatch.setattr(stage_read, VERIFIER, spy)
    rig = rig_with_a_vision_page(tmp_path)
    run, _ = rig.go(stages=1)
    assert run.status == "completed", run.error
    page = rig.store.read_page_text(rig.id).page("S1", 2)
    assert page is not None
    (state,) = seen
    # What the check saw is what was stored, read back from the store.
    assert (state.mode, state.verification) == (page.mode, page.verification)
    assert state.verification == "vision_spot_check_pending"


def test_AIS16_a_fault_in_how_the_record_is_built_fails_the_check_and_the_page_is_not_kept_as_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = stage_read._stored_transcription

    def faulty(*args: Any, **kwargs: Any) -> StoredPage:
        page: StoredPage = real(*args, **kwargs)
        return page.model_copy(update={"verification": None})  # the planted fault

    monkeypatch.setattr(stage_read, "_stored_transcription", faulty)
    rig = rig_with_a_vision_page(tmp_path)
    run, work = rig.go(stages=1)
    assert [(r.verifier, r.unit) for r in run.rejections] == [(VERIFIER, "S1/p. 2")]
    assert "its verification is none" in run.rejections[0].reason
    page = rig.store.read_page_text(rig.id).page("S1", 2)
    assert page is not None and page.status == "not_read" and page.reason == REASON_FAILED
    assert page.verification is None and page.lines == []  # nothing the model wrote is kept as read
    assert work.kept_pages == 0 and work.transcribed == []
    assert any("stored state failed a check" in warning for warning in run.warnings)


def test_AIS16_a_page_the_model_could_not_read_has_nothing_to_check_and_is_not_rejected(
    tmp_path: Path,
) -> None:
    from tests.backend.discover_support import block, p02_reply

    gateway = ScriptedGateway().script(
        "p02.transcribe_page", p02_reply([block("paragraph", "x")], readable=False)
    )
    rig = DiscoverRig(tmp_path, gateway)
    rig.confirm_baseline()
    rig.add(MIXED_PDF)
    run, _ = rig.go(stages=1)
    # The prompt names the check, so the run only completes if it ran (it fails closed otherwise).
    assert run.status == "completed" and run.rejections == [], run.error
