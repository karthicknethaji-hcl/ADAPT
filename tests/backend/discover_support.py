"""Shared support for the Discover pipeline tests: a repository, the REAL prompt library, a run
service on a scripted fake gateway, the ingest of synthetic PDFs and a confirmed Frame baseline.
Everything is synthetic. No test here can reach the network: the gateway is a script that answers
each prompt from the replies the test recorded."""

import hashlib
import json
import threading
from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

from ai.gateway import GatewayRequest, GatewayResult
from ai.prompt_loader import PromptLibrary
from ai.runs import PipelineDef, RunRecord, RunService, StageDef
from discover.analysis import DiscoverAnalysis
from discover.ingest import DiscoverIngest
from discover.pipeline import (
    STAGE_NAMES,
    build_environment,
    check_can_start,
    extracting_stage,
    reading_stage,
)
from discover.stage_units import extract_units
from discover.stores import DiscoverStore
from discover.work import Environment, Work
from frame.models import CapabilityMap, CapabilityNode, NodeSource, VersionRecord
from frame.store import MapStore
from repository.json_store import JsonFileRepository
from tests.backend.frame_support import synthetic_nodes
from tests.backend.helpers import sequential_ids, ticking_clock
from tests.backend.legacy_prompts import LEGACY_PROMPT_DIR
from tests.backend.runs_support import result
from tests.backend.test_discover_guard import FIXTURES
from tests.backend.test_discover_pages import fixture_bytes

PROMPT_DIR = LEGACY_PROMPT_DIR  # the real folder, extraction prompts as before 23 Nov 2026
S1_PDF = "synthetic_s1_equipment_loan_procedure.pdf"
S2_PDF = "synthetic_s2_equipment_loan_quick_guide.pdf"
S3_PDF = "synthetic_s3_loan_tool_manual.pdf"
MIXED_PDF = "synthetic_mixed_pages.pdf"
INJECTION_PDF = "synthetic_injection_page.pdf"
LOAN_FLOW_PNG = PROMPT_DIR / "_shared" / "tests" / "loan_flow_page.png"

# Words of the synthetic fixtures, copied as the quote check wants them.
Q_REQUEST = "The borrower submits an equipment loan request to the store keeper."
Q_APPROVE = "The department head approves the request."
Q_ISSUE = "The store keeper checks the item, records its condition on form LF-1"
Q_RETURN = "The borrower returns the item to the store keeper within 7 days of the end date."
Q_QUICK_RETURN = "Return the item within 5 days of the end date."
Q_MANAGER = (
    "The system requires every loan to have a manager approval before an item can be issued."
)


# --- the scripted gateway ------------------------------------------------------------------------

Reply = str | Callable[[GatewayRequest], str]


class ScriptedGateway:
    """Answers each call from a queue of replies for its prompt. A reply is text or a function of
    the request. The last reply of a queue repeats, unless `strict` says an extra call is a bug."""

    def __init__(self, *, strict: bool = True) -> None:
        self._queues: dict[str, list[Reply]] = {}
        self.requests: list[GatewayRequest] = []
        self.strict = strict
        self.after_call: Callable[[GatewayRequest], None] | None = None
        self._lock = threading.Lock()

    def script(self, prompt_id: str, *replies: Reply) -> ScriptedGateway:
        self._queues.setdefault(prompt_id, []).extend(replies)
        return self

    def calls(self, prompt_id: str) -> list[GatewayRequest]:
        return [r for r in self.requests if r.prompt_id == prompt_id]

    def complete(
        self,
        request: GatewayRequest,
        *,
        run_id: str | None = None,
        should_stop: Callable[[], bool] | None = None,
    ) -> GatewayResult:
        with self._lock:
            self.requests.append(request)
            queue = self._queues.get(request.prompt_id, [])
            if not queue:
                raise AssertionError(f"no reply was scripted for {request.prompt_id}")
            reply = queue.pop(0) if len(queue) > 1 or self.strict else queue[0]
        text = reply(request) if callable(reply) else reply
        if self.after_call is not None:
            self.after_call(request)
        return result(text)


# --- reply builders (the shapes of the prompts' schemas) ------------------------------------------


