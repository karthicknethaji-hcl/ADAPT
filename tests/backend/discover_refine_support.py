"""Shared support for the tests of Refine with AI on the Process Map (M5b): an analysed synthetic
initiative with real sentences (so a quote can be checked), a run service on a scripted gateway, the
Discover service and the refine service over one repository, and builders of the model's replies.
Everything is synthetic; no test here reaches the network."""

import json
import time
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from ai.prompt_loader import PromptLibrary
from ai.runs import RunRecord, RunService
from discover.refine_capabilities import CAPABILITIES
from discover.refine_schemas import RefineBody, RefineScopeBody
from discover.refine_service import DiscoverRefineService, EditGate
from discover.service import DiscoverService
from discover.stores import (
    DiscoverStore,
    LaneRecord,
    LanesFile,
    StageRecord,
    StagesFile,
)
from repository.json_store import JsonFileRepository
from repository.models import Unit
from tests.backend.discover_support import Reply, ScriptedGateway
from tests.backend.frame_support import PROMPT_DIR
from tests.backend.helpers import make_unit, sequential_ids, ticking_clock
from tests.backend.test_discover_guard import FIXTURES
from tests.backend.test_discover_pages import make_pdf

S1_PDF = "synthetic_s1_equipment_loan_procedure.pdf"
ALLOW_LIST = FIXTURES / "synthetic_sources.json"
PROMPT = "p12.refine_process"

Q1 = "The borrower submits an equipment loan request to the store keeper."
Q2 = "The department head approves the request."
Q3 = "The store keeper issues the item and records its condition."
Q4 = "The borrower returns the item to the store keeper within 7 days."

#: id, label (exact words of its unit), lane, stage, unit
STEPS = (
    ("ST-01", "The borrower submits an equipment loan request", "LN-01", "STG-01", "EU-S1-001-01"),
    ("ST-02", "The department head approves the request", "LN-03", "STG-02", "EU-S1-001-02"),
    ("ST-03", "The store keeper issues the item", "LN-02", "STG-02", "EU-S1-001-03"),
    (
        "ST-04",
        "The borrower returns the item to the store keeper",
        "LN-01",
        "STG-03",
        "EU-S1-001-04",
    ),
)
LANES = {"LN-01": "Borrower", "LN-02": "Store keeper", "LN-03": "Department head"}
STAGES = {"STG-01": "Request", "STG-02": "Approval", "STG-03": "Return"}


def prop(op: str, **fields: Any) -> dict[str, Any]:
    """One proposal as the prompt's schema gives it: every field present, null unless given."""
    base: dict[str, Any] = {
        "op": op,
        "step_id": None,
        "to_lane": None,
        "to_stage": None,
        "from_step_id": None,
        "to_step_id": None,
        "evidence_unit_id": None,
        "new_step": None,
        "comment": None,
        "reason": "A short reason.",
    }
    base.update(fields)
    return base


def reply(
    message: str = "Here is one change.",
    proposals: Sequence[dict[str, Any]] = (),
    *,
    question: str | None = None,
) -> str:
    return json.dumps(
        {
            "message": message,
            "needs_clarification": question,
            "proposals": list(proposals),
            "flags": [],
        }
    )


def ask_body(
    message: str = "Please fix the roles.", ids: Sequence[str] | str = "all"
) -> RefineBody:
    return RefineBody(
        message=message,
        scope=RefineScopeBody(kind="steps", ids=ids if isinstance(ids, str) else list(ids)),
    )


def _unit(unit_id: str, kind: str, **fields: Any) -> Unit:
    return make_unit(id=unit_id, kind=kind, source_id="S1", location="p. 1", **fields)


