"""Shared support for the Frame tests: a repository, the REAL prompt library, a run service on a
fake gateway, and a Frame service. Everything is synthetic; no test here can reach the network."""

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from pydantic import JsonValue

from ai.prompt_loader import PromptLibrary
from ai.runs import RunRecord, RunService
from frame.models import FrameInputs
from frame.pipeline import PROMPT_ID, review_bounds_from
from frame.service import FrameService
from repository.json_store import JsonFileRepository
from repository.models import InitiativeRecord
from tests.backend.helpers import sequential_ids, ticking_clock
from tests.backend.legacy_prompts import LEGACY_PROMPT_DIR
from tests.backend.runs_support import FakeGateway, result

# The prompts the tests run with: the real folder, with the extraction prompts at the versions
# that were active before 23 Nov 2026 (see legacy_prompts.py).
PROMPT_DIR = LEGACY_PROMPT_DIR

INPUTS = FrameInputs(
    exercise_about="Understand how equipment loans are requested and returned.",
    who_for=["Borrower", "Storekeeper"],
    kpis=["Loan turnaround"],
    extra_context="",
)


def node(
    node_id: str, level: int, name: str, parent: str | None, why: str = "It belongs here."
) -> dict[str, Any]:
    return {"id": node_id, "level": level, "name": name, "parent_id": parent, "why": why}


def synthetic_nodes() -> list[dict[str, Any]]:
    """A small valid four-level map: one root, two groups, two capabilities and two subs each."""
    nodes = [node("1", 1, "Equipment loans", None)]
    for g in (1, 2):
        nodes.append(node(f"1.{g}", 2, f"Group {g}", "1"))
        for c in (1, 2):
            nodes.append(node(f"1.{g}.{c}", 3, f"Capability {g}.{c}", f"1.{g}"))
            for s in (1, 2):
                nodes.append(node(f"1.{g}.{c}.{s}", 4, f"Sub {g}.{c}.{s}", f"1.{g}.{c}"))
    return nodes


def reply(
    nodes: Sequence[dict[str, Any]] | None = None, framework: str | None = "A public framework"
) -> str:
    return json.dumps(
        {
            "framework": {
                "name": framework,
                "why": "It fits the area.",
                "basis": "General knowledge",
                "verify_externally": True,
            },
            "nodes": list(nodes if nodes is not None else synthetic_nodes()),
            "notes": ["A note."],
            "flags": [],
        }
    )


def new_item(
    temp_id: str, level: int, name: str, parent: str, why: str = "It belongs here."
) -> dict[str, Any]:
    """One node a p12.refine_map proposal adds (its `new_nodes` entry)."""
    return {"temp_id": temp_id, "level": level, "name": name, "parent_id": parent, "why": why}


def proposal(
    op: str,
    *,
    targets: Sequence[str] = (),
    new_name: str | None = None,
    new_parent: str | None = None,
    new_nodes: Sequence[dict[str, Any]] = (),
    removes: int | None = None,
    reason: str = "The consultant asked for it.",
    evidence: Sequence[dict[str, str]] | None = None,
) -> dict[str, Any]:
    """One proposal of a p12.refine_map reply, in the prompt's schema."""
    item: dict[str, Any] = {
        "op": op,
        "target_ids": list(targets),
        "new_name": new_name,
        "new_parent_id": new_parent,
        "new_nodes": list(new_nodes),
        "removes_node_count": removes,
        "reason": reason,
    }
    if evidence is not None:
        item["evidence"] = list(evidence)
    return item


def refine_reply(
    message: str = "Here is what I propose.",
    proposals: Sequence[dict[str, Any]] = (),
    *,
    clarification: str | None = None,
    flags: Sequence[dict[str, str]] = (),
) -> str:
    """A p12.refine_map reply as the model would send it."""
    return json.dumps(
        {
            "message": message,
            "needs_clarification": clarification,
            "proposals": list(proposals),
            "flags": list(flags),
        }
    )


class FrameRig:
    def __init__(
        self,
        tmp_path: Path,
        gateway: Any = None,
        *,
        live_ai_enabled: bool = True,
        live_ai_on_reference_data: bool = True,
    ) -> None:
        self.data_dir = tmp_path / "data"
        self.repository = JsonFileRepository(
            self.data_dir, clock=ticking_clock(), new_id=sequential_ids()
        )
        self.library = PromptLibrary(PROMPT_DIR)
        self.gateway = gateway if gateway is not None else FakeGateway(result(reply()))
        self.runs = RunService(
            self.repository,
            self.library,
            self.gateway,
            live_ai_enabled=live_ai_enabled,
            live_ai_on_reference_data=live_ai_on_reference_data,
            clock=ticking_clock(),
        )
        self.frame = FrameService(
            self.repository,
            self.runs,
            review_bounds=lambda: review_bounds_from(self.library.load(PROMPT_ID).meta),
            clock=ticking_clock(),
            library=self.library,
        )

    def new_initiative(self, name: str = "Equipment loans", industry: str = "Manufacturing") -> str:
        return self.frame.create_initiative("generate", name, industry, INPUTS).id

    def generate(self, initiative_id: str) -> RunRecord:
        started = self.frame.start_generation(
            initiative_id, "Equipment loans", "Manufacturing", INPUTS
        )
        assert self.runs.wait(initiative_id, started.run_id), "the run did not end"
        return self.runs.get(initiative_id, started.run_id)

    def generated(self) -> str:
        """An initiative with a generated map, stored."""
        initiative_id = self.new_initiative()
        done = self.generate(initiative_id)
        assert done.status == "completed", done.error
        return initiative_id

    def make_reference(self, initiative_id: str, raw_nodes: JsonValue) -> None:
        """Make an initiative look like the loaded reference initiative: the flag and raw nodes."""
        self.repository.update_initiative(
            initiative_id, lambda record: record.model_copy(update={"reference": True})
        )
        self.repository.write_records(initiative_id, "capability_nodes", raw_nodes)

    def initiative(self, initiative_id: str) -> InitiativeRecord:
        return self.repository.get_initiative(initiative_id)


def raw_reference_nodes() -> JsonValue:
    """Loaded-style nodes: a level 0 wrapper, then levels 1 to 4 as the loader stores them."""
    return [
        {"id": "W0", "lv": 0, "name": "Wrapper", "p": None},
        {"id": "C1", "lv": 1, "name": "Equipment loans", "p": "W0"},
        {"id": "C1.1", "lv": 2, "name": "Request", "p": "C1"},
        {"id": "C1.1.1", "lv": 3, "name": "Describe the need", "p": "C1.1"},
        {"id": "C1.1.1.1", "lv": 4, "name": "Note the item", "p": "C1.1.1"},
    ]