def j(value: Mapping[str, Any]) -> str:
    return json.dumps(value)


def block(
    kind: str,
    text: str = "",
    *,
    rows: Sequence[Sequence[str]] | None = None,
    from_text: str | None = None,
    to_text: str | None = None,
    illegible: bool = False,
) -> dict[str, Any]:
    return {
        "kind": kind,
        "text": text,
        "rows": None if rows is None else [list(r) for r in rows],
        "from": from_text,
        "to": to_text,
        "covered_or_illegible": illegible,
    }


def p02_reply(
    blocks: Sequence[dict[str, Any]],
    *,
    readable: bool = True,
    regions: Sequence[tuple[str, str]] = (),
    notes: Sequence[str] = (),
    page_id: str = "p. 2",
    no_process_content: bool = False,
    flags: Sequence[dict[str, str]] = (),
) -> str:
    return j(
        {
            "page_id": page_id,
            "readable": readable,
            "overall_confidence": "Medium",
            "no_process_content": no_process_content,
            "blocks": list(blocks),
            "unreadable_regions": [{"description": d, "reason": r} for d, r in regions],
            "notes": list(notes),
            "flags": list(flags),
        }
    )


def unit(
    temp: str,
    source: str,
    page: int,
    quote: str,
    *,
    kind: str = "step",
    subject: str | None = None,
    variant: str | None = None,
    mode: str = "text",
    legal: bool = False,
) -> dict[str, Any]:
    return {
        "temp_id": temp,
        "source_id": source,
        "location": f"p. {page}",
        "quote": quote,
        "kind": kind,
        "subject": subject,
        "variant": variant,
        "mode": mode,
        "legal_reference": legal,
    }


def p03_reply(
    units: Sequence[dict[str, Any]],
    *,
    no_content: Sequence[tuple[str, int, str]] = (),
    notes: Sequence[str] = (),
    flags: Sequence[dict[str, str]] = (),
) -> str:
    return j(
        {
            "units": list(units),
            "no_content_locations": [
                {"source_id": s, "location": f"p. {p}", "reason": r} for s, p, r in no_content
            ],
            "notes": list(notes),
            "flags": list(flags),
        }
    )


def stages_reply(
    stages: Sequence[dict[str, Any]],
    lanes: Sequence[dict[str, Any]],
    *,
    disputes: Sequence[dict[str, Any]] = (),
    notes: Sequence[str] = (),
) -> str:
    return j(
        {
            "stages": list(stages),
            "lanes": list(lanes),
            "disputes": list(disputes),
            "notes": list(notes),
            "flags": [],
        }
    )


def stage_item(
    temp: str,
    name: str,
    units: Sequence[str],
    *,
    origin: str = "source wording",
    basis: str = "Stated",
) -> dict[str, Any]:
    return {
        "temp_id": temp,
        "name": name,
        "name_origin": origin,
        "basis": basis,
        "confidence": "High",
        "why": "It groups the steps the units describe.",
        "unit_ids": list(units),
    }


def lane_item(temp: str, name: str, units: Sequence[str]) -> dict[str, Any]:
    return {"temp_id": temp, "name": name, "name_as_in_source": True, "unit_ids": list(units)}


def step_item(
    temp: str,
    label: str,
    units: Sequence[str],
    *,
    lane: str = "Not stated in source",
    stage: str | None = None,
    variant: str | None = None,
    confidence: str = "High",
    order_from: Sequence[tuple[str, ...]] = (),
    position: str = "placed",
    dispute_note: str | None = None,
    is_control: bool = False,
    control_unit: str | None = None,
) -> dict[str, Any]:
    return {
        "temp_id": temp,
        "label": label,
        "unit_ids": list(units),
        "lane": lane,
        "stage": stage,
        "variant": variant,
        "basis": "Stated",
        "confidence": confidence,
        "order_from": [
            {
                "step_temp_id": e[0],
                "order_unit_id": e[1],
                "order_basis": e[2] if len(e) > 2 else "Stated",
            }
            for e in order_from
        ],
        "position": position,
        "dispute_note": dispute_note,
        "is_control": is_control,
        "control_unit_id": control_unit,
        "question_hint": None,
    }


