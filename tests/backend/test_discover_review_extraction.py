"""Stories: D2 and S-F7 (M5 review, finding 2): an extraction call changes three files (the units,
the page marks and the call record), so a failure between them must never make a Retry add a
second set of units for the same pages. The failure is planted with a WriteFailed after the units
were written. Everything is synthetic; no test here reaches the network."""

from pathlib import Path

import pytest

from discover import stage_units
from repository.errors import WriteFailed
from tests.backend.discover_support import DiscoverRig, ScriptedGateway
from tests.backend.test_discover_pipeline_units import S1_REPLY, S2_REPLY, S3_REPLY, standard

PROMPT = "p03.extract_evidence_units"


def planted(monkeypatch: pytest.MonkeyPatch, where: str) -> list[int]:
    """Make the named write of a call fail ONCE, after the units were written. Returns a list
    that holds one entry per failure planted."""
    real = getattr(stage_units, where)
    failures: list[int] = []

    def failing(*args: object, **kwargs: object) -> object:
        if not failures:
            failures.append(1)
            raise WriteFailed(
                "pages", "planted failure between the writes of a call", retryable=True
            )
        return real(*args, **kwargs)

    monkeypatch.setattr(stage_units, where, failing)
    return failures


def quotes_by_page(rig: DiscoverRig) -> list[tuple[str, str, str]]:
    return sorted((u.source_id, u.location, u.label) for u in rig.units())


def test_S_F7_a_failure_after_the_units_write_leaves_no_duplicates_after_retry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    gateway = ScriptedGateway(strict=False).script(PROMPT, S1_REPLY, S2_REPLY, S3_REPLY)
    rig = standard(tmp_path, gateway)
    failures = planted(monkeypatch, "_mark_pages")
    first, _ = rig.go(units_only=True)
    assert failures == [1]
    assert first.status == "failed" and first.error is not None
    assert first.error.kind == "storage" and first.error.retryable is True
    written = [u.id for u in rig.units()]
    assert len(written) == 6  # S1's call wrote its six units before the failure
    calls_before = len(gateway.calls(PROMPT))
    again, _ = rig.go(units_only=True)
    assert again.status == "completed", again.error
    # No second set for S1's pages: the same ids, the same quotes, once each.
    after = rig.units()
    assert [u.id for u in after][:6] == written
    keys = [(u.source_id, u.location, u.label) for u in after]
    assert len(keys) == len(set(keys)), "a quote was stored twice"
    assert len(after) == 8  # six of S1, then one each of S2 and S3
    # S1's pages were not asked about again; only S2 and S3 were.
    new = gateway.calls(PROMPT)[calls_before:]
    assert len(new) == 2
    assert all("Return the item within 7 days" not in call.user_text for call in new)
    # The failure left the pages unmarked and the call unrecorded; the Retry finished both.
    state = rig.store.read_state(rig.id)
    assert {c.call_id: c.status for c in state.calls}["X-S1-001-004"] == "done"
    for number in (1, 2, 3):
        page = rig.store.read_page_text(rig.id).page("S1", number)
        assert page is not None and page.status == "read" and page.reason is None


def test_S_F7_a_failure_when_the_call_is_recorded_leaves_no_duplicates_after_retry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    gateway = ScriptedGateway(strict=False).script(PROMPT, S1_REPLY, S2_REPLY, S3_REPLY)
    rig = standard(tmp_path, gateway)
    real = type(rig.store).record_calls
    failed: list[int] = []

    def failing(self: object, initiative_id: str, calls: object) -> None:
        if not failed:
            failed.append(1)
            raise WriteFailed(
                "discover_state", "planted failure after the pages were marked", retryable=True
            )
        real(self, initiative_id, calls)  # type: ignore[arg-type]

    monkeypatch.setattr(type(rig.store), "record_calls", failing)
    first, _ = rig.go(units_only=True)
    assert failed == [1] and first.status == "failed"
    written = [u.id for u in rig.units()]
    assert len(written) == 6
    monkeypatch.undo()
    again, _ = rig.go(units_only=True)
    assert again.status == "completed", again.error
    keys = [(u.source_id, u.location, u.label) for u in rig.units()]
    assert len(keys) == len(set(keys)) == 8
    assert [u.id for u in rig.units()][:6] == written


def test_S_F7_a_page_that_has_units_is_never_planned_again_even_if_its_call_is_unrecorded(
    tmp_path: Path,
) -> None:
    gateway = ScriptedGateway(strict=False).script(PROMPT, S1_REPLY, S2_REPLY, S3_REPLY)
    rig = standard(tmp_path, gateway)
    first, _ = rig.go(units_only=True)
    assert first.status == "completed"
    # Forget that the calls were recorded: the units alone must keep the pages out of the plan.
    rig.store.update_state(rig.id, lambda state: state.model_copy(update={"calls": []}))
    env = rig.environment()
    stage_units.settle_written_calls(env, "run-9", rig.units())
    assert stage_units.calls_to_run(env) == []
    # Even without settling, no page that holds a unit is planned (page 4 has none: no content).
    planned = [call.pages for call in stage_units.calls_to_run(rig.environment())]
    assert all(page not in call for call in planned for page in (1, 2, 3))


def test_S_F7_settling_marks_a_page_with_units_read_and_records_its_call(tmp_path: Path) -> None:
    gateway = ScriptedGateway(strict=False).script(PROMPT, S1_REPLY, S2_REPLY, S3_REPLY)
    rig = standard(tmp_path, gateway)
    rig.go(units_only=True)
    page = rig.store.read_page_text(rig.id).page("S2", 1)
    assert page is not None
    rig.store.put_pages(
        rig.id, "S2", [page.model_copy(update={"status": "not_read", "reason": "x"})]
    )
    rig.store.update_state(
        rig.id,
        lambda s: s.model_copy(update={"calls": [c for c in s.calls if c.source_id != "S2"]}),
    )
    stage_units.settle_written_calls(rig.environment(), "run-9", rig.units())
    fixed = rig.store.read_page_text(rig.id).page("S2", 1)
    assert fixed is not None and fixed.status == "read" and fixed.reason is None
    done = {c.call_id for c in rig.store.read_state(rig.id).calls if c.status == "done"}
    assert "X-S2-001-001" in done
