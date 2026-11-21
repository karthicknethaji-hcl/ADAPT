"""Stories: S-F6 and FND-11 (M5 review, finding 3): every writer of Discover data shares one lock
per initiative, so an acknowledgement, a start, an approval, a Refine apply and the run's own writes
cannot lose or overtake each other. Each race is FORCED: one thread is held inside its critical
section while the other starts, and the order of the writes is asserted. Everything is synthetic;
no test here reaches the network."""

import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any, cast

import pytest

from ai.runs import RunRecord
from ai.runs.models import RunFailed
from discover import approve
from discover.edit_errors import EditConflict
from discover.service import RunInProgress
from discover.stores import DiscoverStore, DiscoverVersionRecord, VersionCounts
from frame.models import CapabilityMap, VersionRecord
from frame.store import MapStore
from tests.backend.discover_refine_support import RefineRig, prop, reply
from tests.backend.discover_support import S1_PDF, DiscoverRig
from tests.backend.test_discover_service import Rig, make_unreadable, seed_analysis


def confirm_baseline(repository: Any, initiative_id: str) -> None:
    maps = MapStore(repository)
    maps.write_map(
        initiative_id, CapabilityMap(version="0.1", state="confirmed", mode="generated", nodes=[])
    )
    maps.append_version(
        initiative_id,
        VersionRecord(
            version="0.1",
            date="2026-11-22",
            counts={},
            sources_used=[],
            mode="generated",
            rules_applied=[],
            checks_run=[],
            changes_since_generation=0,
            confirmed_by="local",
            confirmed_at="2026-11-22T12:00:00.000Z",
            input_change_impact=[],
            nodes=[],
        ),
    )


def in_thread(target: Callable[[], object], errors: list[BaseException]) -> threading.Thread:
    def run() -> None:
        try:
            target()
        except BaseException as error:  # noqa: BLE001 - handed to the test thread
            errors.append(error)

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    return thread


def join(*threads: threading.Thread) -> None:
    for thread in threads:
        thread.join(10)
        assert not thread.is_alive(), "a thread did not end: deadlock"


def frozen_record() -> DiscoverVersionRecord:
    zero = VersionCounts(sources=0, pages=0, units=0, steps=0, flows=0, stages=0, lanes=0)
    return DiscoverVersionRecord(
        version="0.1",
        date="2026-11-22",
        confirmed_by="local",
        confirmed_at="2026-11-22T12:00:00.000Z",
        mode="live",
        map_version="0.1",
        sources_used=[],
        counts=zero,
        frozen=[],
        not_built=[],
        checks_run=[],
    )


# --- a run's write and a person's write ----------------------------------------------------------


def test_S_F6_two_stores_of_one_initiative_do_not_lose_each_others_state_write(
    tmp_path: Path,
) -> None:
    rig = Rig(tmp_path)
    run_side = DiscoverStore(rig.repository)  # the run thread's own store instance
    person_side = DiscoverStore(rig.repository)  # the service's store instance
    inside = threading.Event()

    def slow(state: Any) -> Any:
        inside.set()
        time.sleep(0.4)  # the read was done; the write comes after this
        return state.model_copy(update={"map_version": "0.7"})

    errors: list[BaseException] = []
    first = in_thread(lambda: run_side.update_state(rig.id, slow), errors)
    assert inside.wait(5)
    second = in_thread(lambda: person_side.record_run(rig.id, "run-0009"), errors)
    join(first, second)
    assert not errors
    stored = rig.store.read_state(rig.id)
    assert stored.map_version == "0.7" and stored.run_ids == ["run-0009"]


def test_FND11_the_run_cannot_write_into_a_frozen_baseline(tmp_path: Path) -> None:
    rig = DiscoverRig(tmp_path)
    rig.add(S1_PDF)
    rig.confirm_baseline()
    env = rig.environment()
    with env.writing():  # not frozen: allowed
        pass
    rig.store.write_versions(
        rig.id, rig.store.read_versions(rig.id).model_copy(update={"versions": [frozen_record()]})
    )
    with pytest.raises(RunFailed) as refused, env.writing():
        pytest.fail("the write must not start on a frozen baseline")
    assert refused.value.kind == "baseline_frozen"
    assert "Version 0.1 is frozen" in refused.value.message and not refused.value.retryable


# --- acknowledge during a run ---------------------------------------------------------------------