def steps_reply(steps: Sequence[dict[str, Any]], notes: Sequence[str] = ()) -> str:
    return j({"steps": list(steps), "notes": list(notes), "flags": []})


def placement(
    unit_id: str,
    l3: str | None,
    *,
    l4: str | None = None,
    reason: str | None = None,
) -> dict[str, Any]:
    return {
        "unit_id": unit_id,
        "l3_id": l3,
        "l3_confidence": None if l3 is None else "High",
        "l3_reason": "The unit's words are about the capability.",
        "l4_id": l4,
        "l4_confidence": None if l4 is None else "Medium",
        "unplaced_reason": reason,
    }


def link_reply(
    placements: Sequence[dict[str, Any]], proposed: Sequence[dict[str, Any]] = ()
) -> str:
    return j(
        {"placements": list(placements), "proposed_l4": list(proposed), "notes": [], "flags": []}
    )


def items_reply(
    not_supplied: Sequence[dict[str, Any]] = (),
    differences: Sequence[dict[str, Any]] = (),
    notes: Sequence[str] = (),
) -> str:
    return j(
        {
            "not_supplied": list(not_supplied),
            "differences": list(differences),
            "notes": list(notes),
            "flags": [],
        }
    )


def not_supplied(
    name: str, units: Sequence[str], *, disposition: str = "Needed", existing: str | None = None
) -> dict[str, Any]:
    return {
        "name_as_referred": name,
        "unit_ids": list(units),
        "disposition_proposal": disposition,
        "why": "A step depends on it.",
        "existing_item_id": existing,
    }


def difference(
    a: str, b: str, *, topic: str = "return deadline", precedence: str = "none"
) -> dict[str, Any]:
    return {
        "topic": topic,
        "unit_a": a,
        "unit_b": b,
        "what_differs": "The two units give different time limits.",
        "current_per_precedence": precedence,
        "precedence_note": "No rank is set, so no source is preferred.",
        "severity_proposal": "Medium",
        "severity_criteria": "It changes a time limit.",
        "interpretation": "The practice may differ between the two documents.",
        "existing_item_id": None,
    }


# --- the rig -------------------------------------------------------------------------------------


def baseline_nodes() -> list[CapabilityNode]:
    return [
        CapabilityNode(
            id=str(n["id"]),
            level=n["level"],
            name=str(n["name"]),
            parent_id=n["parent_id"],
            why=str(n["why"]),
            status="confirmed",
            origin="generated",
            basis="Inferred",
            provenance="Automated",
            verification="verified",
            source=NodeSource(kind="run", ref="run-0001", location="p04"),
        )
        for n in synthetic_nodes()
    ]


