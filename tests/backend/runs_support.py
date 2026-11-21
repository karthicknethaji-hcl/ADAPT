"""Shared support for the run tests: a scripted fake gateway, a demo pipeline and a service
builder. Everything is synthetic. No test here can reach the network: the gateway is a fake."""

import json
import threading
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, Literal

from ai.gateway import GatewayError, GatewayRequest, GatewayResult
from ai.prompt_loader import PromptLibrary, json_input
from ai.runs import PipelineDef, RunContext, RunRecord, RunService, StageDef
from ai.verifiers import quote_ok
from repository.json_store import JsonFileRepository
from repository.models import InitiativeRecord
from tests.backend.helpers import sequential_ids, ticking_clock
from tests.backend.test_prompt_loader import make_library

PAGE = (
    "Equipment loans. The borrower must sign the loan form before collecting any equipment. "
    "The storekeeper checks the serial number and records it in the register."
)
GOOD_QUOTE = "The borrower must sign the loan form"
OTHER_GOOD_QUOTE = "The storekeeper checks the serial number"
INVENTED_QUOTE = "The borrower must pay a deposit of fifty dollars"


def reply_text(items: Sequence[str], flags: Sequence[dict[str, str]] = ()) -> str:
    return json.dumps({"items": list(items), "flags": list(flags)})


def result(
    text: str, *, attempts: int = 1, log_status: Literal["written", "failed"] = "written"
) -> GatewayResult:
    return GatewayResult(
        text=text,
        stop_reason="end_turn",
        model_served="model-test",
        input_tokens=10,
        output_tokens=5,
        request_id="req_test",
        latency_ms=3,
        attempts=attempts,
        log_status=log_status,
    )


Outcome = GatewayResult | GatewayError | Callable[[GatewayRequest], GatewayResult]


class FakeGateway:
    """Answers each call with the next scripted outcome. `hold` makes calls wait until released,
    so a test can look at a run, or cancel it, while the call is on its way."""

    def __init__(self, *outcomes: Outcome, hold: bool = False) -> None:
        self._outcomes = list(outcomes)
        self.requests: list[GatewayRequest] = []
        self.run_ids: list[str | None] = []
        self.arrived = threading.Event()
        self.release = threading.Event()
        if not hold:
            self.release.set()

    def complete(
        self,
        request: GatewayRequest,
        *,
        run_id: str | None = None,
        should_stop: Callable[[], bool] | None = None,
    ) -> GatewayResult:
        self.requests.append(request)
        self.run_ids.append(run_id)
        self.arrived.set()
        assert self.release.wait(10), "the test never released the call"
        outcome = self._outcomes.pop(0) if len(self._outcomes) > 1 else self._outcomes[0]
        if isinstance(outcome, GatewayError):
            raise outcome
        if isinstance(outcome, GatewayResult):
            return outcome
        return outcome(request)


class NeverCalled:
    """A gateway that fails the test if a reference run touches it."""

    def complete(
        self,
        request: GatewayRequest,
        *,
        run_id: str | None = None,
        should_stop: Callable[[], bool] | None = None,
    ) -> GatewayResult:
        raise AssertionError("a reference run must not call the gateway")


def demo_pipeline(
    page: str = PAGE, *, pipeline_id: str = "P-DEMO", calls: int = 1, note: str = "n"
) -> PipelineDef:
    """Three real-looking stages: read the request, ask the model, check the reply. With calls > 1
    the middle stage asks again, so a test can stop a run after some units were kept."""

    def reading(ctx: RunContext) -> None:
        ctx.render("p03.demo", {"units_json": json_input([{"page": 1}]), "note": note})

    def asking(ctx: RunContext) -> None:
        kept: list[str] = []
        for round_number in range(1, calls + 1):
            rendered = ctx.render(
                "p03.demo",
                {"units_json": json_input([{"round": round_number}]), "note": note},
            )
            reply = ctx.call(rendered, max_tokens=500, unit=f"round-{round_number}")
            value = ctx.require(reply)
            assert isinstance(value, dict)
            raw = value["items"]
            assert isinstance(raw, list)
            items = [str(item) for item in raw]
            ids = [f"u-{round_number}-{n}" for n in range(1, len(items) + 1)]
            findings = [
                finding
                for unit_id, item in zip(ids, items, strict=True)
                for finding in quote_ok(item, page, unit_ref=unit_id)
            ]
            verified = ctx.account(rendered, ids, findings, ran=["quote_ok"])
            kept.extend(f"{u}: {i}" for u, i in zip(ids, items, strict=True) if u in verified)
            ctx.keep_result({"verified": list(kept)}, units=len(kept))

    def checking(ctx: RunContext) -> None:
        ctx.checkpoint()

    return PipelineDef(
        pipeline_id,
        (
            StageDef("Reading the request", reading),
            StageDef("Asking the model", asking),
            StageDef("Checking the reply", checking),
        ),
    )


class Rig:
    """A repository, an initiative and a run service wired to a fake gateway."""

    def __init__(
        self,
        tmp_path: Path,
        gateway: Any,
        *,
        live_ai_enabled: bool = True,
        live_ai_on_reference_data: bool = True,
        reference: bool = False,
        prompt_meta: dict[str, Any] | None = None,
        schema: dict[str, Any] | None = None,
    ) -> None:
        self.data_dir = tmp_path / "data"
        self.repository = JsonFileRepository(
            self.data_dir, clock=ticking_clock(), new_id=sequential_ids()
        )
        self.initiative: InitiativeRecord = self.repository.create_initiative("Synthetic")
        if reference:
            self.initiative = self.repository.update_initiative(
                self.initiative.id, lambda record: record.model_copy(update={"reference": True})
            )
        self.library: PromptLibrary = make_library(
            tmp_path / "prompts", meta=prompt_meta, schema=schema
        )
        self.gateway = gateway
        self.service = RunService(
            self.repository,
            self.library,
            gateway,
            live_ai_enabled=live_ai_enabled,
            live_ai_on_reference_data=live_ai_on_reference_data,
            clock=ticking_clock(),
        )

    @property
    def id(self) -> str:
        return self.initiative.id

    def finish(self, run_id: str) -> RunRecord:
        assert self.service.wait(self.id, run_id), "the run did not end"
        return self.service.get(self.id, run_id)

    def files(self, run_id: str) -> dict[str, Any]:
        folder = self.data_dir / "initiatives" / self.id / "runs" / run_id
        return {
            path.stem: json.loads(path.read_text("utf-8")) for path in sorted(folder.glob("*.json"))
        }


def wait_until(condition: Callable[[], bool], seconds: float = 10.0) -> None:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if condition():
            return
        time.sleep(0.01)
    raise AssertionError("the condition was not met in time")
