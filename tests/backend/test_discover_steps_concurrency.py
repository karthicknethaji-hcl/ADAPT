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


# --- the whole analysis: stages 4 and 5 ask early when several calls are allowed -------------


def _whole_analysis(tmp_path: Path, workers: int, name: str) -> tuple[Any, Any]:
    from tests.backend.discover_support import S1_PDF, S2_PDF, S3_PDF, steps_reply
    from tests.backend.discover_support import ScriptedGateway as Gateway
    from tests.backend.test_discover_concurrency import pages_in
    from tests.backend.test_discover_pipeline_full import good_items, good_link
    from tests.backend.test_discover_pipeline_steps import S1_UNITS, STAGES, good_steps
    from tests.backend.test_discover_pipeline_units import S2_REPLY, S3_REPLY

    def units(request: GatewayRequest) -> str:
        return {"S1": S1_UNITS, "S2": S2_REPLY, "S3": S3_REPLY}[pages_in(request)[0]]

    def stages(_request: GatewayRequest) -> str:
        time.sleep(0.3)  # the stages call is slow, so the early calls have time to start
        return STAGES

    gateway = Gateway(strict=False)
    gateway.script("p03.extract_evidence_units", units)
    gateway.script("p03.propose_stages_and_lanes", stages)
    gateway.script("p03.extract_steps", steps_reply(good_steps()))
    gateway.script("p06.map_units_to_capabilities", good_link())
    gateway.script("p07.derive_open_items", good_items())
    rig = DiscoverRig(tmp_path / name, gateway)
    rig.confirm_baseline()
    rig.add(S1_PDF)
    rig.add(S2_PDF)
    rig.add(S3_PDF, role="Target")
    rig.analysis._concurrency = workers  # as DISCOVER_CONCURRENCY sets it in the product
    return rig, rig.analyse()


def _stored(rig: DiscoverRig) -> dict[str, Any]:
    return {
        "units": [
            (u.id, (u.model_extra or {}).get("placement"), u.verification) for u in rig.units()
        ],
        "steps": [(s.id, s.label) for s in rig.units("process_step")],
        "items": sorted(i.id for i in rig.store.read_open_items(rig.id).items),
        "completed": sorted(rig.store.read_state(rig.id).completed),
    }


def test_P1_the_link_and_open_items_calls_start_early_and_the_stored_result_is_the_same(
    tmp_path: Path,
) -> None:
    serial_rig, serial = _whole_analysis(tmp_path, 1, "one")
    rig, run = _whole_analysis(tmp_path, 4, "many")
    assert serial.status == "completed" and run.status == "completed", run.error
    assert [s.status for s in run.stages] == ["done"] * 5
    assert _stored(rig) == _stored(serial_rig)
    assert (run.counts.proposed, run.counts.verified) == (
        serial.counts.proposed,
        serial.counts.verified,
    )
    one = [r.prompt_id for r in serial_rig.gateway.requests]
    many = [r.prompt_id for r in rig.gateway.requests]
    assert one.index("p03.extract_steps") < one.index("p06.map_units_to_capabilities")
    assert many.index("p06.map_units_to_capabilities") < many.index("p03.extract_steps")
    assert many.index("p07.derive_open_items") < many.index("p03.extract_steps")