class DiscoverRig:
    """A repository with one initiative, the real prompts, and a run service on a scripted
    gateway. `add` adds a synthetic PDF as a source. `confirm_baseline` writes a confirmed map."""

    def __init__(
        self,
        tmp_path: Path,
        gateway: ScriptedGateway | None = None,
        *,
        switch_on: bool = False,
        live_ai_enabled: bool = True,
        extra_synthetic: Sequence[bytes] = (),
        prompt_dir: Path = PROMPT_DIR,
    ) -> None:
        self.tmp_path = tmp_path
        self.data_dir = tmp_path / "data"
        self.repository = JsonFileRepository(
            self.data_dir, clock=ticking_clock(), new_id=sequential_ids()
        )
        self.id = self.repository.create_initiative("Synthetic loans").id
        self.gateway = gateway if gateway is not None else ScriptedGateway()
        self.library = PromptLibrary(prompt_dir)
        self.runs = RunService(
            self.repository,
            self.library,
            self.gateway,
            live_ai_enabled=live_ai_enabled,
            live_ai_on_reference_data=True,
            clock=ticking_clock(),
        )
        self.switch_on = switch_on
        # How many calls a batch stage may make at once; 1 as in the product's default.
        self.concurrency = 1
        self.allow_list = tmp_path / "allow_list.json"
        committed = json.loads((FIXTURES / "synthetic_sources.json").read_text("utf-8"))
        hashes: dict[str, str] = dict(committed["sha256"])
        for number, data in enumerate(extra_synthetic):
            hashes[f"extra_{number}.pdf"] = hashlib.sha256(data).hexdigest()
        self.allow_list.write_text(json.dumps({"sha256": hashes}), encoding="utf-8")
        self.ingest = DiscoverIngest(
            self.repository, clock=ticking_clock(), allow_list_path=self.allow_list
        )
        self.store = DiscoverStore(self.repository, clock=ticking_clock())
        self.analysis = DiscoverAnalysis(
            self.repository,
            self.runs,
            live_ai_on_non_synthetic_data=switch_on,
            ingest=self.ingest,
            allow_list_path=self.allow_list,
        )
        self.maps = MapStore(self.repository)

    # --- setting up ---------------------------------------------------------------------------

    def add(self, name: str, data: bytes | None = None, *, role: str | None = None) -> str:
        record = self.ingest.add_source(
            self.id, name, fixture_bytes(name) if data is None else data
        )
        if role is not None:
            self.ingest.set_role(self.id, record.id, role)
        return record.id

    def confirm_baseline(self, version: str = "0.1") -> None:
        nodes = baseline_nodes()
        self.maps.write_map(
            self.id,
            CapabilityMap(version=version, state="confirmed", mode="generated", nodes=nodes),
        )
        self.maps.append_version(
            self.id,
            VersionRecord(
                version=version,
                date="2026-11-21",
                counts={"1": 1, "2": 2, "3": 4, "4": 8},
                sources_used=["The Frame form inputs"],
                mode="generated",
                rules_applied=[],
                checks_run=[],
                changes_since_generation=0,
                confirmed_by="local",
                confirmed_at="2026-11-21T12:00:00.000Z",
                input_change_impact=[],
                nodes=nodes,
            ),
        )

    # --- running ------------------------------------------------------------------------------

    def refusal(self) -> str | None:
        return check_can_start(
            repository=self.repository,
            store=self.store,
            ingest=self.ingest,
            maps=self.maps,
            runs=self.runs,
            initiative_id=self.id,
            switch_on=self.switch_on,
            allow_list_path=self.allow_list,
        )

    def environment(self) -> Environment:
        env = build_environment(
            store=self.store,
            ingest=self.ingest,
            maps=self.maps,
            repository=self.repository,
            initiative_id=self.id,
            switch_on=self.switch_on,
            allow_list_path=self.allow_list,
        )
        return replace(env, concurrency=self.concurrency)

    def begin(
        self, stages: int = 2, *, units_only: bool = False, carry: bool = False
    ) -> tuple[RunRecord, Work]:
        """Start stages 1 (and 2) and return the first record; the run goes on its own thread.
        With `units_only` stage 2 stops after the evidence units (no stages, lanes or steps)."""
        env, work = self.environment(), Work()
        second = (
            (lambda ctx: extract_units(ctx, env, work))
            if units_only
            else (lambda ctx: extracting_stage(ctx, env, work))
        )
        defs = (
            StageDef(STAGE_NAMES[0], lambda ctx: reading_stage(ctx, env, work)),
            StageDef(STAGE_NAMES[1], second),
        )
        started = self.runs.start(self.id, PipelineDef("P-03", defs[:stages], carries_on=carry))
        return started, work

    def finish(self, run_id: str) -> RunRecord:
        assert self.runs.wait(self.id, run_id, 30), "the run did not end"
        return self.runs.get(self.id, run_id)

    def go(
        self, stages: int = 2, *, units_only: bool = False, carry: bool = False
    ) -> tuple[RunRecord, Work]:
        """Stages 1 (and 2), run to the end (the rest is tested with the whole pipeline)."""
        started, work = self.begin(stages, units_only=units_only, carry=carry)
        return self.finish(started.run_id), work

    def analyse(self) -> RunRecord:
        """The whole analysis through the service the routes will call, run to the end."""
        started = self.analysis.start(self.id)
        return self.finish(started.run_id)

    def run_files(self, run_id: str) -> dict[str, Any]:
        folder = self.data_dir / "initiatives" / self.id / "runs" / run_id
        return {
            path.stem: json.loads(path.read_text("utf-8")) for path in sorted(folder.glob("*.json"))
        }

    def units(self, kind: str = "evidence_unit") -> list[Any]:
        return self.store.units(self.id, kind)
