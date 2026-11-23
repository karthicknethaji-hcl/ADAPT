"""Stories: D3 (steps and flows: DIS-10 to DIS-13, DIS-41) and A2 (a claim that is not on the page
is rejected: AIS-08). The worked example of p03.extract_steps version 3 is tested like any other
reply: it fits the schema, it is the same text as the prompt shows, and it passes the script checks
on its own units. Every unit here is synthetic."""

import json
from pathlib import Path
from typing import Any

import jsonschema

from ai.verifiers import OrderEdge, label_is_substring_of_cited_unit, order_source_present
from ai.verifiers.discover_steps import (
    StepDraft,
    control_unit_cites_control_word,
    cut_keeps_negation,
    lane_in_list,
    low_if_only_unchecked_vision,
    order_has_no_cycle,
    stage_in_list,
    steps_account_for_units,
)
from ai.verifiers.discover_units import UnitStatus

FOLDER = Path(__file__).resolve().parents[2] / "prompts" / "p03.extract_steps" / "v3"


def _json(name: str) -> dict[str, Any]:
    data = json.loads((FOLDER / name).read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


def _compact(item: Any) -> str:
    return json.dumps(item, ensure_ascii=False, separators=(",", ":"))


def test_D3_the_steps_example_fits_its_schema_and_is_the_text_the_prompt_shows() -> None:
    reply = _json("tests/example_reply.json")
    jsonschema.Draft7Validator(_json("schema.json")).validate(reply)
    prompt = (FOLDER / "prompt.md").read_text(encoding="utf-8")
    given = _json("tests/example_input.json")
    for item in [*reply["steps"], *reply["unplaced"], *given["units"]]:
        assert _compact(item) in prompt


def test_A2_the_steps_example_passes_the_step_checks_on_its_own_units() -> None:
    reply, given = _json("tests/example_reply.json"), _json("tests/example_input.json")
    units, steps = given["units"], reply["steps"]
    texts = {u["id"]: u["quote"] for u in units}
    status = {u["id"]: UnitStatus(u["id"], u["mode"], u["verification"]) for u in units}
    for step in steps:
        quotes = [texts[uid] for uid in step["unit_ids"]]
        ref = step["temp_id"]
        assert label_is_substring_of_cited_unit(step["label"], quotes, unit_ref=ref) == []
        assert cut_keeps_negation(step["label"], quotes, unit_ref=ref) == []
    lane_names = [x["name"] for x in given["lanes"]]
    assert lane_in_list([(s["temp_id"], s["lane"]) for s in steps], lane_names) == []
    assert stage_in_list([(s["temp_id"], s["stage"]) for s in steps], given["stages"]) == []
    drafts = [
        StepDraft(
            temp_id=s["temp_id"],
            label=s["label"],
            unit_ids=tuple(s["unit_ids"]),
            position=s["position"],
            order_from=tuple(e["step_temp_id"] for e in s["order_from"]),
            dispute_note=s["dispute_note"],
            is_control=s["is_control"],
            control_unit_id=s["control_unit_id"],
            confidence=s["confidence"],
        )
        for s in steps
    ]
    assert low_if_only_unchecked_vision(drafts, status) == []
    assert control_unit_cites_control_word(drafts, texts) == []
    entries = [(s["temp_id"], e) for s in steps for e in s["order_from"]]
    edges = [OrderEdge(step, e["step_temp_id"], e["order_unit_id"]) for step, e in entries]
    returns = {(step, e["step_temp_id"]) for step, e in entries if e["is_return"]}
    assert order_has_no_cycle(edges, returns) == []
    stated = [
        OrderEdge(step, e["step_temp_id"], e["order_unit_id"])
        for step, e in entries
        if e["order_basis"] == "Stated"
    ]
    assert order_source_present(stated, texts, [s["temp_id"] for s in steps]) == []
    required = {u["id"] for u in units if u["kind"] == "step" or "→" in u["quote"]}
    cited = {uid for s in steps for uid in s["unit_ids"]} | {e["order_unit_id"] for _, e in entries}
    listed = [(x["unit_id"], x["reason"]) for x in reply["unplaced"]]
    assert steps_account_for_units(required, cited, listed, set(texts)) == []


def test_D3_the_steps_example_follows_its_own_rules() -> None:
    reply = _json("tests/example_reply.json")
    by_id = {s["temp_id"]: s for s in reply["steps"]}
    assert by_id["t-3"]["is_decision"] is True and not by_id["t-2"]["is_decision"]
    exits = {e["label"] for s in reply["steps"] for e in s["order_from"] if e["label"]}
    assert exits == {"Yes", "No"}
    returns = [e for s in reply["steps"] for e in s["order_from"] if e["is_return"]]
    assert len(returns) == 1 and returns[0]["label"] == "No"
    assert by_id["t-2"]["lane"] == "Store keeper"  # the subject was "Store keeper / Issuer"
    assert {s["variant"] for s in reply["steps"]} == {"SHORT LOAN"}
    assert {x["reason"] for x in reply["unplaced"]} == {"form_tick_box", "rule_only"}
    inferred = [
        e for s in reply["steps"] for e in s["order_from"] if e["order_basis"] == "Inferred"
    ]
    assert len(inferred) == 1