def test_S_F6_unread_pages_cannot_be_acknowledged_while_an_analysis_is_running(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rig = Rig(tmp_path)
    make_unreadable(monkeypatch)
    rig.add()
    monkeypatch.setattr(rig.runs, "has_active_run", lambda _id: True)
    with pytest.raises(RunInProgress, match="analysis is running"):
        rig.service.acknowledge_unread(rig.id)
    assert rig.store.read_state(rig.id).unread_acknowledged is None


# --- start versus approve -------------------------------------------------------------------------


def slowed(target: Any, name: str, inside: threading.Event, *, delay: float) -> None:
    real = getattr(target, name)

    def slow(*args: Any, **kwargs: Any) -> Any:
        inside.set()
        time.sleep(delay)
        return real(*args, **kwargs)

    setattr(target, name, slow)


def ready_rig(tmp_path: Path) -> Rig:
    rig = Rig(tmp_path)
    rig.add()
    seed_analysis(rig)
    rig.confirm_baseline()
    rig.service.check_page(rig.id, "S1", 1, confirm=True)
    return rig


def test_FND11_an_approval_that_began_first_makes_the_start_refuse_as_frozen(
    tmp_path: Path,
) -> None:
    rig = ready_rig(tmp_path)
    inside = threading.Event()
    slowed(rig.service._store, "write_versions", inside, delay=0.4)
    errors: list[BaseException] = []
    approving = in_thread(lambda: rig.service.approve_baseline(rig.id), errors)
    assert inside.wait(5)
    start_errors: list[BaseException] = []
    starting = in_thread(lambda: rig.service.start_analysis(rig.id), start_errors)
    join(approving, starting)
    assert not errors
    (refused,) = start_errors
    assert isinstance(refused, EditConflict) and "is frozen" in str(refused)


def test_DIS37_a_start_that_began_first_makes_the_approval_refuse_as_running(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rig = ready_rig(tmp_path)
    inside = threading.Event()
    active = threading.Event()

    def starting(_initiative_id: str) -> RunRecord:
        inside.set()
        time.sleep(0.4)  # the run is not yet registered while this runs
        active.set()
        return cast(RunRecord, object())

    monkeypatch.setattr(rig.service._analysis, "start", starting)
    monkeypatch.setattr(rig.runs, "has_active_run", lambda _id: active.is_set())
    start_errors: list[BaseException] = []
    starter = in_thread(lambda: rig.service.start_analysis(rig.id), start_errors)
    assert inside.wait(5)
    approve_errors: list[BaseException] = []
    approver = in_thread(lambda: rig.service.approve_baseline(rig.id), approve_errors)
    join(starter, approver)
    assert not start_errors
    (refused,) = approve_errors
    assert isinstance(refused, approve.ApprovalRefused) and str(refused) == approve.RUN_ACTIVE
    assert rig.state().approval.versions == []


# --- refine apply versus approve ------------------------------------------------------------------


def refine_rig(tmp_path: Path) -> tuple[RefineRig, str]:
    rig = RefineRig(tmp_path)
    confirm_baseline(rig.repository, rig.id)
    proposal = prop("reassign_lane", step_id="ST-01", to_lane="Store keeper")
    rig.script(reply("One change.", [proposal]))
    rig.ask("Do it.")
    (card,) = rig.proposals()
    return rig, str(card.id)


def test_FND11_an_apply_that_began_first_finishes_before_the_approval_writes(
    tmp_path: Path,
) -> None:
    rig, pid = refine_rig(tmp_path)
    events: list[str] = []
    inside = threading.Event()
    real_write = rig.refine._write_with_chat
    real_versions = rig.discover._store.write_versions

    def slow_write(*args: Any, **kwargs: Any) -> None:
        events.append("apply-writing")
        inside.set()
        time.sleep(0.4)
        real_write(*args, **kwargs)
        events.append("apply-written")

    def versions(initiative_id: str, file: Any) -> None:
        events.append("approve-writes")
        real_versions(initiative_id, file)

    rig.refine._write_with_chat = slow_write  # type: ignore[method-assign]
    rig.discover._store.write_versions = versions  # type: ignore[method-assign,assignment]
    errors: list[BaseException] = []
    applying = in_thread(lambda: rig.refine.apply(rig.id, pid), errors)
    assert inside.wait(5)
    approving = in_thread(lambda: rig.discover.approve_baseline(rig.id), errors)
    join(applying, approving)
    assert not errors
    assert events == ["apply-writing", "apply-written", "approve-writes"]


def slow_approval(rig: RefineRig) -> threading.Event:
    inside = threading.Event()
    slowed(rig.discover._store, "write_versions", inside, delay=0.4)
    return inside


def test_FND11_an_approval_that_began_first_makes_the_apply_refuse_and_the_map_stay_as_it_was(
    tmp_path: Path,
) -> None:
    rig, pid = refine_rig(tmp_path)
    before = rig.snapshot()
    inside = slow_approval(rig)
    approve_errors: list[BaseException] = []
    approving = in_thread(lambda: rig.discover.approve_baseline(rig.id), approve_errors)
    assert inside.wait(5)
    apply_errors: list[BaseException] = []
    applying = in_thread(lambda: rig.refine.apply(rig.id, pid), apply_errors)
    join(approving, applying)
    assert not approve_errors
    (refused,) = apply_errors
    assert isinstance(refused, EditConflict) and "is frozen" in str(refused)
    assert rig.snapshot() == before


def test_FND11_an_undo_waits_for_the_approval_too(tmp_path: Path) -> None:
    rig, pid = refine_rig(tmp_path)
    rig.refine.apply(rig.id, pid)
    after_apply = rig.snapshot()
    inside = slow_approval(rig)
    errors: list[BaseException] = []
    approving = in_thread(lambda: rig.discover.approve_baseline(rig.id), errors)
    assert inside.wait(5)
    undo_errors: list[BaseException] = []
    undoing = in_thread(lambda: rig.refine.undo(rig.id, pid), undo_errors)
    join(approving, undoing)
    assert not errors
    (refused,) = undo_errors
    assert isinstance(refused, EditConflict) and "is frozen" in str(refused)
    assert rig.snapshot() == after_apply
