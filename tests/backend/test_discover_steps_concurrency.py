"""The steps are asked for each kind of work at the same time (23 Nov 2026; spec 05 DIS-10, DIS-40,
DIS-41; spec 02 AIS-12, AIS-13). The step ids run on from kind to kind (ST-01 ... ST-05), so the
asking is done by workers and the numbering, the checks and the units are made afterwards in the
order of the kinds. Replies here are chosen from the kind named in the request, and the first kind
is the slow one, so with several workers the second kind finishes first."""

import threading
import time
from pathlib import Path
from typing import Any

import pytest

from ai.gateway import GatewayRequest
from tests.backend.discover_support import DiscoverRig
from tests.backend.test_discover_steps_per_kind import (
    KINDS,
    U_ARROW,
    U_CHECK,
    U_REQUEST,
    U_RETURN,
    U_SHARED,
    base_gateway,
    order,
    rig_for,
    stages_reply,
    step3,
    steps3,
)

PROMPT = "p03.extract_steps"

LOAN = steps3(
    [
        step3("t-1", "Request an item", [U_REQUEST], "Borrower"),
        step3("t-2", "Check stock level", [U_CHECK], "Issuer", follows=[order("t-1", U_ARROW)]),
        step3(
            "t-3",
            "asks the store keeper for a tool",
            [U_SHARED],
            "Borrower",
            confidence="High",
            follows=[order("t-2", U_SHARED, basis="Inferred")],
        ),
    ]
)
GIVING_BACK = steps3(
    [
        step3("t-1", "Return the tool", [U_RETURN], "Borrower"),
        step3(
            "t-2",
            "asks the store keeper for a tool",
            [U_SHARED],
            "Borrower",
            confidence="High",
            follows=[order("t-1", U_SHARED, basis="Inferred")],
        ),
    ]
)


def by_kind(request: GatewayRequest) -> str:
    """The reply for the kind of work the request names. The first kind is the slow one."""
    if '"name":"Equipment loan"' in request.user_text:
        time.sleep(0.4)
        return LOAN
    return GIVING_BACK


def run_with(tmp_path: Path, reply: Any, workers: int, name: str) -> tuple[Any, Any]:
    gateway = base_gateway(stages_reply(KINDS))
    gateway = gateway.script(PROMPT, reply)
    gateway.strict = False
    rig: DiscoverRig = rig_for(tmp_path / name, gateway)
    rig.concurrency = workers
    return rig.go(2)


def snapshot(work: Any) -> dict[str, Any]:
    return {
        "steps": [
            (
                s.id,
                s.label,
                (s.model_extra or {}).get("variant"),
                (s.model_extra or {}).get("lane_id"),
                s.verification,
            )
            for s in work.steps
        ],
        "flows": sorted((f.id, f.basis, (f.model_extra or {}).get("variant")) for f in work.flows),
        "section": work.sections["steps"],
    }


@pytest.mark.parametrize("workers", [2, 4])
def test_P1_the_same_step_ids_steps_and_flows_at_one_and_several_workers(
    tmp_path: Path, workers: int
) -> None:
    serial_run, serial_work = run_with(tmp_path, by_kind, 1, "one")
    run, work = run_with(tmp_path, by_kind, workers, "many")
    assert serial_run.status == "completed" and run.status == "completed", run.error
    assert snapshot(work) == snapshot(serial_work)
    assert [s.id for s in work.steps] == ["ST-01", "ST-02", "ST-03", "ST-04", "ST-05"]
    kinds = [(s.model_extra or {})["variant"] for s in work.steps]
    assert kinds == ["Equipment loan"] * 3 + ["Tool return"] * 2  # the order of the kinds
    assert (run.counts.proposed, run.counts.verified) == (
        serial_run.counts.proposed,
        serial_run.counts.verified,
    )


def test_P1_the_kinds_of_work_really_are_asked_at_the_same_time(tmp_path: Path) -> None:
    running = {"now": 0, "peak": 0}
    lock = threading.Lock()

    def counted(request: GatewayRequest) -> str:
        with lock:
            running["now"] += 1
            running["peak"] = max(running["peak"], running["now"])
        try:
            time.sleep(0.3)  # both calls stay on their way long enough to be seen together
            return by_kind(request)
        finally:
            with lock:
                running["now"] -= 1

    run, _ = run_with(tmp_path, counted, 4, "overlap")
    assert run.status == "completed", run.error
    assert running["peak"] == 2  # two kinds, both on their way together


@pytest.mark.parametrize("workers", [1, 4])
def test_P1_a_kind_whose_reply_keeps_failing_its_checks_fails_the_run_with_retry(
    tmp_path: Path, workers: int
) -> None:
    def second_kind_is_not_json(request: GatewayRequest) -> str:
        if '"name":"Tool return"' in request.user_text:
            return "this is not json"
        return by_kind(request)

    run, _ = run_with(tmp_path, second_kind_is_not_json, workers, "bad")
    assert run.status == "failed" and run.error is not None
    assert run.error.retryable is True and run.error.kind == "reply_rejected"
