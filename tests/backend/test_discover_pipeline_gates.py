"""Stories: D1 (unread pages are acknowledged before analysis: DIS-06), D2 (analysis needs documents
and a confirmed baseline: DIS-08), S-F7 (a refusal says why and that nothing was started: FND-13),
REF-09 (loaded reference data is never re-analysed) and R1 (live AI is off for data that is not
known to be synthetic). `check_can_start`. Every file and every reply is synthetic."""

import threading
from pathlib import Path

import pytest

from discover import pdf_pages
from discover.guard import OFF_REASON
from discover.pipeline import (
    REFUSED_ACTIVE,
    REFUSED_NO_AS_IS,
    REFUSED_NO_BASELINE,
    REFUSED_REFERENCE,
    REFUSED_UNREAD,
)
from frame.models import CapabilityMap
from tests.backend.discover_support import (
    S1_PDF,
    DiscoverRig,
    baseline_nodes,
    p03_reply,
    unit,
)
from tests.backend.test_discover_pages import make_pdf


def ready(tmp_path: Path) -> DiscoverRig:
    rig = DiscoverRig(tmp_path)
    rig.confirm_baseline()
    rig.add(S1_PDF)
    return rig


def test_D2_a_ready_initiative_may_start(tmp_path: Path) -> None:
    assert ready(tmp_path).refusal() is None


def test_D2_without_a_confirmed_frame_baseline_the_run_is_refused_before_it_starts(
    tmp_path: Path,
) -> None:
    rig = DiscoverRig(tmp_path)
    rig.add(S1_PDF)
    assert rig.refusal() == REFUSED_NO_BASELINE
    assert "Frame" in REFUSED_NO_BASELINE and "Nothing was started" in REFUSED_NO_BASELINE
    # A map that is only a draft, never confirmed, is no baseline either.
    rig.maps.write_map(
        rig.id, CapabilityMap(version=None, state="draft", mode="generated", nodes=baseline_nodes())
    )
    assert rig.refusal() == REFUSED_NO_BASELINE
    rig.confirm_baseline()
    assert rig.refusal() is None


def test_D1_unread_pages_must_be_acknowledged_before_analysis_can_start(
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
    assert rig.refusal() == REFUSED_UNREAD
    rig.store.acknowledge_unread(rig.id, {"S1": [2]})
    assert rig.refusal() is None
    ack = rig.store.read_state(rig.id).unread_acknowledged
    assert ack is not None and ack.by == "local" and ack.pages == {"S1": [2]}
    # Acknowledging a different page does not cover this one.
    rig.store.acknowledge_unread(rig.id, {"S1": [3]})
    assert rig.refusal() == REFUSED_UNREAD


def test_D2_a_source_that_is_not_a_known_synthetic_file_is_refused_while_the_switch_is_off(
    tmp_path: Path,
) -> None:
    real = make_pdf("A page of made-up words about a loan form.")
    rig = DiscoverRig(tmp_path)
    rig.confirm_baseline()
    rig.add(S1_PDF)
    rig.add("other.pdf", real)  # not in the committed list of synthetic hashes
    assert rig.refusal() == OFF_REASON == "Live AI is off: data-handling clearance not recorded"
    rig.switch_on = True
    assert rig.refusal() is None
    env = rig.environment()
    assert (env.non_synthetic_sources, env.switch_on) == (1, True)


def test_D2_a_synthetic_source_is_allowed_with_the_switch_off(tmp_path: Path) -> None:
    rig = ready(tmp_path)
    env = rig.environment()
    assert rig.switch_on is False and rig.refusal() is None
    assert (env.non_synthetic_sources, env.switch_on) == (0, False)


def test_D2_at_least_one_source_must_have_the_role_as_is(tmp_path: Path) -> None:
    rig = DiscoverRig(tmp_path)
    rig.confirm_baseline()
    assert rig.refusal() == REFUSED_NO_AS_IS  # no source at all
    rig.add(S1_PDF, role="Target")
    assert rig.refusal() == REFUSED_NO_AS_IS
    rig.ingest.set_role(rig.id, "S1", "As-Is")
    assert rig.refusal() is None


def test_REF_09_the_reference_initiative_is_never_analysed(tmp_path: Path) -> None:
    rig = ready(tmp_path)
    rig.repository.update_initiative(
        rig.id, lambda record: record.model_copy(update={"reference": True})
    )
    assert rig.refusal() == REFUSED_REFERENCE


def test_D2_a_second_run_is_refused_while_one_is_active(tmp_path: Path) -> None:
    release = threading.Event()
    arrived = threading.Event()

    def slow(request: object) -> str:
        arrived.set()
        assert release.wait(10)
        return p03_reply([unit("u-1", "S1", 1, "x")])

    rig = ready(tmp_path)
    rig.gateway.script("p03.extract_evidence_units", slow)
    started, _ = rig.begin(units_only=True)
    assert arrived.wait(10)
    assert rig.refusal() == REFUSED_ACTIVE
    release.set()
    rig.finish(started.run_id)


def test_S_F7_a_refusal_changes_nothing(tmp_path: Path) -> None:
    rig = DiscoverRig(tmp_path)
    rig.add(S1_PDF)
    before = rig.repository.change_marker(rig.id)
    assert rig.refusal() == REFUSED_NO_BASELINE
    assert rig.repository.change_marker(rig.id) == before
    assert rig.runs.list_runs(rig.id).runs == []