class RefineRig:
    """One initiative with source S1 (a synthetic file, so live AI is allowed) and a seeded
    analysis: 3 stages, 3 lanes, 4 steps and a rejected fifth, 3 stated flows, 4 evidence units."""

    def __init__(
        self,
        tmp_path: Path,
        *,
        switch_on: bool = False,
        reference_allowed: bool = True,
        capabilities: dict[int, frozenset[str]] | None = None,
        gate: EditGate | None = None,
        seed: bool = True,
    ) -> None:
        self.tmp_path = tmp_path
        self.repository = JsonFileRepository(
            tmp_path / "data", clock=ticking_clock(), new_id=sequential_ids()
        )
        self.gateway = ScriptedGateway(strict=False)
        self.library = PromptLibrary(PROMPT_DIR)
        self.runs = RunService(
            self.repository,
            self.library,
            self.gateway,
            live_ai_enabled=True,
            live_ai_on_reference_data=reference_allowed,
            clock=ticking_clock(),
        )
        self.discover = DiscoverService(
            self.repository,
            self.runs,
            switch_on=switch_on,
            allow_list_path=ALLOW_LIST,
            clock=ticking_clock(),
        )
        self.refine = DiscoverRefineService(
            self.repository,
            self.runs,
            gate if gate is not None else self.discover,
            library=self.library,
            switch_on=switch_on,
            allow_list_path=ALLOW_LIST,
            capabilities=capabilities,
            clock=ticking_clock(),
        )
        self.id = self.repository.create_initiative("Synthetic loans").id
        self.store = DiscoverStore(self.repository, clock=ticking_clock())
        if seed:
            self.add_source()
            self.seed()

    def add_source(self, name: str = S1_PDF, data: bytes | None = None) -> str:
        content = (FIXTURES / name).read_bytes() if data is None else data
        return self.discover.add_source(self.id, name, content).id

    def add_non_synthetic_source(self) -> None:
        """A source the guard does not know. It goes in through the ingest, not the service: the
        service refuses a new document once the map is built (M5 review finding 10c), and what
        these tests need is the state of a map built with such a source."""
        self.discover._ingest.add_source(self.id, "own.pdf", make_pdf("A page of a made up file."))

    def seed(self) -> None:
        made = "prompt:p03.extract_steps@v1"
        self.store.write_stages(
            self.id,
            StagesFile(
                stages=[
                    StageRecord(
                        id=stage_id,
                        temp_id=f"s-{n}",
                        name=name,
                        name_origin="source wording",
                        basis="Stated",
                        confidence="High",
                        why="w",
                        unit_ids=["EU-S1-001-01"],
                        verification="verified",
                        created_by=made,
                        run_id="run-0001",
                    )
                    for n, (stage_id, name) in enumerate(STAGES.items(), start=1)
                ]
            ),
        )
        self.store.write_lanes(
            self.id,
            LanesFile(
                lanes=[
                    LaneRecord(
                        id=lane_id,
                        temp_id=f"l-{n}",
                        name=name,
                        unit_ids=["EU-S1-001-01"],
                        verification="verified",
                        created_by=made,
                        run_id="run-0001",
                    )
                    for n, (lane_id, name) in enumerate(LANES.items(), start=1)
                ]
            ),
        )
        quotes = {
            "EU-S1-001-01": Q1,
            "EU-S1-001-02": Q2,
            "EU-S1-001-03": Q3,
            "EU-S1-001-04": Q4,
        }
        self.repository.replace_units(
            self.id,
            "evidence_unit",
            [
                _unit(
                    unit_id,
                    "evidence_unit",
                    label=quote,
                    excerpt=quote,
                    mode="text",
                    variant=None,
                    placement=None,
                )
                for unit_id, quote in quotes.items()
            ],
        )

        def step(row: tuple[str, str, str, str, str], **more: Any) -> Unit:
            step_id, label, lane, stage, unit = row
            return _unit(
                step_id,
                "process_step",
                label=label,
                excerpt=quotes[unit],
                lane=LANES[lane],
                lane_id=lane,
                stage=STAGES[stage],
                stage_id=stage,
                variant=None,
                unit_ids=[unit],
                is_control=False,
                position="placed",
                **more,
            )

        rejected = step(
            ("ST-05", "The store keeper tidies the shelf", "LN-02", "STG-03", "EU-S1-001-03"),
            review="rejected",
        )
        self.repository.replace_units(
            self.id, "process_step", [*(step(row) for row in STEPS), rejected]
        )

        def flow(a: str, b: str) -> Unit:
            return _unit(
                f"FL-{a}-{b}",
                "process_flow",
                label=f"{a} → {b}",
                from_id=a,
                to_id=b,
                flow_kind="stated",
                variant=None,
                order_unit_id="EU-S1-001-01",
            )

        self.repository.replace_units(
            self.id,
            "process_flow",
            [flow("ST-01", "ST-02"), flow("ST-02", "ST-03"), flow("ST-03", "ST-04")],
        )
        for stage in ("assembled", "linked", "items"):
            self.store.mark_complete(self.id, stage, map_version="0.1")

    # --- driving -----------------------------------------------------------------------------

    def script(self, *replies: Reply) -> None:
        self.gateway.script(PROMPT, *replies)

    def ask(
        self, message: str = "Please fix the roles.", ids: Sequence[str] | str = "all"
    ) -> RunRecord:
        """Ask and wait for the run to end."""
        started = self.refine.start(self.id, ask_body(message, ids))
        assert self.runs.wait(self.id, started.run_id, timeout=20)
        return self.runs.get(self.id, started.run_id)

    def proposals(self) -> list[Any]:
        state = self.refine.state(self.id)
        return [p for m in state.messages for p in m.proposals]

    def step(self, step_id: str) -> Unit:
        return self.repository.get_unit(self.id, "process_step", step_id)

    def flows(self) -> list[Unit]:
        return self.repository.list_units(self.id, "process_flow")

    def active_pairs(self) -> set[tuple[str, str]]:
        findings = self.discover.state(self.id).findings
        assert findings is not None
        return {(f.from_id, f.to_id) for f in findings.flows if not f.removed}

    def snapshot(self) -> dict[str, Any]:
        """Every stored unit of the three kinds, as JSON, to compare before and after."""
        return {
            kind: [u.to_json() for u in self.repository.list_units(self.id, kind)]
            for kind in ("process_step", "process_flow", "evidence_unit")
        }

    def request_text(self, index: int = 0) -> str:
        return str(self.gateway.calls(PROMPT)[index].user_text)

    def restart(self) -> RefineRig:
        """A second set of services over the same data folder, as after the app is started again."""
        again = RefineRig.__new__(RefineRig)
        again.tmp_path = self.tmp_path
        again.repository = JsonFileRepository(self.tmp_path / "data")
        again.gateway = ScriptedGateway(strict=False)
        again.library = PromptLibrary(PROMPT_DIR)
        again.runs = RunService(
            again.repository,
            again.library,
            again.gateway,
            live_ai_enabled=True,
            live_ai_on_reference_data=True,
        )
        again.discover = DiscoverService(
            again.repository, again.runs, switch_on=False, allow_list_path=ALLOW_LIST
        )
        again.refine = DiscoverRefineService(
            again.repository,
            again.runs,
            again.discover,
            library=again.library,
            switch_on=False,
            allow_list_path=ALLOW_LIST,
        )
        again.id = self.id
        again.store = DiscoverStore(again.repository)
        return again


def put_run(rig: RefineRig, status: str, pipeline: str = "P-03") -> None:
    """A run record of another pipeline in the initiative, in the given state (an analysis that is
    running, say)."""
    from ai.runs.models import Counts

    run_id = rig.repository.create_run(rig.id)
    record = RunRecord(
        run_id=run_id,
        initiative=rig.id,
        pipeline=pipeline,
        mode="live",
        prompts=[],
        models=[],
        status=status,
        stages=[],
        counts=Counts(),
        rejections=[],
        reviews=[],
        parse_failures=[],
        flags=[],
        warnings=[],
        error=None,
        attempts=0,
        started_at="2026-11-21T12:00:00.000Z",
        ended_at=None,
        cancel_requested_at=None,
        request_ref="request",
        response_ref="response",
        result_ref=None,
    )
    rig.repository.write_run_file(rig.id, run_id, "run", record.model_dump(mode="json"))


def wait_for(condition: Any, timeout: float = 10.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.01)
    return False


def history_notes(unit: Unit) -> list[str | None]:
    return [entry.note for entry in unit.history]


def extra(unit: Unit) -> Mapping[str, Any]:
    return unit.model_extra or {}


__all__ = ["CAPABILITIES"]
