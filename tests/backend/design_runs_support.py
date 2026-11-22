"""Support for the tests of the Design runs (M7b): scripted replies in the shapes of the prompts'
schemas, and a rig that starts a run and waits for it. Replies are recorded text; no test reaches
the
network and no text here is BASF material."""

import json
from pathlib import Path
from typing import Any

from tests.backend.design_support import DesignRig
from tests.backend.discover_support import ScriptedGateway

PROMPT_DRAFT = "p10.draft_requirements"
PROMPT_CLASSIFY = "p10.classify_fit_gap"
PROMPT_SUGGEST = "p09.suggest_targets"

CONFIGURABLE = "Permit types are configurable through the settings page of the product."
NEGATIVE = "The product does not support closing a permit from a remote screen."


def draft_item(
    temp: str,
    statement: str,
    rules: list[str],
    units: list[str],
    *,
    merge: str | None = None,
) -> dict[str, Any]:
    return {
        "temp_id": temp,
        "statement": statement,
        "statement_origin": "HCLTech wording",
        "rule_ids": rules,
        "unit_ids": units,
        "merge_reason": merge,
        "conflict_hint": None,
        "question_hint": None,
    }


def draft_reply(items: list[dict[str, Any]], excluded: list[dict[str, str]] | None = None) -> str:
    return json.dumps({"requirements": items, "excluded": excluded or [], "notes": [], "flags": []})


def good_draft() -> str:
    return draft_reply(
        [
            draft_item(
                "req-1",
                "The process requires that a requester keeps rule one.",
                ["SD-01"],
                ["SD-01.ev-1"],
            ),
            draft_item(
                "req-2",
                "The process requires that the issuer keeps the legal rule.",
                ["LG-01"],
                ["LG-01.ev-1"],
            ),
        ]
    )


def classify_item(
    req: str,
    disposition: str,
    *,
    gap: str = "None",
    units: list[str] | None = None,
    words: list[str] | None = None,
    question: str | None = None,
    partial: bool = False,
    reading: str = "What the cited unit says.",
) -> dict[str, Any]:
    return {
        "req_id": req,
        "disposition": disposition,
        "gap_type": gap,
        "gap_reason": "Why it is this gap type.",
        "target_unit_ids": units or [],
        "trigger_words": words or [],
        "reading": reading,
        "local_change": "Change the local step." if disposition == "Local Process Change" else None,
        "question_to_ask": question,
        "search_partial": partial,
        "basis": "Stated",
        "confidence": "High",
    }


def classify_reply(items: list[dict[str, Any]]) -> str:
    return json.dumps({"items": items, "notes": [], "flags": []})


def good_classify(unit_a: str, unit_b: str) -> str:
    return classify_reply(
        [
            classify_item(
                "REQ-001",
                "Configurable",
                units=[unit_a],
                words=["configurable through the settings"],
            ),
            classify_item(
                "REQ-002",
                "Unsupported",
                gap="Feature",
                units=[unit_b],
                words=["does not support closing"],
            ),
        ]
    )


class RunRig:
    """The reference demo with both rules sent, a target chosen and two target units added."""

    def __init__(self, tmp_path: Path, gateway: ScriptedGateway) -> None:
        self.gateway = gateway
        self.rig = DesignRig(tmp_path, gateway=gateway)
        self.rig.send_both()
        self.rig.choose_target("Example Vendor", "Example Product")
        self.unit_a = self.rig.add_target_unit(CONFIGURABLE, "EU-1C-010-01")
        self.unit_b = self.rig.add_target_unit(NEGATIVE, "EU-1C-011-01")

    def run(self, from_stage: str | None = None, *, expect: int = 202) -> dict[str, Any]:
        body = {} if from_stage is None else {"from_stage": from_stage}
        response = self.rig.call("POST", "/fitgap/run", body)
        assert response.status_code == expect, response.text
        return self.finish()

    def finish(self) -> dict[str, Any]:
        state = self.rig.state()
        run = state["run"]
        if run is not None:
            runs = self.rig.client.app.state.runs  # type: ignore[attr-defined]
            assert runs.wait(self.rig.id, run["run_id"], 60), "the run did not end"
        return self.rig.state()
