"""The fit-gap asks its batches at the same time (23 Nov 2026; spec 06 DSV-08 to DSV-10, DSV-20;
spec 02 AIS-12, AIS-13): the batches of the requirement text and of the classification are asked
by workers and applied one after another in the order of the batches, so the result and the
question ids do not depend on which batch finishes first. Here every requirement is a batch of
its own, and the first batch is the slow one, so with several workers the second finishes first."""

import threading
import time
from pathlib import Path
from typing import Any

import pytest

import design.runs as runs_module
from ai.gateway import GatewayRequest
from design import fitgap_run
from tests.backend.design_runs_support import (
    PROMPT_CLASSIFY,
    PROMPT_DRAFT,
    RunRig,
    classify_item,
    classify_reply,
    draft_item,
    draft_reply,
)
from tests.backend.discover_support import ScriptedGateway


def draft_by_rule(request: GatewayRequest) -> str:
    if '"SD-01"' in request.user_text:
        time.sleep(0.3)
        return draft_reply(
            [
                draft_item(
                    "req-1",
                    "The process requires that a requester keeps rule one.",
                    ["SD-01"],
                    ["SD-01.ev-1"],
                )
            ]
        )
    return draft_reply(
        [
            draft_item(
                "req-1",
                "The process requires that the issuer keeps the legal rule.",
                ["LG-01"],
                ["LG-01.ev-1"],
            )
        ]
    )


def run_with(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    workers: int,
    name: str,
    draft: Any = None,
) -> Any:
    monkeypatch.setattr(fitgap_run, "DRAFT_BATCH", 1)
    monkeypatch.setattr(fitgap_run, "CLASSIFY_BATCH", 1)
    original = fitgap_run.build_env
    monkeypatch.setattr(
        runs_module, "build_env", lambda *a, **k: original(*a, **{**k, "concurrency": workers})
    )
    gateway = ScriptedGateway(strict=False)
    rig = RunRig(tmp_path / name, gateway)

    def classify(request: GatewayRequest) -> str:
        if "REQ-001" in request.user_text:
            time.sleep(0.3)
            return classify_reply(
                [
                    classify_item(
                        "REQ-001",
                        "Configurable",
                        units=[rig.unit_a],
                        words=["configurable through the settings"],
                    )
                ]
            )
        return classify_reply(
            [
                classify_item(
                    "REQ-002",
                    "Unsupported",
                    gap="Feature",
                    units=[rig.unit_b],
                    words=["does not support closing"],
                )
            ]
        )

    gateway.script(PROMPT_DRAFT, draft or draft_by_rule)
    gateway.script(PROMPT_CLASSIFY, classify)
    return rig, gateway, rig.run()


def lines_of(state: dict[str, Any]) -> list[tuple[Any, ...]]:
    return [
        (
            line["req_id"],
            line["fg_id"],
            line["needed"],
            line["disposition"],
            line["gap_type"],
            line["question"],
        )
        for line in state["lines"]
    ]


@pytest.mark.parametrize("workers", [2, 4])
def test_P1_the_same_lines_and_questions_at_one_and_several_workers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, workers: int
) -> None:
    _, serial_gateway, serial = run_with(tmp_path, monkeypatch, 1, "one")
    rig, gateway, state = run_with(tmp_path, monkeypatch, workers, "many")
    assert serial["run"]["status"] == "completed", serial["run"]["error"]
    assert state["run"]["status"] == "completed", state["run"]["error"]
    assert lines_of(state) == lines_of(serial)
    assert [line["disposition"] for line in state["lines"]] == ["Configurable", "Unsupported"]
    assert len(gateway.calls(PROMPT_DRAFT)) == len(serial_gateway.calls(PROMPT_DRAFT)) == 2
    assert len(gateway.calls(PROMPT_CLASSIFY)) == 2
    assert rig.rig.state()["run"]["status"] == "completed"


def test_P1_the_batches_really_are_asked_at_the_same_time(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    running = {"now": 0, "peak": 0}
    lock = threading.Lock()
    original = draft_by_rule

    def counted(request: GatewayRequest) -> str:
        with lock:
            running["now"] += 1
            running["peak"] = max(running["peak"], running["now"])
        try:
            time.sleep(0.3)
            return original(request)
        finally:
            with lock:
                running["now"] -= 1

    _, _, state = run_with(tmp_path, monkeypatch, 4, "overlap", counted)
    assert state["run"]["status"] == "completed", state["run"]["error"]
    assert running["peak"] == 2
